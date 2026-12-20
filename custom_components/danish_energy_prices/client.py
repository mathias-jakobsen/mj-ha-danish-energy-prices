"""Async Energi Data Service API client and pricing analytics."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import logging
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

from .charge_owners import CHARGE_OWNERS
from .const import (
    CHARGE_OWNER_NONE,
    DANISH_TIMEZONE_NAME,
    EDS_DATAHUB_PRICELIST_URL,
    EDS_DAY_AHEAD_URL,
    HTTP_TIMEOUT_SECONDS,
    HTTP_USER_AGENT,
    PRICE_LEVEL_EXTREME,
    PRICE_LEVEL_HIGH,
    PRICE_LEVEL_LOW,
    PRICE_LEVEL_MEDIUM,
    VAT_MULTIPLIER,
)

_LOGGER = logging.getLogger(__name__)

COPENHAGEN_TZ = ZoneInfo(DANISH_TIMEZONE_NAME)
ENERGINET_GLN = "5790000432752"
ENERGINET_SYSTEM_CODES: list[str] = ["40000", "41000", "EA-001"]
MIN_REQUEST_SPACING_SECONDS = 3.0
MAX_RATE_LIMIT_RETRIES = 3


@dataclass(frozen=True)
class PricedSlot:
    """Single electricity price interval (15-minute or 60-minute) with full breakdown."""

    start: datetime
    end: datetime
    total_price: float
    spot_price: float
    grid_tariff: float
    system_tariff: float
    transmission_tariff: float
    electricity_tax: float
    supplier_surcharge: float
    vat_included: bool

    def to_raw_dict(self, decimals: int) -> dict[str, Any]:
        """Serialize slot into compact dashboard and overlay compatible dictionary."""
        return {
            "hour": self.start.isoformat(),
            "price": round(self.total_price, decimals),
        }

    def to_summary_dict(self, decimals: int) -> dict[str, Any]:
        """Serialize min/max slot with formatted time window."""
        return {
            "hour": self.start.isoformat(),
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "time_window": f"{self.start.strftime('%H:%M')} - {self.end.strftime('%H:%M')}",
            "price": round(self.total_price, decimals),
        }


@dataclass(frozen=True)
class CheapestWindowResult:
    """Result of a contiguous cheapest electricity window calculation."""

    start: datetime
    end: datetime
    average_price: float
    min_price: float
    max_price: float
    duration_hours: float
    slot_count: int
    is_active_now: bool

    def to_dict(self, decimals: int) -> dict[str, Any]:
        """Serialize cheapest window to a service or sensor attribute dictionary."""
        return {
            "found": True,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "time_window": f"{self.start.strftime('%H:%M')} - {self.end.strftime('%H:%M')}",
            "average_price": round(self.average_price, decimals),
            "min_price": round(self.min_price, decimals),
            "max_price": round(self.max_price, decimals),
            "duration_hours": self.duration_hours,
            "slot_count": self.slot_count,
            "is_active_now": self.is_active_now,
        }


class EnergiDataServiceError(Exception):
    """Raised when Energi Data Service API calls fail."""


class EnergiDataServiceClient:
    """Async client for Energinet's official Energi Data Service API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialize the client with Home Assistant's shared aiohttp session."""
        self._session = session
        self._request_lock = asyncio.Lock()
        self._last_request_monotonic: float = 0.0

    async def _async_get_records(
        self,
        url: str,
        params: dict[str, str],
        *,
        max_retries: int = MAX_RATE_LIMIT_RETRIES,
    ) -> list[dict[str, Any]]:
        """Execute a rate-limit-aware GET request against api.energidataservice.dk."""
        headers = {
            "User-Agent": HTTP_USER_AGENT,
            "Accept": "application/json",
        }
        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT_SECONDS)

        for attempt in range(max_retries):
            async with self._request_lock:
                loop = asyncio.get_running_loop()
                elapsed = loop.time() - self._last_request_monotonic
                if elapsed < MIN_REQUEST_SPACING_SECONDS:
                    await asyncio.sleep(MIN_REQUEST_SPACING_SECONDS - elapsed)
                self._last_request_monotonic = loop.time()

                try:
                    async with self._session.get(
                        url, params=params, headers=headers, timeout=timeout
                    ) as response:
                        if response.status == 200:
                            payload = await response.json()
                            records = payload.get("records", [])
                            if isinstance(records, list):
                                return records
                            return []

                        if response.status == 429 and attempt < max_retries - 1:
                            retry_after_raw = response.headers.get("Retry-After")
                            try:
                                backoff_seconds = (
                                    float(retry_after_raw)
                                    if retry_after_raw
                                    else 3.0 * (2**attempt)
                                )
                            except ValueError:
                                backoff_seconds = 3.0 * (2**attempt)
                            backoff_seconds = min(backoff_seconds, 15.0)
                            _LOGGER.debug(
                                "Energi Data Service HTTP 429; backing off %.1fs (attempt %s/%s)",
                                backoff_seconds,
                                attempt + 1,
                                max_retries,
                            )
                            await asyncio.sleep(backoff_seconds)
                            continue

                        raise EnergiDataServiceError(
                            f"HTTP {response.status} from {url}"
                        )
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
                    raise EnergiDataServiceError(str(err)) from err

        raise EnergiDataServiceError("HTTP 429 rate limit exceeded after retries")

    async def async_test_connection(self, price_area: str) -> bool:
        """Verify connectivity to DayAheadPrices with a single lightweight request."""
        params = {
            "limit": "1",
            "filter": json.dumps({"PriceArea": [price_area]}),
            "sort": "TimeUTC DESC",
        }
        try:
            records = await self._async_get_records(EDS_DAY_AHEAD_URL, params)
            return len(records) > 0
        except EnergiDataServiceError:
            return False

    async def async_fetch_day_ahead_prices(
        self, price_area: str, today_local: date
    ) -> list[tuple[datetime, float]]:
        """Fetch raw 15-minute spot prices (DKK/kWh ex VAT) for today and tomorrow."""
        start_local = datetime(
            today_local.year, today_local.month, today_local.day, 0, 0, tzinfo=COPENHAGEN_TZ
        )
        end_local = start_local + timedelta(days=2)

        start_utc_str = start_local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")
        end_utc_str = end_local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")

        params = {
            "start": start_utc_str,
            "end": end_utc_str,
            "filter": json.dumps({"PriceArea": [price_area]}),
            "sort": "TimeUTC ASC",
            "limit": "500",
        }

        records = await self._async_get_records(EDS_DAY_AHEAD_URL, params)
        parsed: list[tuple[datetime, float]] = []

        for record in records:
            raw_time_utc = record.get("TimeUTC")
            raw_price_dkk_mwh = record.get("DayAheadPriceDKK")
            if not raw_time_utc or raw_price_dkk_mwh is None:
                continue
            try:
                utc_dt = datetime.fromisoformat(str(raw_time_utc)).replace(
                    tzinfo=timezone.utc
                )
                local_dt = utc_dt.astimezone(COPENHAGEN_TZ)
                price_dkk_kwh = float(raw_price_dkk_mwh) / 1000.0
                parsed.append((local_dt, price_dkk_kwh))
            except (TypeError, ValueError):
                continue

        return parsed

    async def async_fetch_all_tariff_records(
        self,
        charge_owner: str,
        include_tariffs: bool,
        include_system_tariffs: bool,
        *,
        max_retries: int = MAX_RATE_LIMIT_RETRIES,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Fetch grid operator and Energinet system/tax tariffs in ONE single indexed DataHub query."""
        gln_numbers: list[str] = []
        charge_type_codes: list[str] = []
        charge_types: list[str] = ["D03"]
        owner_gln: str | None = None

        if include_tariffs and charge_owner and charge_owner != CHARGE_OWNER_NONE:
            owner_config = CHARGE_OWNERS.get(charge_owner)
            if owner_config is not None:
                owner_gln = owner_config["gln"]
                gln_numbers.append(owner_gln)
                charge_type_codes.extend(owner_config["charge_type_codes"])
                for ct in owner_config["charge_types"]:
                    if ct not in charge_types:
                        charge_types.append(ct)

        if include_system_tariffs:
            if ENERGINET_GLN not in gln_numbers:
                gln_numbers.append(ENERGINET_GLN)
            charge_type_codes.extend(ENERGINET_SYSTEM_CODES)

        if not gln_numbers or not charge_type_codes:
            return ([], [])

        params = {
            "filter": json.dumps(
                {
                    "GLN_Number": gln_numbers,
                    "ChargeTypeCode": charge_type_codes,
                    "ChargeType": charge_types,
                }
            ),
            "sort": "ValidFrom DESC",
            "limit": "200",
        }
        records = await self._async_get_records(
            EDS_DATAHUB_PRICELIST_URL, params, max_retries=max_retries
        )

        grid_records = [
            rec for rec in records if owner_gln and rec.get("GLN_Number") == owner_gln
        ]
        system_records = [
            rec
            for rec in records
            if include_system_tariffs
            and rec.get("GLN_Number") == ENERGINET_GLN
            and rec.get("ChargeTypeCode") in ENERGINET_SYSTEM_CODES
        ]
        return (grid_records, system_records)

    async def async_fetch_grid_tariff_records(
        self, charge_owner: str, *, max_retries: int = MAX_RATE_LIMIT_RETRIES
    ) -> list[dict[str, Any]]:
        """Fetch DataHub Pricelist records for the selected Danish grid operator."""
        grid_records, _ = await self.async_fetch_all_tariff_records(
            charge_owner=charge_owner,
            include_tariffs=True,
            include_system_tariffs=False,
            max_retries=max_retries,
        )
        return grid_records

    async def async_fetch_system_tariff_records(
        self, *, max_retries: int = MAX_RATE_LIMIT_RETRIES
    ) -> list[dict[str, Any]]:
        """Fetch Energinet system tariff (41000), transmission tariff (40000), and elafgift (EA-001)."""
        _, system_records = await self.async_fetch_all_tariff_records(
            charge_owner=CHARGE_OWNER_NONE,
            include_tariffs=False,
            include_system_tariffs=True,
            max_retries=max_retries,
        )
        return system_records


