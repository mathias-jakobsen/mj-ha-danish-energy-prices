"""Binary sensor platform for Danish Energy Prices cheapest window status."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DanishEnergyPricesConfigEntry
from .coordinator import DanishEnergyPricesCoordinator
from .entity import DanishEnergyPricesBaseEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DanishEnergyPricesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Danish Energy Prices binary sensors from a config entry."""
    async_add_entities(
        [DanishEnergyInCheapestWindowBinarySensor(entry, entry.runtime_data)]
    )


class DanishEnergyInCheapestWindowBinarySensor(
    DanishEnergyPricesBaseEntity, BinarySensorEntity
):
    """Binary sensor indicating whether the current time is inside the cheapest window."""

    _attr_translation_key = "in_cheapest_window"

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
    ) -> None:
        """Initialize the cheapest window active binary sensor."""
        super().__init__(entry, coordinator, "in_cheapest_window")

    @property
    def available(self) -> bool:
        """Return True when a valid upcoming cheapest window is computed."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.cheapest_window is not None
        )

    @property
    def is_on(self) -> bool:
        """Return True while the current time falls inside the cheapest window."""
        if (
            self.coordinator.data is None
            or self.coordinator.data.cheapest_window is None
        ):
            return False
        return self.coordinator.data.cheapest_window.is_active_now

    @property
    def icon(self) -> str:
        """Return a Material Design Icon reflecting active cheapest window state."""
        return "mdi:timer-check" if self.is_on else "mdi:timer-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the active cheapest window metadata."""
        if (
            self.coordinator.data is None
            or self.coordinator.data.cheapest_window is None
        ):
            return {}
        return self.coordinator.data.cheapest_window.to_dict(self.coordinator.decimals)
