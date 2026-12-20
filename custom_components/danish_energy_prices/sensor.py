"""Sensor platform for Danish Energy Prices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DanishEnergyPricesConfigEntry
from .client import PricedSlot
from .const import (
    PRICE_LEVEL_EXTREME,
    PRICE_LEVEL_HIGH,
    PRICE_LEVEL_LOW,
    PRICE_LEVEL_MEDIUM,
    PRICE_LEVEL_OPTIONS,
    UNIT_DKK_PER_KWH,
)
from .coordinator import DanishEnergyPricesCoordinator, EnergyPricesSnapshot
from .entity import DanishEnergyPricesBaseEntity

PARALLEL_UPDATES = 0

PRICE_LEVEL_ICONS: dict[str, str] = {
    PRICE_LEVEL_LOW: "mdi:flash-outline",
    PRICE_LEVEL_MEDIUM: "mdi:flash",
    PRICE_LEVEL_HIGH: "mdi:flash-alert",
    PRICE_LEVEL_EXTREME: "mdi:alert-octagon",
}


@dataclass(frozen=True)
class SummarySlotDescription:
    """Description of a daily min/max summary price sensor."""

    unique_id_suffix: str
    translation_key: str
    icon: str
    slot_getter: Callable[[EnergyPricesSnapshot], PricedSlot | None]


SUMMARY_SLOT_DESCRIPTIONS: tuple[SummarySlotDescription, ...] = (
    SummarySlotDescription(
        unique_id_suffix="today_lowest",
        translation_key="today_lowest",
        icon="mdi:arrow-down-bold-circle-outline",
        slot_getter=lambda snapshot: snapshot.today_min,
    ),
    SummarySlotDescription(
        unique_id_suffix="today_highest",
        translation_key="today_highest",
        icon="mdi:arrow-up-bold-circle-outline",
        slot_getter=lambda snapshot: snapshot.today_max,
    ),
    SummarySlotDescription(
        unique_id_suffix="remaining_today_lowest",
        translation_key="remaining_today_lowest",
        icon="mdi:clock-check-outline",
        slot_getter=lambda snapshot: snapshot.today_remaining_min,
    ),
    SummarySlotDescription(
        unique_id_suffix="tomorrow_lowest",
        translation_key="tomorrow_lowest",
        icon="mdi:calendar-arrow-right",
        slot_getter=lambda snapshot: snapshot.tomorrow_min,
    ),
    SummarySlotDescription(
        unique_id_suffix="tomorrow_highest",
        translation_key="tomorrow_highest",
        icon="mdi:calendar-alert",
        slot_getter=lambda snapshot: snapshot.tomorrow_max,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DanishEnergyPricesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Danish Energy Prices sensors from a config entry."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        DanishEnergyCurrentPriceSensor(entry, coordinator),
        DanishEnergyPriceLevelSensor(entry, coordinator),
        DanishEnergyCheapestWindowSensor(entry, coordinator),
    ]
    entities.extend(
        DanishEnergySummarySlotSensor(entry, coordinator, description)
        for description in SUMMARY_SLOT_DESCRIPTIONS
    )
    async_add_entities(entities)


class DanishEnergyCurrentPriceSensor(DanishEnergyPricesBaseEntity, SensorEntity):
    """Main electricity price sensor with full price breakdown and daily arrays."""

    _attr_translation_key = "current_price"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UNIT_DKK_PER_KWH
    _attr_icon = "mdi:lightning-bolt-circle"

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
    ) -> None:
        """Initialize the current price sensor."""
        super().__init__(entry, coordinator, "current_price")
        self._attr_suggested_display_precision = coordinator.decimals

    @property
    def available(self) -> bool:
        """Return True when an active price slot is available."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.current_slot is not None
        )

    @property
    def native_value(self) -> float | None:
        """Return the current total electricity price in DKK/kWh."""
        if self.coordinator.data is None or self.coordinator.data.current_slot is None:
            return None
        return round(
            self.coordinator.data.current_slot.total_price, self.coordinator.decimals
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return price breakdown, daily summaries, and raw_today/raw_tomorrow arrays."""
        snapshot = self.coordinator.data
        if snapshot is None:
            return {}

        decimals = self.coordinator.decimals
        current = snapshot.current_slot

        attributes: dict[str, Any] = {
            "price_area": self.coordinator.price_area,
            "charge_owner": self.coordinator.charge_owner,
            "resolution_minutes": self.coordinator.resolution_minutes,
            "vat_included": self.coordinator.include_vat,
            "today_valid": snapshot.today_valid,
            "tomorrow_valid": snapshot.tomorrow_valid,
            "today_min": (
                snapshot.today_min.to_summary_dict(decimals)
                if snapshot.today_min
                else None
            ),
            "today_max": (
                snapshot.today_max.to_summary_dict(decimals)
                if snapshot.today_max
                else None
            ),
            "today_remaining_min": (
                snapshot.today_remaining_min.to_summary_dict(decimals)
                if snapshot.today_remaining_min
                else None
            ),
            "tomorrow_min": (
                snapshot.tomorrow_min.to_summary_dict(decimals)
                if snapshot.tomorrow_min
                else None
            ),
            "tomorrow_max": (
                snapshot.tomorrow_max.to_summary_dict(decimals)
                if snapshot.tomorrow_max
                else None
            ),
            "today": [round(slot.total_price, decimals) for slot in snapshot.today_slots],
            "tomorrow": [
                round(slot.total_price, decimals) for slot in snapshot.tomorrow_slots
            ],
            "raw_today": [slot.to_raw_dict(decimals) for slot in snapshot.today_slots],
            "raw_tomorrow": [
                slot.to_raw_dict(decimals) for slot in snapshot.tomorrow_slots
            ],
        }

        if current is not None:
            attributes.update(
                {
                    "spot_price": round(current.spot_price, decimals),
                    "grid_tariff": round(current.grid_tariff, decimals),
                    "system_tariff": round(current.system_tariff, decimals),
                    "transmission_tariff": round(current.transmission_tariff, decimals),
                    "electricity_tax": round(current.electricity_tax, decimals),
                    "supplier_surcharge": round(current.supplier_surcharge, decimals),
                    "current_slot_start": current.start.isoformat(),
                    "current_slot_end": current.end.isoformat(),
                }
            )

        return attributes


class DanishEnergyPriceLevelSensor(DanishEnergyPricesBaseEntity, SensorEntity):
    """Enum sensor exposing the classified electricity price level."""

    _attr_translation_key = "price_level"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = PRICE_LEVEL_OPTIONS

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
    ) -> None:
        """Initialize the price level sensor."""
        super().__init__(entry, coordinator, "price_level")

    @property
    def available(self) -> bool:
        """Return True when current price data is available."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.current_slot is not None
        )

    @property
    def native_value(self) -> str | None:
        """Return the classified price level ('low', 'medium', 'high', 'extreme')."""
        if self.coordinator.data is None or self.coordinator.data.current_slot is None:
            return None
        return self.coordinator.data.price_level

    @property
    def icon(self) -> str:
        """Return a dynamic icon matching the active price level."""
        level = self.native_value or PRICE_LEVEL_MEDIUM
        return PRICE_LEVEL_ICONS.get(level, "mdi:flash")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return current price, extreme-day flag, and active thresholds."""
        snapshot = self.coordinator.data
        if snapshot is None:
            return {}
        decimals = self.coordinator.decimals
        return {
            "current_price": (
                round(snapshot.current_slot.total_price, decimals)
                if snapshot.current_slot
                else None
            ),
            "is_extreme_day": snapshot.is_extreme_day,
            "low_threshold": self.coordinator.threshold_low,
            "medium_threshold": self.coordinator.threshold_medium,
            "high_threshold": self.coordinator.threshold_high,
        }


class DanishEnergySummarySlotSensor(DanishEnergyPricesBaseEntity, SensorEntity):
    """Summary price sensor exposing a daily min or max price and its time window."""

    _attr_native_unit_of_measurement = UNIT_DKK_PER_KWH
    _attr_suggested_display_precision = 2

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
        description: SummarySlotDescription,
    ) -> None:
        """Initialize a daily summary min/max sensor."""
        super().__init__(entry, coordinator, description.unique_id_suffix)
        self._description = description
        self._attr_translation_key = description.translation_key
        self._attr_icon = description.icon

    @property
    def _slot(self) -> PricedSlot | None:
        """Return the resolved summary slot from the current snapshot."""
        if self.coordinator.data is None:
            return None
        return self._description.slot_getter(self.coordinator.data)

    @property
    def available(self) -> bool:
        """Return True only when the target summary slot is populated."""
        return super().available and self._slot is not None

    @property
    def native_value(self) -> float | None:
        """Return the summary slot price rounded to 2 decimals."""
        slot = self._slot
        if slot is None:
            return None
        return round(slot.total_price, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return slot timestamp and human-readable time window."""
        slot = self._slot
        if slot is None:
            return {}
        return {
            "hour": slot.start.isoformat(),
            "start": slot.start.isoformat(),
            "end": slot.end.isoformat(),
            "time_window": f"{slot.start.strftime('%H:%M')} - {slot.end.strftime('%H:%M')}",
        }


class DanishEnergyCheapestWindowSensor(DanishEnergyPricesBaseEntity, SensorEntity):
    """Sensor exposing the average price and time window of the cheapest upcoming block."""

    _attr_translation_key = "cheapest_window"
    _attr_native_unit_of_measurement = UNIT_DKK_PER_KWH
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:clock-fast"

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
    ) -> None:
        """Initialize the cheapest contiguous window sensor."""
        super().__init__(entry, coordinator, "cheapest_window")

    @property
    def available(self) -> bool:
        """Return True when a valid upcoming cheapest window is available."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.cheapest_window is not None
        )

    @property
    def native_value(self) -> float | None:
        """Return the average electricity price during the cheapest window."""
        if (
            self.coordinator.data is None
            or self.coordinator.data.cheapest_window is None
        ):
            return None
        return round(
            self.coordinator.data.cheapest_window.average_price,
            self.coordinator.decimals,
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return window start, end, formatted time_window, min/max, and active flag."""
        if (
            self.coordinator.data is None
            or self.coordinator.data.cheapest_window is None
        ):
            return {}
        return self.coordinator.data.cheapest_window.to_dict(self.coordinator.decimals)
