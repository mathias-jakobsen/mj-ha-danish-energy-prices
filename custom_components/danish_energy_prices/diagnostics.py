"""Diagnostics support for the Danish Energy Prices integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import DanishEnergyPricesConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DanishEnergyPricesConfigEntry
) -> dict[str, Any]:
    """Return diagnostic data for a Danish Energy Prices config entry."""
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    decimals = coordinator.decimals

    current_slot_info: dict[str, Any] | None = None
    if snapshot and snapshot.current_slot is not None:
        slot = snapshot.current_slot
        current_slot_info = {
            "start": slot.start.isoformat(),
            "end": slot.end.isoformat(),
            "total_price": round(slot.total_price, decimals),
            "spot_price": round(slot.spot_price, decimals),
            "grid_tariff": round(slot.grid_tariff, decimals),
            "system_tariff": round(slot.system_tariff, decimals),
            "transmission_tariff": round(slot.transmission_tariff, decimals),
            "electricity_tax": round(slot.electricity_tax, decimals),
            "supplier_surcharge": round(slot.supplier_surcharge, decimals),
            "vat_included": slot.vat_included,
        }

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "thresholds": {
            "low": coordinator.threshold_low,
            "medium": coordinator.threshold_medium,
            "high": coordinator.threshold_high,
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "price_area": coordinator.price_area,
            "charge_owner": coordinator.charge_owner,
            "resolution_minutes": coordinator.resolution_minutes,
            "today_valid": snapshot.today_valid if snapshot else False,
            "tomorrow_valid": snapshot.tomorrow_valid if snapshot else False,
            "today_slot_count": len(snapshot.today_slots) if snapshot else 0,
            "tomorrow_slot_count": len(snapshot.tomorrow_slots) if snapshot else 0,
            "price_level": snapshot.price_level if snapshot else None,
            "is_extreme_day": snapshot.is_extreme_day if snapshot else False,
            "current_slot": current_slot_info,
            "cheapest_window": (
                snapshot.cheapest_window.to_dict(decimals)
                if snapshot and snapshot.cheapest_window
                else None
            ),
            "last_spot_fetch_utc": (
                snapshot.last_spot_fetch_utc.isoformat()
                if snapshot and snapshot.last_spot_fetch_utc
                else None
            ),
            "last_tariff_fetch_utc": (
                snapshot.last_tariff_fetch_utc.isoformat()
                if snapshot and snapshot.last_tariff_fetch_utc
                else None
            ),
        },
    }
