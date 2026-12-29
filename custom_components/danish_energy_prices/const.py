"""Constants for the Danish Energy Prices integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "danish_energy_prices"
PLATFORMS: list[Platform] = [
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

# Service actions
SERVICE_GET_CHEAPEST_WINDOW = "get_cheapest_window"

# Config and option keys
CONF_PRICE_AREA = "price_area"
CONF_CHARGE_OWNER = "charge_owner"
CONF_INCLUDE_TARIFFS = "include_tariffs"
CONF_INCLUDE_SYSTEM_TARIFFS = "include_system_tariffs"
CONF_INCLUDE_VAT = "include_vat"
CONF_SUPPLIER_SURCHARGE = "supplier_surcharge"
CONF_RESOLUTION_MINUTES = "resolution_minutes"
CONF_DECIMALS = "decimals"
CONF_LOW_RATIO = "low_ratio"
CONF_HIGH_RATIO = "high_ratio"
CONF_CHEAPEST_WINDOW_HOURS = "cheapest_window_hours"
CONF_THRESHOLD_LOW = "low_threshold"
CONF_THRESHOLD_MEDIUM = "medium_threshold"
CONF_THRESHOLD_HIGH = "high_threshold"

# Price area options
PRICE_AREA_DK1 = "DK1"
PRICE_AREA_DK2 = "DK2"
PRICE_AREAS: list[str] = [PRICE_AREA_DK1, PRICE_AREA_DK2]

# Resolution options (string keys for HA SelectSelector)
RESOLUTION_15_MIN = "15"
RESOLUTION_60_MIN = "60"
RESOLUTION_OPTIONS: list[str] = [RESOLUTION_15_MIN, RESOLUTION_60_MIN]

# Charge owner sentinel for no grid tariff
CHARGE_OWNER_NONE = "none"

# Defaults
DEFAULT_NAME = "Danish energy prices"
DEFAULT_PRICE_AREA = PRICE_AREA_DK1
DEFAULT_CHARGE_OWNER = "Konstant"
DEFAULT_INCLUDE_TARIFFS = True
DEFAULT_INCLUDE_SYSTEM_TARIFFS = True
DEFAULT_INCLUDE_VAT = True
DEFAULT_SUPPLIER_SURCHARGE = 0.0
DEFAULT_RESOLUTION_MINUTES = RESOLUTION_60_MIN
DEFAULT_DECIMALS = 3
DEFAULT_LOW_RATIO = 0.25
DEFAULT_HIGH_RATIO = 0.66
DEFAULT_CHEAPEST_WINDOW_HOURS = 2.0
DEFAULT_THRESHOLD_LOW = 1.50
DEFAULT_THRESHOLD_MEDIUM = 2.50
DEFAULT_THRESHOLD_HIGH = 3.50

VAT_MULTIPLIER = 1.25

# Polling and resilience parameters
DEFAULT_COORDINATOR_CHECK_MINUTES = 15
TARIFF_REFRESH_HOURS = 24
TARIFF_RETRY_BACKOFF_SECONDS: tuple[int, ...] = (60, 180, 600, 1800)
MAX_STALE_HOURS = 12
STORAGE_VERSION = 1
HTTP_TIMEOUT_SECONDS = 20
HTTP_USER_AGENT = "HomeAssistant-DanishEnergyPrices/1.0"
DANISH_TIMEZONE_NAME = "Europe/Copenhagen"

# Energi Data Service official free API endpoints
EDS_DAY_AHEAD_URL = "https://api.energidataservice.dk/dataset/DayAheadPrices"
EDS_DATAHUB_PRICELIST_URL = (
    "https://api.energidataservice.dk/dataset/DatahubPricelist"
)

# Price level enum options
PRICE_LEVEL_LOW = "low"
PRICE_LEVEL_MEDIUM = "medium"
PRICE_LEVEL_HIGH = "high"
PRICE_LEVEL_EXTREME = "extreme"
PRICE_LEVEL_OPTIONS: list[str] = [
    PRICE_LEVEL_LOW,
    PRICE_LEVEL_MEDIUM,
    PRICE_LEVEL_HIGH,
    PRICE_LEVEL_EXTREME,
]

# Units
UNIT_DKK_PER_KWH = "DKK/kWh"
