"""Config flow, reconfiguration flow, and options flow for Danish Energy Prices."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .charge_owners import CHARGE_OWNER_OPTIONS
from .client import COPENHAGEN_TZ, EnergiDataServiceClient, EnergiDataServiceError
from homeassistant.util import dt as dt_util
from .const import (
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
    DEFAULT_CHARGE_OWNER,
    DEFAULT_CHEAPEST_WINDOW_HOURS,
    DEFAULT_DECIMALS,
    DEFAULT_HIGH_RATIO,
    DEFAULT_INCLUDE_SYSTEM_TARIFFS,
    DEFAULT_INCLUDE_TARIFFS,
    DEFAULT_INCLUDE_VAT,
    DEFAULT_LOW_RATIO,
    DEFAULT_NAME,
    DEFAULT_PRICE_AREA,
    DEFAULT_RESOLUTION_MINUTES,
    DEFAULT_SUPPLIER_SURCHARGE,
    DOMAIN,
    PRICE_AREAS,
    RESOLUTION_OPTIONS,
)

PRICE_AREA_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[area.lower() for area in PRICE_AREAS],
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="price_area",
    )
)

CHARGE_OWNER_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=CHARGE_OWNER_OPTIONS,
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="charge_owner",
    )
)

RESOLUTION_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=RESOLUTION_OPTIONS,
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="resolution_minutes",
    )
)

SURCHARGE_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=-2.0,
        max=5.0,
        step=0.01,
        unit_of_measurement="DKK/kWh",
        mode=NumberSelectorMode.BOX,
    )
)

WINDOW_HOURS_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=0.25,
        max=12.0,
        step=0.25,
        unit_of_measurement="h",
        mode=NumberSelectorMode.BOX,
    )
)

RATIO_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=0.05,
        max=0.95,
        step=0.01,
        mode=NumberSelectorMode.BOX,
    )
)

DECIMALS_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=2,
        max=4,
        step=1,
        mode=NumberSelectorMode.BOX,
    )
)


class DanishEnergyPricesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle config flow and reconfiguration flow for Danish Energy Prices."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure Danish Energy Prices via UI."""
        errors: dict[str, str] = {}

        if user_input is not None:
            price_area = str(user_input[CONF_PRICE_AREA]).upper()
            charge_owner = str(user_input[CONF_CHARGE_OWNER])
            title = (user_input.get(CONF_NAME) or "").strip() or DEFAULT_NAME

            client = EnergiDataServiceClient(async_get_clientsession(self.hass))
            now_utc = dt_util.utcnow()
            today_local = now_utc.astimezone(COPENHAGEN_TZ).date()
            try:
                prefetched_slots = await client.async_fetch_day_ahead_prices(
                    price_area, today_local
                )
            except EnergiDataServiceError:
                prefetched_slots = []

            if not prefetched_slots:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(f"{price_area}_{charge_owner}".lower())
                self._abort_if_unique_id_configured()

                # Hand off prefetched spot prices so setup avoids a duplicate API call
                domain_store = self.hass.data.setdefault(DOMAIN, {})
                domain_store.setdefault("prefetched_spots", {})[price_area] = {
                    "slots": prefetched_slots,
                    "fetch_date": today_local,
                    "fetched_at_utc": now_utc,
                }

                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_PRICE_AREA: price_area,
                        CONF_CHARGE_OWNER: charge_owner,
                        CONF_INCLUDE_TARIFFS: bool(user_input[CONF_INCLUDE_TARIFFS]),
                        CONF_INCLUDE_SYSTEM_TARIFFS: bool(
                            user_input[CONF_INCLUDE_SYSTEM_TARIFFS]
                        ),
                        CONF_INCLUDE_VAT: bool(user_input[CONF_INCLUDE_VAT]),
                        CONF_SUPPLIER_SURCHARGE: float(
                            user_input[CONF_SUPPLIER_SURCHARGE]
                        ),
                        CONF_RESOLUTION_MINUTES: str(
                            user_input[CONF_RESOLUTION_MINUTES]
                        ),
                        CONF_CHEAPEST_WINDOW_HOURS: float(
                            user_input[CONF_CHEAPEST_WINDOW_HOURS]
                        ),
                        CONF_DECIMALS: DEFAULT_DECIMALS,
                        CONF_LOW_RATIO: DEFAULT_LOW_RATIO,
                        CONF_HIGH_RATIO: DEFAULT_HIGH_RATIO,
                    },
                )

        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): TextSelector(
                    TextSelectorConfig()
                ),
                vol.Required(
                    CONF_PRICE_AREA, default=DEFAULT_PRICE_AREA.lower()
                ): PRICE_AREA_SELECTOR,
                vol.Required(
                    CONF_CHARGE_OWNER, default=DEFAULT_CHARGE_OWNER
                ): CHARGE_OWNER_SELECTOR,
                vol.Required(
                    CONF_INCLUDE_TARIFFS, default=DEFAULT_INCLUDE_TARIFFS
                ): BooleanSelector(),
                vol.Required(
                    CONF_INCLUDE_SYSTEM_TARIFFS,
                    default=DEFAULT_INCLUDE_SYSTEM_TARIFFS,
                ): BooleanSelector(),
                vol.Required(
                    CONF_INCLUDE_VAT, default=DEFAULT_INCLUDE_VAT
                ): BooleanSelector(),
                vol.Required(
                    CONF_SUPPLIER_SURCHARGE, default=DEFAULT_SUPPLIER_SURCHARGE
                ): SURCHARGE_SELECTOR,
                vol.Required(
                    CONF_RESOLUTION_MINUTES, default=DEFAULT_RESOLUTION_MINUTES
                ): RESOLUTION_SELECTOR,
                vol.Required(
                    CONF_CHEAPEST_WINDOW_HOURS, default=DEFAULT_CHEAPEST_WINDOW_HOURS
                ): WINDOW_HOURS_SELECTOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reconfigure price area and grid operator without recreating entities."""
        reconfigure_entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            price_area = str(user_input[CONF_PRICE_AREA]).upper()
            charge_owner = str(user_input[CONF_CHARGE_OWNER])
            new_title = (
                (user_input.get(CONF_NAME) or "").strip() or reconfigure_entry.title
            )

            client = EnergiDataServiceClient(async_get_clientsession(self.hass))
            if not await client.async_test_connection(price_area):
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    title=new_title,
                    data_updates={
                        CONF_PRICE_AREA: price_area,
                        CONF_CHARGE_OWNER: charge_owner,
                    },
                )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_NAME, default=reconfigure_entry.title
                ): TextSelector(TextSelectorConfig()),
                vol.Required(
                    CONF_PRICE_AREA,
                    default=str(
                        reconfigure_entry.data.get(
                            CONF_PRICE_AREA, DEFAULT_PRICE_AREA
                        )
                    ).lower(),
                ): PRICE_AREA_SELECTOR,
                vol.Required(
                    CONF_CHARGE_OWNER,
                    default=reconfigure_entry.data.get(
                        CONF_CHARGE_OWNER, DEFAULT_CHARGE_OWNER
                    ),
                ): CHARGE_OWNER_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return DanishEnergyPricesOptionsFlow()


class DanishEnergyPricesOptionsFlow(OptionsFlow):
    """Handle runtime options updates for Danish Energy Prices."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage tariff, resolution, ratio, and cheapest window options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            low_ratio = float(user_input[CONF_LOW_RATIO])
            high_ratio = float(user_input[CONF_HIGH_RATIO])
            if low_ratio >= high_ratio:
                errors["base"] = "invalid_ratios"
            else:
                preserved_options = dict(self.config_entry.options)
                preserved_options.update(
                    {
                        CONF_INCLUDE_TARIFFS: bool(user_input[CONF_INCLUDE_TARIFFS]),
                        CONF_INCLUDE_SYSTEM_TARIFFS: bool(
                            user_input[CONF_INCLUDE_SYSTEM_TARIFFS]
                        ),
                        CONF_INCLUDE_VAT: bool(user_input[CONF_INCLUDE_VAT]),
                        CONF_SUPPLIER_SURCHARGE: float(
                            user_input[CONF_SUPPLIER_SURCHARGE]
                        ),
                        CONF_RESOLUTION_MINUTES: str(
                            user_input[CONF_RESOLUTION_MINUTES]
                        ),
                        CONF_CHEAPEST_WINDOW_HOURS: float(
                            user_input[CONF_CHEAPEST_WINDOW_HOURS]
                        ),
                        CONF_DECIMALS: int(user_input[CONF_DECIMALS]),
                        CONF_LOW_RATIO: low_ratio,
                        CONF_HIGH_RATIO: high_ratio,
                    }
                )
                return self.async_create_entry(
                    title="",
                    data=preserved_options,
                )

        def _current(key: str, default: Any) -> Any:
            if key in self.config_entry.options:
                return self.config_entry.options[key]
            return self.config_entry.data.get(key, default)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INCLUDE_TARIFFS,
                    default=bool(_current(CONF_INCLUDE_TARIFFS, DEFAULT_INCLUDE_TARIFFS)),
                ): BooleanSelector(),
                vol.Required(
                    CONF_INCLUDE_SYSTEM_TARIFFS,
                    default=bool(
                        _current(
                            CONF_INCLUDE_SYSTEM_TARIFFS, DEFAULT_INCLUDE_SYSTEM_TARIFFS
                        )
                    ),
                ): BooleanSelector(),
                vol.Required(
                    CONF_INCLUDE_VAT,
                    default=bool(_current(CONF_INCLUDE_VAT, DEFAULT_INCLUDE_VAT)),
                ): BooleanSelector(),
                vol.Required(
                    CONF_SUPPLIER_SURCHARGE,
                    default=float(
                        _current(CONF_SUPPLIER_SURCHARGE, DEFAULT_SUPPLIER_SURCHARGE)
                    ),
                ): SURCHARGE_SELECTOR,
                vol.Required(
                    CONF_RESOLUTION_MINUTES,
                    default=str(
                        _current(CONF_RESOLUTION_MINUTES, DEFAULT_RESOLUTION_MINUTES)
                    ),
                ): RESOLUTION_SELECTOR,
                vol.Required(
                    CONF_CHEAPEST_WINDOW_HOURS,
                    default=float(
                        _current(
                            CONF_CHEAPEST_WINDOW_HOURS, DEFAULT_CHEAPEST_WINDOW_HOURS
                        )
                    ),
                ): WINDOW_HOURS_SELECTOR,
                vol.Required(
                    CONF_LOW_RATIO,
                    default=float(_current(CONF_LOW_RATIO, DEFAULT_LOW_RATIO)),
                ): RATIO_SELECTOR,
                vol.Required(
                    CONF_HIGH_RATIO,
                    default=float(_current(CONF_HIGH_RATIO, DEFAULT_HIGH_RATIO)),
                ): RATIO_SELECTOR,
                vol.Required(
                    CONF_DECIMALS,
                    default=int(_current(CONF_DECIMALS, DEFAULT_DECIMALS)),
                ): DECIMALS_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="init", data_schema=schema, errors=errors
        )