def _is_record_valid_for_date(record: dict[str, Any], target_date: date) -> bool:
    """Check whether a DataHub Pricelist row is active on target_date."""
    valid_from_raw = record.get("ValidFrom")
    if not valid_from_raw:
        return False
    valid_from_str = str(valid_from_raw).split("T", maxsplit=1)[0]
    target_str = target_date.isoformat()
    if valid_from_str > target_str:
        return False

    valid_to_raw = record.get("ValidTo")
    if valid_to_raw is None:
        return True
    valid_to_str = str(valid_to_raw).split("T", maxsplit=1)[0]
    return valid_to_str > target_str


def resolve_grid_tariffs_for_date(
    records: list[dict[str, Any]], target_date: date
) -> dict[int, float]:
    """Compute hourly (0..23) net grid tariff in DKK/kWh ex VAT for a date."""
    hourly_totals: dict[int, float] = {hour: 0.0 for hour in range(24)}
    seen_codes: set[str] = set()

    for record in records:
        if not _is_record_valid_for_date(record, target_date):
            continue
        code = str(record.get("ChargeTypeCode", ""))
        # Records are sorted ValidFrom DESC; use the most recent valid row per code
        if code in seen_codes:
            continue
        seen_codes.add(code)

        base_price_raw = record.get("Price1")
        base_price = float(base_price_raw) if base_price_raw is not None else 0.0
        for hour in range(24):
            raw_hour_price = record.get(f"Price{hour + 1}")
            hour_price = (
                float(raw_hour_price) if raw_hour_price is not None else base_price
            )
            hourly_totals[hour] += hour_price

    return hourly_totals


