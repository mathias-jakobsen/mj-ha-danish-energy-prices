"""Base entity definitions for the Danish Energy Prices integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PRICE_AREA, DEFAULT_PRICE_AREA, DOMAIN
from .coordinator import DanishEnergyPricesCoordinator


def build_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Build consistent DeviceInfo grouping all entities for a config entry."""
    price_area = entry.options.get(
        CONF_PRICE_AREA, entry.data.get(CONF_PRICE_AREA, DEFAULT_PRICE_AREA)
    )
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Energinet Energi Data Service",
        model=f"Danish electricity prices ({price_area})",
        entry_type=DeviceEntryType.SERVICE,
    )


class DanishEnergyPricesBaseEntity(
    CoordinatorEntity[DanishEnergyPricesCoordinator]
):
    """Shared base class for all Danish Energy Prices entities."""

    _attr_has_entity_name = True
    _attr_attribution = "Data by Energinet Energi Data Service"

    def __init__(
        self,
        entry: ConfigEntry,
        coordinator: DanishEnergyPricesCoordinator,
        unique_id_suffix: str,
    ) -> None:
        """Initialize shared entity metadata and device link."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{unique_id_suffix}"
        self._attr_device_info = build_device_info(entry)
