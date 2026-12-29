"""Unit tests for Danish Energy Prices threshold persistence, pricing, services, and config flows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import sys
import types
from typing import Any
import unittest


def _install_stubs() -> None:
    if "homeassistant.const" in sys.modules:
        return

    def _mk(name: str) -> types.ModuleType:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        return mod

    _mk("homeassistant")
    const = _mk("homeassistant.const")
    core = _mk("homeassistant.core")
    exceptions = _mk("homeassistant.exceptions")
    config_entries = _mk("homeassistant.config_entries")
    _mk("homeassistant.helpers")
    aiohttp_client = _mk("homeassistant.helpers.aiohttp_client")
    cv = _mk("homeassistant.helpers.config_validation")
    dr = _mk("homeassistant.helpers.device_registry")
    entity_platform = _mk("homeassistant.helpers.entity_platform")
    event_mod = _mk("homeassistant.helpers.event")
    selector = _mk("homeassistant.helpers.selector")
    storage = _mk("homeassistant.helpers.storage")
    typing_mod = _mk("homeassistant.helpers.typing")
    uc = _mk("homeassistant.helpers.update_coordinator")
    _mk("homeassistant.util")
    dt_mod = _mk("homeassistant.util.dt")
    _mk("homeassistant.components")
    number_mod = _mk("homeassistant.components.number")
    sensor_mod = _mk("homeassistant.components.sensor")
    binary_sensor_mod = _mk("homeassistant.components.binary_sensor")

    if "aiohttp" not in sys.modules:
        aio = _mk("aiohttp")
        aio.ClientSession = object
        aio.ClientError = Exception
        aio.ClientTimeout = lambda **kwargs: kwargs

    if "voluptuous" not in sys.modules:
        vol = _mk("voluptuous")

        class _M:
            def __init__(self, key: Any, default: Any = None, description: Any = None) -> None:
                self.schema = key
                self.default = default

        vol.Schema = lambda s: (lambda d: d)
        vol.Optional = _M
        vol.Required = _M
        vol.All = lambda *a: a[0]
        vol.Coerce = lambda t: t
        vol.Range = lambda **kw: (lambda v: v)

    class Platform:
        NUMBER = "number"
        SENSOR = "sensor"
        BINARY_SENSOR = "binary_sensor"

    class EntityCategory:
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    const.Platform = Platform
    const.EntityCategory = EntityCategory
    const.CONF_NAME = "name"

    class _HAError(Exception):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(args[0] if args else kwargs.get("translation_key", "error"))

    exceptions.HomeAssistantError = _HAError
    core.HomeAssistant = object
    core.ServiceCall = object
    core.ServiceResponse = dict
    core.SupportsResponse = types.SimpleNamespace(ONLY="only")
    core.CALLBACK_TYPE = Any
    core.callback = lambda fn: fn

    class _ConfigEntry:
        def __init__(self, *, entry_id: str = "e1", title: str = "Prices", data: dict | None = None, options: dict | None = None) -> None:
            self.entry_id = entry_id
            self.title = title
            self.data = dict(data or {})
            self.options = dict(options or {})
            self.runtime_data: Any = None

        def add_update_listener(self, fn: Any) -> Any:
            return lambda: None

        def async_on_unload(self, fn: Any) -> None:
            return None

    class _Flow:
        def __init__(self) -> None:
            self.hass: Any = None
            self.config_entry: Any = None
            self._reconfigure_entry: Any = None

        async def async_set_unique_id(self, uid: str) -> None:
            self._uid = uid

        def _abort_if_unique_id_configured(self) -> None:
            return None

        def _get_reconfigure_entry(self) -> Any:
            return self._reconfigure_entry

        def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "create_entry", **kwargs}

        def async_update_reload_and_abort(self, entry: Any, **kwargs: Any) -> dict[str, Any]:
            if "data" in kwargs:
                entry.data = dict(kwargs["data"])
            return {"type": "abort", "reason": "reconfigure_successful"}

    class _ConfigFlow(_Flow):
        def __init_subclass__(cls, **kwargs: Any) -> None:
            super().__init_subclass__()

    config_entries.ConfigEntry = _ConfigEntry
    config_entries.ConfigFlow = _ConfigFlow
    config_entries.ConfigFlowResult = dict
    config_entries.OptionsFlow = _Flow

    aiohttp_client.async_get_clientsession = lambda hass: object()
    cv.config_entry_only_config_schema = lambda domain: (lambda c: c)
    cv.string = str
    dr.DeviceEntryType = types.SimpleNamespace(SERVICE="service")
    dr.DeviceInfo = dict
    entity_platform.AddEntitiesCallback = Any
    event_mod.async_track_point_in_utc_time = lambda hass, cb, dt: (lambda: None)
    event_mod.async_track_time_change = lambda hass, cb, **kwargs: (lambda: None)
    event_mod.async_call_later = lambda hass, delay, cb: (lambda: None)

    class _Sel:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

    for name in (
        "BooleanSelector",
        "NumberSelector",
        "NumberSelectorConfig",
        "SelectSelector",
        "SelectSelectorConfig",
        "TextSelector",
        "TextSelectorConfig",
    ):
        setattr(selector, name, _Sel)
    selector.NumberSelectorMode = types.SimpleNamespace(BOX="box")
    selector.SelectSelectorMode = types.SimpleNamespace(DROPDOWN="dropdown")

    class _Store:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self._data: Any = None

        async def async_load(self) -> Any:
            return self._data

        async def async_save(self, data: Any) -> None:
            self._data = data

        async def async_remove(self) -> None:
            self._data = None

    storage.Store = _Store
    typing_mod.ConfigType = dict

    class _DUC:
        def __class_getitem__(cls, item: Any) -> type:
            return cls

        def __init__(self, hass: Any, logger: Any, *, name: str, update_interval: Any = None) -> None:
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_interval = update_interval
            self.data: Any = None

        def async_set_updated_data(self, data: Any) -> None:
            self.data = data

    class _CE:
        def __class_getitem__(cls, item: Any) -> type:
            return cls

        def __init__(self, coordinator: Any) -> None:
            self.coordinator = coordinator

        async def async_added_to_hass(self) -> None:
            return None

        def async_write_ha_state(self) -> None:
            return None

    uc.DataUpdateCoordinator = _DUC
    uc.CoordinatorEntity = _CE
    uc.UpdateFailed = Exception

    dt_mod.DEFAULT_TIME_ZONE = timezone.utc
    dt_mod.utcnow = lambda: datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    dt_mod.parse_datetime = lambda s: datetime.fromisoformat(s) if "T" in s else None
    dt_mod.as_local = lambda d: d

    class _RestoreNumber:
        _last_value: float | None = None

        async def async_added_to_hass(self) -> None:
            return None

        async def async_get_last_number_data(self) -> Any:
            if self._last_value is None:
                return None
            return types.SimpleNamespace(native_value=self._last_value)

    number_mod.RestoreNumber = _RestoreNumber
    number_mod.NumberMode = types.SimpleNamespace(BOX="box")
    sensor_mod.SensorEntity = object
    binary_sensor_mod.BinarySensorEntity = object


_install_stubs()

from custom_components.danish_energy_prices import (  # noqa: E402
    _async_options_update_listener,
)
from custom_components.danish_energy_prices.config_flow import (  # noqa: E402
    DanishEnergyPricesOptionsFlow,
)
from custom_components.danish_energy_prices.const import (  # noqa: E402
    CONF_CHEAPEST_WINDOW_HOURS,
    CONF_DECIMALS,
    CONF_HIGH_RATIO,
    CONF_INCLUDE_SYSTEM_TARIFFS,
    CONF_INCLUDE_TARIFFS,
    CONF_INCLUDE_VAT,
    CONF_LOW_RATIO,
    CONF_RESOLUTION_MINUTES,
    CONF_SUPPLIER_SURCHARGE,
    CONF_THRESHOLD_LOW,
    CONF_THRESHOLD_MEDIUM,
    PRICE_LEVEL_EXTREME,
    PRICE_LEVEL_HIGH,
    PRICE_LEVEL_LOW,
    PRICE_LEVEL_MEDIUM,
)
from custom_components.danish_energy_prices.coordinator import (  # noqa: E402
    DanishEnergyPricesCoordinator,
)
from custom_components.danish_energy_prices.number import (  # noqa: E402
    THRESHOLD_DESCRIPTIONS,
    DanishEnergyPriceThresholdNumber,
)
from homeassistant.config_entries import ConfigEntry  # noqa: E402


class _FakeHass:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.reloaded: list[str] = []

        class _CEs:
            def __init__(self, outer: _FakeHass) -> None:
                self._outer = outer

            def async_update_entry(self, entry: Any, *, options: dict[str, Any] | None = None) -> None:
                if options is not None:
                    entry.options = dict(options)

            async def async_reload(self, entry_id: str) -> None:
                self._outer.reloaded.append(entry_id)

        self.config_entries = _CEs(self)


class TestDanishEnergyPrices(unittest.IsolatedAsyncioTestCase):
    """Verify live entry.options threshold persistence, legacy migration, and options flow."""

    async def test_live_threshold_persistence_and_legacy_migration(self) -> None:
        hass = _FakeHass()
        entry = ConfigEntry(entry_id="dep_1", data={"price_area": "DK1", "charge_owner": "none"})
        coordinator = DanishEnergyPricesCoordinator(hass, entry)  # type: ignore[arg-type]
        entry.runtime_data = coordinator

        low_num = DanishEnergyPriceThresholdNumber(entry, coordinator, THRESHOLD_DESCRIPTIONS[0])
        # Simulate legacy RestoreNumber value of 1.35 DKK/kWh -> migrates once into entry.options
        low_num._last_value = 1.35
        await low_num.async_added_to_hass()
        self.assertEqual(low_num.native_value, 1.35)
        self.assertEqual(entry.options[CONF_THRESHOLD_LOW], 1.35)

        # Setting new value persists live without triggering entry reload
        await low_num.async_set_native_value(1.85)
        self.assertEqual(entry.options[CONF_THRESHOLD_LOW], 1.85)
        self.assertEqual(coordinator.threshold_low, 1.85)

        coordinator.is_internal_option_update = True
        await _async_options_update_listener(hass, entry)  # type: ignore[arg-type]
        self.assertEqual(hass.reloaded, [])
        coordinator.is_internal_option_update = False
        await _async_options_update_listener(hass, entry)  # type: ignore[arg-type]
        self.assertEqual(hass.reloaded, ["dep_1"])

    async def test_options_flow_validation_and_threshold_preservation(self) -> None:
        entry = ConfigEntry(
            entry_id="dep_2",
            options={CONF_THRESHOLD_LOW: 1.4, CONF_THRESHOLD_MEDIUM: 2.6},
        )
        flow = DanishEnergyPricesOptionsFlow()
        flow.config_entry = entry

        # Invalid ratios rejected
        err = await flow.async_step_init(
            {
                CONF_INCLUDE_TARIFFS: True,
                CONF_INCLUDE_SYSTEM_TARIFFS: True,
                CONF_INCLUDE_VAT: True,
                CONF_SUPPLIER_SURCHARGE: 0.0,
                CONF_RESOLUTION_MINUTES: "60",
                CONF_CHEAPEST_WINDOW_HOURS: 2.0,
                CONF_DECIMALS: 3,
                CONF_LOW_RATIO: 0.7,
                CONF_HIGH_RATIO: 0.5,
            }
        )
        self.assertEqual(err["type"], "form")
        self.assertEqual(err["errors"]["base"], "invalid_ratios")

        # Valid save preserves live thresholds in options
        ok = await flow.async_step_init(
            {
                CONF_INCLUDE_TARIFFS: True,
                CONF_INCLUDE_SYSTEM_TARIFFS: True,
                CONF_INCLUDE_VAT: True,
                CONF_SUPPLIER_SURCHARGE: 0.1,
                CONF_RESOLUTION_MINUTES: "60",
                CONF_CHEAPEST_WINDOW_HOURS: 3.0,
                CONF_DECIMALS: 3,
                CONF_LOW_RATIO: 0.25,
                CONF_HIGH_RATIO: 0.66,
            }
        )
        self.assertEqual(ok["type"], "create_entry")
        self.assertEqual(ok["data"][CONF_THRESHOLD_LOW], 1.4)
        self.assertEqual(ok["data"][CONF_THRESHOLD_MEDIUM], 2.6)
        self.assertEqual(ok["data"][CONF_CHEAPEST_WINDOW_HOURS], 3.0)

    def test_price_level_classification_and_cheapest_window(self) -> None:
        hass = _FakeHass()
        entry = ConfigEntry(
            entry_id="dep_3",
            data={"price_area": "DK1", "charge_owner": "none", "include_tariffs": False, "include_system_tariffs": False, "include_vat": False},
            options={CONF_THRESHOLD_LOW: 1.5, CONF_THRESHOLD_MEDIUM: 2.5, "high_threshold": 3.5},
        )
        coordinator = DanishEnergyPricesCoordinator(hass, entry)  # type: ignore[arg-type]
        base = datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc)
        coordinator._raw_spot_slots = [
            (base + timedelta(hours=h), 1.0 if h in (14, 15) else 3.0)
            for h in range(24)
        ]
        snapshot = coordinator._build_snapshot(base + timedelta(hours=14))
        coordinator.async_set_updated_data(snapshot)
        self.assertEqual(snapshot.price_level, PRICE_LEVEL_LOW)
        window = coordinator.get_cheapest_window(duration_hours=2.0)
        self.assertIsNotNone(window)
        assert window is not None
        self.assertEqual(window.average_price, 1.0)


if __name__ == "__main__":
    unittest.main()