def resolve_system_tariffs_for_date(
    records: list[dict[str, Any]], target_date: date
) -> tuple[float, float, float]:
    """Return (system_tariff, transmission_tariff, electricity_tax) in DKK/kWh ex VAT."""
    code_to_key = {
        "41000": "system",
        "40000": "transmission",
        "EA-001": "elafgift",
    }
    note_to_key = {
        "Systemtarif": "system",
        "Transmissions nettarif": "transmission",
        "Elafgift": "elafgift",
    }
    resolved: dict[str, float] = {}
    for record in records:
        if not _is_record_valid_for_date(record, target_date):
            continue
        code = str(record.get("ChargeTypeCode", "")).strip()
        note = str(record.get("Note", "")).strip()
        key = code_to_key.get(code) or note_to_key.get(note)
        if key and key not in resolved and record.get("Price1") is not None:
            try:
                resolved[key] = float(record["Price1"])
            except (TypeError, ValueError):
                continue

    return (
        resolved.get("system", 0.0),
        resolved.get("transmission", 0.0),
        resolved.get("elafgift", 0.0),
    )


def build_priced_slots(
    raw_spot_slots: list[tuple[datetime, float]],
    grid_records: list[dict[str, Any]],
    system_records: list[dict[str, Any]],
    include_tariffs: bool,
    include_system_tariffs: bool,
    include_vat: bool,
    supplier_surcharge: float,
    resolution_minutes: int,
) -> list[PricedSlot]:
    """Combine raw 15-minute spot prices with tariffs, tax, surcharge, and VAT."""
    if not raw_spot_slots:
        return []

    # Optionally aggregate 15-minute spot intervals into 60-minute hourly averages
    normalized_spots: list[tuple[datetime, datetime, float]] = []
    if resolution_minutes == 60:
        hourly_buckets: dict[datetime, list[float]] = {}
        for slot_start, spot_dkk in raw_spot_slots:
            hour_start = slot_start.replace(minute=0, second=0, microsecond=0)
            hourly_buckets.setdefault(hour_start, []).append(spot_dkk)
        for hour_start in sorted(hourly_buckets):
            values = hourly_buckets[hour_start]
            avg_spot = sum(values) / len(values)
            normalized_spots.append(
                (hour_start, hour_start + timedelta(hours=1), avg_spot)
            )
    else:
        for slot_start, spot_dkk in raw_spot_slots:
            normalized_spots.append(
                (slot_start, slot_start + timedelta(minutes=15), spot_dkk)
            )

    grid_cache: dict[date, dict[int, float]] = {}
    system_cache: dict[date, tuple[float, float, float]] = {}
    vat_factor = VAT_MULTIPLIER if include_vat else 1.0

    priced: list[PricedSlot] = []
    for slot_start, slot_end, spot_ex_vat in normalized_spots:
        slot_date = slot_start.date()
        if slot_date not in grid_cache:
            grid_cache[slot_date] = (
                resolve_grid_tariffs_for_date(grid_records, slot_date)
                if include_tariffs
                else {hour: 0.0 for hour in range(24)}
            )
        if slot_date not in system_cache:
            system_cache[slot_date] = (
                resolve_system_tariffs_for_date(system_records, slot_date)
                if include_system_tariffs
                else (0.0, 0.0, 0.0)
            )

        grid_ex_vat = grid_cache[slot_date].get(slot_start.hour, 0.0)
        system_ex_vat, transmission_ex_vat, tax_ex_vat = system_cache[slot_date]

        subtotal_ex_vat = (
            spot_ex_vat
            + grid_ex_vat
            + system_ex_vat
            + transmission_ex_vat
            + tax_ex_vat
            + supplier_surcharge
        )
        total_price = subtotal_ex_vat * vat_factor

        priced.append(
            PricedSlot(
                start=slot_start,
                end=slot_end,
                total_price=total_price,
                spot_price=spot_ex_vat * vat_factor,
                grid_tariff=grid_ex_vat * vat_factor,
                system_tariff=system_ex_vat * vat_factor,
                transmission_tariff=transmission_ex_vat * vat_factor,
                electricity_tax=tax_ex_vat * vat_factor,
                supplier_surcharge=supplier_surcharge * vat_factor,
                vat_included=include_vat,
            )
        )

    return priced


