"""Data update coordinator for Danish Energy Prices with local Store caching."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import (
    COPENHAGEN_TZ,
    CheapestWindowResult,
    EnergiDataServiceClient,
    EnergiDataServiceError,
    PricedSlot,
    build_priced_slots,
    classify_price_level,
    find_cheapest_window,
)
from .const import (
    CHARGE_OWNER_NONE,
    CONF_CHARGE_OWNER,
    CONF_CHEAPEST_WINDOW_HOURS,
    CONF_DECIMALS,
    CONF_HIGH_RATIO,
    CONF_INCLUDE_SYSTEM_TARIFFS,
    CONF_INCLUDE_TARIFFS,
    CONF_INCLUDE_VAT,
    CONF_LOW_RATIO,
    CONF_PRICE_AREA,
    CONF_RESOLUTION_MINUTES,
    CONF_SUPPLIER_SURCHARGE,
    CONF_THRESHOLD_HIGH,
    CONF_THRESHOLD_LOW,
    CONF_THRESHOLD_MEDIUM,
    DEFAULT_CHARGE_OWNER,
    DEFAULT_CHEAPEST_WINDOW_HOURS,
    DEFAULT_COORDINATOR_CHECK_MINUTES,
    DEFAULT_DECIMALS,
    DEFAULT_HIGH_RATIO,
    DEFAULT_INCLUDE_SYSTEM_TARIFFS,
    DEFAULT_INCLUDE_TARIFFS,
    DEFAULT_INCLUDE_VAT,
    DEFAULT_LOW_RATIO,
    DEFAULT_PRICE_AREA,
    DEFAULT_RESOLUTION_MINUTES,
    DEFAULT_SUPPLIER_SURCHARGE,
    DEFAULT_THRESHOLD_HIGH,
    DEFAULT_THRESHOLD_LOW,
    DEFAULT_THRESHOLD_MEDIUM,
    DOMAIN,
    MAX_STALE_HOURS,
    PRICE_LEVEL_MEDIUM,
    STORAGE_VERSION,
    TARIFF_REFRESH_HOURS,
    TARIFF_RETRY_BACKOFF_SECONDS,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class EnergyPricesSnapshot:
    """Computed electricity price state for the active slot, today, and tomorrow."""

    current_slot: PricedSlot | None = None
    today_slots: list[PricedSlot] = field(default_factory=list)
    tomorrow_slots: list[PricedSlot] = field(default_factory=list)
    today_valid: bool = False
    tomorrow_valid: bool = False
    today_min: PricedSlot | None = None
    today_max: PricedSlot | None = None
    today_remaining_min: PricedSlot | None = None
    tomorrow_min: PricedSlot | None = None
    tomorrow_max: PricedSlot | None = None
    price_level: str = PRICE_LEVEL_MEDIUM
    is_extreme_day: bool = False
    cheapest_window: CheapestWindowResult | None = None
    last_spot_fetch_utc: datetime | None = None
    last_tariff_fetch_utc: datetime | None = None


class DanishEnergyPricesCoordinator(DataUpdateCoordinator[EnergyPricesSnapshot]):
    """Coordinator managing spot prices, DataHub tariffs, thresholds, and windows."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the Danish Energy Prices coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=DEFAULT_COORDINATOR_CHECK_MINUTES),
        )
        self.entry = entry
        self.client = EnergiDataServiceClient(async_get_clientsession(hass))
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

        # Thresholds persisted live in entry.options (with one-time RestoreNumber migration)
        self.threshold_low: float = float(
            self._get_setting(CONF_THRESHOLD_LOW, DEFAULT_THRESHOLD_LOW)
        )
        self.threshold_medium: float = float(
            self._get_setting(CONF_THRESHOLD_MEDIUM, DEFAULT_THRESHOLD_MEDIUM)
        )
        self.threshold_high: float = float(
            self._get_setting(CONF_THRESHOLD_HIGH, DEFAULT_THRESHOLD_HIGH)
        )
        self.is_internal_option_update: bool = False

        # Cached upstream datasets tracked independently to avoid redundant API calls
        self._raw_spot_slots: list[tuple[datetime, float]] = []
        self._spot_fetch_date: date | None = None
        self._last_spot_fetch_utc: datetime | None = None
        self._grid_tariff_records: list[dict[str, Any]] = []
        self._last_grid_tariff_fetch_utc: datetime | None = None
        self._system_tariff_records: list[dict[str, Any]] = []
        self._last_system_tariff_fetch_utc: datetime | None = None
        self._tariff_retry_count: int = 0
        self._is_unavailable_logged = False
        self._unsub_slot_timer: CALLBACK_TYPE | None = None
        self._unsub_tariff_retry: CALLBACK_TYPE | None = None

    def _get_setting(self, key: str, default: Any) -> Any:
        """Read a setting from entry options first, falling back to entry data."""
        if key in self.entry.options:
            return self.entry.options[key]
        return self.entry.data.get(key, default)

    @property
    def price_area(self) -> str:
        """Return configured price area ('DK1' or 'DK2')."""
        return str(self._get_setting(CONF_PRICE_AREA, DEFAULT_PRICE_AREA)).upper()

    @property
    def charge_owner(self) -> str:
        """Return configured Danish grid operator name or 'none'."""
        return str(self._get_setting(CONF_CHARGE_OWNER, DEFAULT_CHARGE_OWNER))

    @property
    def include_tariffs(self) -> bool:
        """Return True if grid operator hourly tariffs should be added."""
        return bool(self._get_setting(CONF_INCLUDE_TARIFFS, DEFAULT_INCLUDE_TARIFFS))

    @property
    def include_system_tariffs(self) -> bool:
        """Return True if Energinet system/transmission tariffs and elafgift are added."""
        return bool(
            self._get_setting(
                CONF_INCLUDE_SYSTEM_TARIFFS, DEFAULT_INCLUDE_SYSTEM_TARIFFS
            )
        )

    @property
    def include_vat(self) -> bool:
        """Return True if 25% Danish VAT should be applied."""
        return bool(self._get_setting(CONF_INCLUDE_VAT, DEFAULT_INCLUDE_VAT))

    @property
    def supplier_surcharge(self) -> float:
        """Return optional electricity supplier surcharge in DKK/kWh ex VAT."""
        return float(
            self._get_setting(CONF_SUPPLIER_SURCHARGE, DEFAULT_SUPPLIER_SURCHARGE)
        )

    @property
    def resolution_minutes(self) -> int:
        """Return active slot resolution (15 or 60 minutes)."""
        return int(
            self._get_setting(CONF_RESOLUTION_MINUTES, DEFAULT_RESOLUTION_MINUTES)
        )

    @property
    def decimals(self) -> int:
        """Return number of decimal places for price rounding."""
        return int(self._get_setting(CONF_DECIMALS, DEFAULT_DECIMALS))

    @property
    def low_ratio(self) -> float:
        """Return relative daily span threshold for 'low' classification."""
        return float(self._get_setting(CONF_LOW_RATIO, DEFAULT_LOW_RATIO))

    @property
    def high_ratio(self) -> float:
        """Return relative daily span threshold for 'high' classification."""
        return float(self._get_setting(CONF_HIGH_RATIO, DEFAULT_HIGH_RATIO))

    @property
    def cheapest_window_hours(self) -> float:
        """Return default duration in hours for the cheapest window sensor."""
        return float(
            self._get_setting(
                CONF_CHEAPEST_WINDOW_HOURS, DEFAULT_CHEAPEST_WINDOW_HOURS
            )
        )

    async def async_load_cache(self) -> bool:
        """Load cached spot prices and tariffs from Store for instant startup."""
        now_utc = dt_util.utcnow()
        now_local = now_utc.astimezone(COPENHAGEN_TZ)

        # 1. Reuse spot prices prefetched during Config Flow if available
        domain_store = self.hass.data.get(DOMAIN, {})
        prefetched = domain_store.get("prefetched_spots", {}).pop(self.price_area, None)
        if prefetched is not None:
            prefetched_at: datetime = prefetched["fetched_at_utc"]
            if (now_utc - prefetched_at) <= timedelta(minutes=2):
                self._raw_spot_slots = prefetched["slots"]
                self._spot_fetch_date = prefetched["fetch_date"]
                self._last_spot_fetch_utc = prefetched_at

        # 2. Load persisted disk cache
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            stored_area = stored.get("price_area")
            stored_owner = stored.get("charge_owner")

            if not self._raw_spot_slots and stored_area == self.price_area:
                restored_slots: list[tuple[datetime, float]] = []
                for item in stored.get("raw_spot_slots", []):
                    try:
                        slot_dt = datetime.fromisoformat(str(item[0])).astimezone(
                            COPENHAGEN_TZ
                        )
                        restored_slots.append((slot_dt, float(item[1])))
                    except (TypeError, ValueError, IndexError):
                        continue
                if restored_slots:
                    self._raw_spot_slots = restored_slots
                    raw_fetch_date = stored.get("spot_fetch_date")
                    if raw_fetch_date:
                        try:
                            self._spot_fetch_date = date.fromisoformat(
                                str(raw_fetch_date)
                            )
                        except ValueError:
                            self._spot_fetch_date = None
                    raw_spot_utc = stored.get("last_spot_fetch_utc")
                    if raw_spot_utc:
                        self._last_spot_fetch_utc = dt_util.parse_datetime(
                            str(raw_spot_utc)
                        )

            legacy_tariff_utc_raw = stored.get("last_tariff_fetch_utc")
            legacy_tariff_utc = (
                dt_util.parse_datetime(str(legacy_tariff_utc_raw))
                if legacy_tariff_utc_raw
                else None
            )

            if stored_owner == self.charge_owner:
                grid_records = stored.get("grid_tariff_records")
                if isinstance(grid_records, list) and grid_records:
                    self._grid_tariff_records = grid_records
                    raw_grid_utc = stored.get("last_grid_tariff_fetch_utc")
                    self._last_grid_tariff_fetch_utc = (
                        dt_util.parse_datetime(str(raw_grid_utc))
                        if raw_grid_utc
                        else (legacy_tariff_utc or now_utc)
                    )

            system_records = stored.get("system_tariff_records")
            if isinstance(system_records, list) and system_records:
                self._system_tariff_records = system_records
                raw_sys_utc = stored.get("last_system_tariff_fetch_utc")
                self._last_system_tariff_fetch_utc = (
                    dt_util.parse_datetime(str(raw_sys_utc))
                    if raw_sys_utc
                    else (legacy_tariff_utc or now_utc)
                )

        if self._raw_spot_slots and self._is_spot_cache_fresh(now_utc):
            snapshot = self._build_snapshot(now_local)
            if snapshot.today_valid:
                self.async_set_updated_data(snapshot)
                return True

        return False

    async def _async_save_cache(self) -> None:
        """Persist spot prices and independently fetched tariffs to Store."""
        payload = {
            "price_area": self.price_area,
            "charge_owner": self.charge_owner,
            "spot_fetch_date": (
                self._spot_fetch_date.isoformat() if self._spot_fetch_date else None
            ),
            "last_spot_fetch_utc": (
                self._last_spot_fetch_utc.isoformat()
                if self._last_spot_fetch_utc
                else None
            ),
            "last_grid_tariff_fetch_utc": (
                self._last_grid_tariff_fetch_utc.isoformat()
                if self._last_grid_tariff_fetch_utc
                else None
            ),
            "last_system_tariff_fetch_utc": (
                self._last_system_tariff_fetch_utc.isoformat()
                if self._last_system_tariff_fetch_utc
                else None
            ),
            "raw_spot_slots": [
                [slot_dt.isoformat(), price]
                for slot_dt, price in self._raw_spot_slots
            ],
            "grid_tariff_records": self._grid_tariff_records,
            "system_tariff_records": self._system_tariff_records,
        }
        await self._store.async_save(payload)

    def needs_background_refresh(self) -> bool:
        """Return True if spot prices or either tariff dataset needs refreshing."""
        now_utc = dt_util.utcnow()
        now_local = now_utc.astimezone(COPENHAGEN_TZ)
        return (
            self._should_refresh_spot_prices(now_local)
            or self._should_refresh_grid_tariffs(now_utc)
            or self._should_refresh_system_tariffs(now_utc)
        )

    @callback
    def async_start_slot_timer(self) -> None:
        """Start local timer firing just after every 15-minute or 60-minute boundary."""
        minutes = [0, 15, 30, 45] if self.resolution_minutes == 15 else [0]
        self._unsub_slot_timer = async_track_time_change(
            self.hass,
            self._async_handle_slot_boundary,
            minute=minutes,
            second=1,
        )

    @callback
    def async_stop_slot_timer(self) -> None:
        """Stop local timers and cancel any scheduled background tariff retry."""
        if self._unsub_slot_timer is not None:
            self._unsub_slot_timer()
            self._unsub_slot_timer = None
        if self._unsub_tariff_retry is not None:
            self._unsub_tariff_retry()
            self._unsub_tariff_retry = None

    @callback
    def _async_schedule_tariff_retry(self) -> None:
        """Schedule a respectful exponential backoff retry when DataHub rate-limits."""
        if self._unsub_tariff_retry is not None:
            return
        backoff_index = min(
            self._tariff_retry_count, len(TARIFF_RETRY_BACKOFF_SECONDS) - 1
        )
        delay_seconds = TARIFF_RETRY_BACKOFF_SECONDS[backoff_index]
        self._tariff_retry_count += 1
        _LOGGER.debug(
            "Scheduling deferred DataHub tariff retry for %s in %ss",
            self.entry.title,
            delay_seconds,
        )
        self._unsub_tariff_retry = async_call_later(
            self.hass,
            delay_seconds,
            self._async_run_tariff_retry,
        )

    @callback
    def _async_run_tariff_retry(self, _now: datetime) -> None:
        """Trigger a coordinator refresh after the tariff backoff window."""
        self._unsub_tariff_retry = None
        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def _async_handle_slot_boundary(self, _now: datetime) -> None:
        """Recompute active slot and windows locally at each slot boundary."""
        now_local = dt_util.utcnow().astimezone(COPENHAGEN_TZ)
        if self._spot_fetch_date != now_local.date():
            self.hass.async_create_task(self.async_request_refresh())
            return
        if self._raw_spot_slots:
            self.async_set_updated_data(self._build_snapshot(now_local))

    @callback
    def async_set_threshold(
        self, threshold_key: str, value: float, *, trigger_update: bool = True
    ) -> None:
        """Update a live price threshold and immediately recompute price level."""
        if threshold_key == "low":
            self.threshold_low = value
        elif threshold_key == "medium":
            self.threshold_medium = value
        elif threshold_key == "high":
            self.threshold_high = value

        if trigger_update and self._raw_spot_slots:
            now_local = dt_util.utcnow().astimezone(COPENHAGEN_TZ)
            self.async_set_updated_data(self._build_snapshot(now_local))

    def async_persist_threshold(
        self, threshold_key: str, value: float, *, trigger_update: bool = True
    ) -> None:
        """Persist a threshold live into entry.options without reloading the entry."""
        option_key_map = {
            "low": CONF_THRESHOLD_LOW,
            "medium": CONF_THRESHOLD_MEDIUM,
            "high": CONF_THRESHOLD_HIGH,
        }
        option_key = option_key_map.get(threshold_key)
        if option_key is not None:
            updated_options = dict(self.entry.options)
            updated_options[option_key] = value
            self.is_internal_option_update = True
            try:
                self.hass.config_entries.async_update_entry(
                    self.entry, options=updated_options
                )
            finally:
                self.is_internal_option_update = False
        self.async_set_threshold(threshold_key, value, trigger_update=trigger_update)

    def _has_tomorrow_slots(self, today_local: date) -> bool:
        """Return True if cached raw spot slots include tomorrow's prices."""
        tomorrow_local = today_local + timedelta(days=1)
        count = sum(
            1 for slot_dt, _ in self._raw_spot_slots if slot_dt.date() == tomorrow_local
        )
        return count >= 92

    def _should_refresh_grid_tariffs(self, now_utc: datetime) -> bool:
        """Return True if grid operator DataHub tariffs need fetching."""
        if not self.include_tariffs or self.charge_owner == CHARGE_OWNER_NONE:
            return False
        if not self._grid_tariff_records or self._last_grid_tariff_fetch_utc is None:
            return True
        return (now_utc - self._last_grid_tariff_fetch_utc) >= timedelta(
            hours=TARIFF_REFRESH_HOURS
        )

    def _should_refresh_system_tariffs(self, now_utc: datetime) -> bool:
        """Return True if Energinet system tariffs and elafgift need fetching."""
        if not self.include_system_tariffs:
            return False
        if (
            not self._system_tariff_records
            or self._last_system_tariff_fetch_utc is None
        ):
            return True
        return (now_utc - self._last_system_tariff_fetch_utc) >= timedelta(
            hours=TARIFF_REFRESH_HOURS
        )

    def _should_refresh_spot_prices(self, now_local: datetime) -> bool:
        """Return True when spot prices need fetching (startup, midnight, or after 13:00)."""
        today_local = now_local.date()
        if not self._raw_spot_slots or self._spot_fetch_date != today_local:
            return True
        if not self._has_tomorrow_slots(today_local) and now_local.hour >= 13:
            return True
        return False

    def _is_spot_cache_fresh(self, now_utc: datetime) -> bool:
        """Return True if cached spot data is within the allowed stale window."""
        if not self._raw_spot_slots or self._last_spot_fetch_utc is None:
            return False
        return (now_utc - self._last_spot_fetch_utc) <= timedelta(
            hours=MAX_STALE_HOURS
        )

    async def _async_update_data(self) -> EnergyPricesSnapshot:
        """Refresh spot prices and tariffs independently when due."""
        now_utc = dt_util.utcnow()
        now_local = now_utc.astimezone(COPENHAGEN_TZ)
        today_local = now_local.date()
        cache_dirty = False

        # 1. Fetch day-ahead spot prices first
        try:
            if self._should_refresh_spot_prices(now_local):
                fetched_spots = await self.client.async_fetch_day_ahead_prices(
                    self.price_area, today_local
                )
                if not fetched_spots:
                    raise EnergiDataServiceError("No day-ahead spot prices returned")
                self._raw_spot_slots = fetched_spots
                self._spot_fetch_date = today_local
                self._last_spot_fetch_utc = now_utc
                cache_dirty = True

            if self._is_unavailable_logged:
                _LOGGER.info(
                    "Energi Data Service connection restored for %s", self.entry.title
                )
                self._is_unavailable_logged = False

        except EnergiDataServiceError as err:
            if not self._is_unavailable_logged:
                _LOGGER.warning(
                    "Energi Data Service unavailable for %s: %s",
                    self.entry.title,
                    err,
                )
                self._is_unavailable_logged = True

            if self._is_spot_cache_fresh(now_utc):
                return self._build_snapshot(now_local)

            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="api_connection_error",
                translation_placeholders={"error": str(err)},
            ) from err

        # 2. Fetch needed DataHub tariffs in ONE combined indexed query
        want_grid = self.include_tariffs and self.charge_owner != CHARGE_OWNER_NONE
        want_system = self.include_system_tariffs

        if not want_grid and self._grid_tariff_records:
            self._grid_tariff_records = []
            self._last_grid_tariff_fetch_utc = None
            cache_dirty = True

        if not want_system and self._system_tariff_records:
            self._system_tariff_records = []
            self._last_system_tariff_fetch_utc = None
            cache_dirty = True

        need_grid = self._should_refresh_grid_tariffs(now_utc)
        need_system = self._should_refresh_system_tariffs(now_utc)
        needs_retry = False

        if need_grid or need_system:
            try:
                grid_records, system_records = (
                    await self.client.async_fetch_all_tariff_records(
                        charge_owner=self.charge_owner,
                        include_tariffs=need_grid,
                        include_system_tariffs=need_system,
                        max_retries=1,
                    )
                )
                if need_grid:
                    if grid_records:
                        self._grid_tariff_records = grid_records
                        self._last_grid_tariff_fetch_utc = now_utc
                        cache_dirty = True
                    else:
                        needs_retry = True
                if need_system:
                    if system_records:
                        self._system_tariff_records = system_records
                        self._last_system_tariff_fetch_utc = now_utc
                        cache_dirty = True
                    else:
                        needs_retry = True
            except EnergiDataServiceError as err:
                needs_retry = True
                _LOGGER.debug(
                    "Deferring combined DataHub tariff fetch for %s: %s",
                    self.entry.title,
                    err,
                )

        if needs_retry:
            self._async_schedule_tariff_retry()
        else:
            self._tariff_retry_count = 0

        if cache_dirty:
            await self._async_save_cache()

        return self._build_snapshot(now_local)

    def _build_snapshot(self, now_local: datetime) -> EnergyPricesSnapshot:
        """Compute current price, daily stats, price level, and cheapest window locally."""
        all_slots = build_priced_slots(
            raw_spot_slots=self._raw_spot_slots,
            grid_records=self._grid_tariff_records,
            system_records=self._system_tariff_records,
            include_tariffs=self.include_tariffs,
            include_system_tariffs=self.include_system_tariffs,
            include_vat=self.include_vat,
            supplier_surcharge=self.supplier_surcharge,
            resolution_minutes=self.resolution_minutes,
        )

        today_date = now_local.date()
        tomorrow_date = today_date + timedelta(days=1)

        today_slots = [slot for slot in all_slots if slot.start.date() == today_date]
        tomorrow_slots = [
            slot for slot in all_slots if slot.start.date() == tomorrow_date
        ]

        today_valid = len(today_slots) > 0
        expected_min_tomorrow = 23 if self.resolution_minutes == 60 else 92
        tomorrow_valid = len(tomorrow_slots) >= expected_min_tomorrow

        current_slot = next(
            (slot for slot in all_slots if slot.start <= now_local < slot.end),
            None,
        )

        today_min = (
            min(today_slots, key=lambda slot: slot.total_price)
            if today_slots
            else None
        )
        today_max = (
            max(today_slots, key=lambda slot: slot.total_price)
            if today_slots
            else None
        )

        remaining_today_slots = [
            slot for slot in today_slots if slot.end > now_local
        ]
        today_remaining_min = (
            min(remaining_today_slots, key=lambda slot: slot.total_price)
            if remaining_today_slots
            else None
        )

        tomorrow_min = (
            min(tomorrow_slots, key=lambda slot: slot.total_price)
            if tomorrow_valid
            else None
        )
        tomorrow_max = (
            max(tomorrow_slots, key=lambda slot: slot.total_price)
            if tomorrow_valid
            else None
        )

        price_level = PRICE_LEVEL_MEDIUM
        is_extreme_day = False
        if (
            current_slot is not None
            and today_min is not None
            and today_max is not None
        ):
            price_level, is_extreme_day = classify_price_level(
                current_slot=current_slot,
                today_min_slot=today_min,
                today_max_slot=today_max,
                low_threshold=self.threshold_low,
                medium_threshold=self.threshold_medium,
                high_threshold=self.threshold_high,
                low_ratio=self.low_ratio,
                high_ratio=self.high_ratio,
            )

        cheapest_window = find_cheapest_window(
            slots=all_slots,
            duration_hours=self.cheapest_window_hours,
            now_local=now_local,
            resolution_minutes=self.resolution_minutes,
        )

        tariff_timestamps = [
            ts
            for ts in (
                self._last_grid_tariff_fetch_utc,
                self._last_system_tariff_fetch_utc,
            )
            if ts is not None
        ]

        return EnergyPricesSnapshot(
            current_slot=current_slot,
            today_slots=today_slots,
            tomorrow_slots=tomorrow_slots if tomorrow_valid else [],
            today_valid=today_valid,
            tomorrow_valid=tomorrow_valid,
            today_min=today_min,
            today_max=today_max,
            today_remaining_min=today_remaining_min,
            tomorrow_min=tomorrow_min,
            tomorrow_max=tomorrow_max,
            price_level=price_level,
            is_extreme_day=is_extreme_day,
            cheapest_window=cheapest_window,
            last_spot_fetch_utc=self._last_spot_fetch_utc,
            last_tariff_fetch_utc=min(tariff_timestamps) if tariff_timestamps else None,
        )

    def get_cheapest_window(
        self,
        duration_hours: float,
        not_after: datetime | None = None,
    ) -> CheapestWindowResult | None:
        """Compute the cheapest contiguous upcoming window for a service action call."""
        if self.data is None:
            return None
        combined_slots = list(self.data.today_slots) + list(self.data.tomorrow_slots)
        now_local = dt_util.utcnow().astimezone(COPENHAGEN_TZ)
        deadline_local = (
            not_after.astimezone(COPENHAGEN_TZ) if not_after is not None else None
        )
        return find_cheapest_window(
            slots=combined_slots,
            duration_hours=duration_hours,
            now_local=now_local,
            resolution_minutes=self.resolution_minutes,
            not_after=deadline_local,
        )
