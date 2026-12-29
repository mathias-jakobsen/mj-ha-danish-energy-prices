"""Number platform for persistent Danish Energy Prices threshold controls."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DanishEnergyPricesConfigEntry
from .const import (
    CONF_THRESHOLD_HIGH,
    CONF_THRESHOLD_LOW,
    CONF_THRESHOLD_MEDIUM,
    DEFAULT_THRESHOLD_HIGH,
    DEFAULT_THRESHOLD_LOW,
    DEFAULT_THRESHOLD_MEDIUM,
    UNIT_DKK_PER_KWH,
)
from .coordinator import DanishEnergyPricesCoordinator
from .entity import DanishEnergyPricesBaseEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True)
class ThresholdDescription:
    """Definition of a persisted price threshold number entity."""

    threshold_key: str
    option_key: str
    translation_key: str
    unique_id_suffix: str
    icon: str
    default_value: float


THRESHOLD_DESCRIPTIONS: tuple[ThresholdDescription, ...] = (
    ThresholdDescription(
        threshold_key="low",
        option_key=CONF_THRESHOLD_LOW,
        translation_key="low_threshold",
        unique_id_suffix="low_threshold",
        icon="mdi:flash-outline",
        default_value=DEFAULT_THRESHOLD_LOW,
    ),
    ThresholdDescription(
        threshold_key="medium",
        option_key=CONF_THRESHOLD_MEDIUM,
        translation_key="medium_threshold",
        unique_id_suffix="medium_threshold",
        icon="mdi:flash",
        default_value=DEFAULT_THRESHOLD_MEDIUM,
    ),
    ThresholdDescription(
        threshold_key="high",
        option_key=CONF_THRESHOLD_HIGH,
        translation_key="high_threshold",
        unique_id_suffix="high_threshold",
        icon="mdi:flash-alert",
        default_value=DEFAULT_THRESHOLD_HIGH,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DanishEnergyPricesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up persistent price threshold number entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            DanishEnergyPriceThresholdNumber(entry, coordinator, description)
            for description in THRESHOLD_DESCRIPTIONS
        ]
    )


class DanishEnergyPriceThresholdNumber(DanishEnergyPricesBaseEntity, RestoreNumber):
    """Persistent number entity for an electricity price classification threshold."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0.0
    _attr_native_max_value = 10.0
    _attr_native_step = 0.05
    _attr_native_unit_of_measurement = UNIT_DKK_PER_KWH

    def __init__(
        self,
        entry: DanishEnergyPricesConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
        description: ThresholdDescription,
    ) -> None:
        """Initialize the threshold number entity."""
        super().__init__(entry, coordinator, description.unique_id_suffix)
        self._description = description
        self._attr_translation_key = description.translation_key
        self._attr_icon = description.icon
        raw_opt = entry.options.get(description.option_key)
        self._value = (
            round(float(raw_opt), 2)
            if raw_opt is not None
            else description.default_value
        )

    async def async_added_to_hass(self) -> None:
        """Load threshold from entry.options, migrating once from RestoreNumber if needed."""
        await super().async_added_to_hass()
        if self._description.option_key not in self.coordinator.entry.options:
            last_data = await self.async_get_last_number_data()
            if last_data is not None and last_data.native_value is not None:
                self._value = round(float(last_data.native_value), 2)
                self.coordinator.async_persist_threshold(
                    self._description.threshold_key,
                    self._value,
                    trigger_update=True,
                )
                return
        self.coordinator.async_set_threshold(
            self._description.threshold_key,
            self._value,
            trigger_update=True,
        )

    @property
    def native_value(self) -> float:
        """Return the current threshold value in DKK/kWh."""
        return self._value

    async def async_set_native_value(self, value: float) -> None:
        """Persist the new threshold value live in entry.options and recompute price level."""
        self._value = round(float(value), 2)
        self.coordinator.async_persist_threshold(
            self._description.threshold_key,
            self._value,
            trigger_update=True,
        )
        self.async_write_ha_state()