def classify_price_level(
    current_slot: PricedSlot,
    today_min_slot: PricedSlot,
    today_max_slot: PricedSlot,
    low_threshold: float,
    medium_threshold: float,
    high_threshold: float,
    low_ratio: float,
    high_ratio: float,
) -> tuple[str, bool]:
    """Classify the current price level ('low', 'medium', 'high', 'extreme') and extreme-day flag."""
    current_price = current_slot.total_price
    today_min_price = today_min_slot.total_price
    today_max_price = today_max_slot.total_price
    price_span = today_max_price - today_min_price

    is_extreme_day = (
        today_min_price >= high_threshold and today_max_price >= high_threshold
    )
    is_today_highest = (
        current_slot.start == today_max_slot.start
        or current_price >= (today_max_price - 0.001)
    )

    if is_extreme_day and is_today_highest:
        return (PRICE_LEVEL_EXTREME, is_extreme_day)
    if current_price <= low_threshold:
        return (PRICE_LEVEL_LOW, is_extreme_day)
    if current_price >= high_threshold:
        return (PRICE_LEVEL_HIGH, is_extreme_day)

    relative_ratio = (
        (current_price - today_min_price) / price_span if price_span > 0 else 0.0
    )
    if relative_ratio <= low_ratio:
        level = PRICE_LEVEL_LOW
    elif relative_ratio <= high_ratio:
        level = PRICE_LEVEL_MEDIUM
    else:
        level = PRICE_LEVEL_HIGH

    if current_price >= medium_threshold and level == PRICE_LEVEL_LOW:
        level = PRICE_LEVEL_MEDIUM

    return (level, is_extreme_day)


