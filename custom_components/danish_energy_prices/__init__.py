"""The Danish Energy Prices integration."""

from __future__ import annotations

from datetime import datetime

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .const import DOMAIN, PLATFORMS, SERVICE_GET_CHEAPEST_WINDOW, STORAGE_VERSION
from .coordinator import DanishEnergyPricesCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_GET_CHEAPEST_WINDOW_SCHEMA = vol.Schema(
    {
        vol.Required("duration_hours"): vol.All(
            vol.Coerce(float), vol.Range(min=0.25, max=24.0)
        ),
        vol.Optional("not_after"): cv.string,
        vol.Optional("config_entry_id"): cv.string,
    }
)

type DanishEnergyPricesConfigEntry = ConfigEntry[DanishEnergyPricesCoordinator]


def _resolve_target_entry(
    hass: HomeAssistant, config_entry_id: str | None
) -> DanishEnergyPricesConfigEntry:
    """Resolve the target loaded config entry for a service action call."""
    entries = hass.config_entries.async_entries(DOMAIN)
    loaded_entries = [
        entry
        for entry in entries
        if hasattr(entry, "runtime_data") and entry.runtime_data is not None
    ]
    if config_entry_id:
        for entry in loaded_entries:
            if entry.entry_id == config_entry_id:
                return entry
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="config_entry_not_found",
            translation_placeholders={"entry_id": config_entry_id},
        )
    if not loaded_entries:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="no_loaded_entry",
        )
    return loaded_entries[0]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register Danish Energy Prices service actions."""

    async def async_handle_get_cheapest_window(call: ServiceCall) -> ServiceResponse:
        """Return the cheapest contiguous upcoming electricity price window."""
        duration_hours = float(call.data["duration_hours"])
        not_after_raw: str | None = call.data.get("not_after")
        config_entry_id: str | None = call.data.get("config_entry_id")

        not_after_dt: datetime | None = None
        if not_after_raw:
            parsed = dt_util.parse_datetime(not_after_raw)
            if parsed is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_not_after",
                    translation_placeholders={"value": not_after_raw},
                )
            not_after_dt = (
                dt_util.as_local(parsed)
                if parsed.tzinfo is not None
                else parsed.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            )

        entry = _resolve_target_entry(hass, config_entry_id)
        coordinator = entry.runtime_data
        window = coordinator.get_cheapest_window(
            duration_hours=duration_hours,
            not_after=not_after_dt,
        )
        if window is None:
            return {
                "found": False,
                "start": None,
                "end": None,
                "time_window": None,
                "average_price": None,
                "min_price": None,
                "max_price": None,
                "duration_hours": duration_hours,
                "slot_count": 0,
                "is_active_now": False,
            }

        return window.to_dict(coordinator.decimals)

    if not hass.services.has_service(DOMAIN, SERVICE_GET_CHEAPEST_WINDOW):
        hass.services.async_register(
            DOMAIN,
            SERVICE_GET_CHEAPEST_WINDOW,
            async_handle_get_cheapest_window,
            schema=SERVICE_GET_CHEAPEST_WINDOW_SCHEMA,
            supports_response=SupportsResponse.ONLY,
        )

    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: DanishEnergyPricesConfigEntry
) -> bool:
    """Set up Danish Energy Prices from a config entry."""
    coordinator = DanishEnergyPricesCoordinator(hass, entry)

    has_cached_data = await coordinator.async_load_cache()
    if not has_cached_data:
        await coordinator.async_config_entry_first_refresh()

    coordinator.async_start_slot_timer()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if has_cached_data and coordinator.needs_background_refresh():
        hass.async_create_task(coordinator.async_refresh())

    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: DanishEnergyPricesConfigEntry
) -> bool:
    """Unload a Danish Energy Prices config entry."""
    entry.runtime_data.async_stop_slot_timer()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant, entry: DanishEnergyPricesConfigEntry
) -> None:
    """Remove persisted Store cache when the config entry is deleted."""
    store: Store[dict[str, object]] = Store(
        hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
    )
    await store.async_remove()


async def _async_options_update_listener(
    hass: HomeAssistant, entry: DanishEnergyPricesConfigEntry
) -> None:
    """Reload the entry when structural options change (skip live threshold updates)."""
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is not None and getattr(coordinator, "is_internal_option_update", False):
        return
    await hass.config_entries.async_reload(entry.entry_id)