def find_cheapest_window(
    slots: list[PricedSlot],
    duration_hours: float,
    now_local: datetime,
    resolution_minutes: int,
    not_after: datetime | None = None,
) -> CheapestWindowResult | None:
    """Find the cheapest contiguous window of duration_hours starting at or after the active slot."""
    if not slots or duration_hours <= 0:
        return None

    slot_minutes = 60 if resolution_minutes == 60 else 15
    required_slots = max(1, int(round((duration_hours * 60.0) / slot_minutes)))

    eligible_slots = [
        slot
        for slot in slots
        if slot.end > now_local
        and (not_after is None or slot.end <= not_after)
    ]
    if len(eligible_slots) < required_slots:
        return None

    best_window: list[PricedSlot] | None = None
    best_avg = float("inf")

    for start_index in range(len(eligible_slots) - required_slots + 1):
        candidate = eligible_slots[start_index : start_index + required_slots]
        # Verify strict contiguity (handles DST gaps or incomplete datasets cleanly)
        is_contiguous = all(
            candidate[idx].end == candidate[idx + 1].start
            for idx in range(len(candidate) - 1)
        )
        if not is_contiguous:
            continue
        avg_price = sum(slot.total_price for slot in candidate) / required_slots
        if avg_price < best_avg:
            best_avg = avg_price
            best_window = candidate

    if best_window is None:
        return None

    window_start = best_window[0].start
    window_end = best_window[-1].end
    prices = [slot.total_price for slot in best_window]

    return CheapestWindowResult(
        start=window_start,
        end=window_end,
        average_price=best_avg,
        min_price=min(prices),
        max_price=max(prices),
        duration_hours=round((required_slots * slot_minutes) / 60.0, 2),
        slot_count=required_slots,
        is_active_now=window_start <= now_local < window_end,
    )
