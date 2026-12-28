<img src="custom_components/danish_energy_prices/brand/icon.png" alt="Danish Energy Prices icon" width="64" height="64">

# Danish Energy Prices

[![Latest release](https://img.shields.io/github/v/release/mathias-jakobsen/mj-ha-danish-energy-prices)](https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices/releases)
[![Validate](https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices/actions/workflows/validate.yaml/badge.svg)](https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices/actions/workflows/validate.yaml)
[![License](https://img.shields.io/github/license/mathias-jakobsen/mj-ha-danish-energy-prices)](LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mathias-jakobsen&repository=mj-ha-danish-energy-prices&category=integration)

Track your complete Danish electricity price directly in Home Assistant — including spot prices, grid operator tariffs, Energinet fees, electricity tax, and 25 % VAT. Automatically find the cheapest hours to charge your EV or run appliances, 100 % free without API keys or accounts.

## Features

- **All-in-one total price**: Combines Nord Pool / Energinet spot prices (`DayAheadPrices`) with DataHub grid operator tariffs (`DatahubPricelist`), system and transmission fees, electricity tax, optional supplier surcharge, and VAT.
- **Smart price levels**: Classifies the current price as `low`, `medium`, `high`, or `extreme` using persistent thresholds you can adjust right from your dashboard.
- **Cheapest window planner**: Automatically tracks the cheapest continuous time block for your EV charger, dishwasher, or laundry — plus an action to calculate custom windows on demand.
- **Daily price summaries**: Exposes today's lowest, highest, and remaining lowest price as well as tomorrow's lowest and highest once published.
- **Chart-ready data**: Provides `raw_today` and `raw_tomorrow` arrays compatible with energy price charts and dashboard cards.
- **Full English and Danish UI**: Supports both English and Danish translations out of the box.

## Installation

### Install with HACS (recommended)

1. Click the **Open in HACS** button above (or open **HACS -> Custom repositories** and add `https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices` with category **Integration**).
2. Search for **Danish Energy Prices** in HACS and click **Download**.
3. Restart Home Assistant.
4. Go to **Settings -> Devices & services -> Add integration** and search for **Danish Energy Prices**.

<details>
<summary>Manual installation</summary>

1. Copy `custom_components/danish_energy_prices/` into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration** and search for **Danish Energy Prices**.

</details>

## Configuration

When you add the integration in Home Assistant, the setup wizard guides you through:

- **Price area**: Choose `DK1` (West of the Great Belt) or `DK2` (East of the Great Belt).
- **Grid operator**: Select your Danish grid operator (for example `Konstant`, `Radius`, `N1`, `Cerius`, `Dinel`, `TREFOR El-net`) or `None`.
- **Tariffs and VAT**: Toggle hourly grid operator tariffs, Energinet system/transmission tariffs + electricity tax, 25 % Danish VAT, and an optional supplier surcharge (`DKK/kWh` ex VAT).
- **Price resolution**: Choose `15 minutes` (native day-ahead slots) or `60 minutes` (hourly average).
- **Cheapest window duration**: Default length in hours for the cheapest window sensors.

You can adjust all settings later under **Settings -> Devices & services -> Danish Energy Prices -> Configure** or **Reconfigure** without losing your entities.

## Entities

Each entry creates the following entities grouped under one service device:

| Platform | Entity | Purpose |
| :--- | :--- | :--- |
| `sensor` | `current_price` | Active total electricity price in `DKK/kWh`, with full breakdown attributes (`spot_price`, `grid_tariff`, `system_tariff`, `transmission_tariff`, `electricity_tax`, `supplier_surcharge`, `vat_included`) plus `raw_today` and `raw_tomorrow`. |
| `sensor` | `price_level` | Price level (`low`, `medium`, `high`, `extreme`) using hybrid absolute thresholds and daily relative span, with `is_extreme_day`. |
| `sensor` | `today_lowest`, `today_highest`, `remaining_today_lowest`, `tomorrow_lowest`, `tomorrow_highest` | Daily price summaries with `hour` and `time_window` attributes. |
| `sensor` | `cheapest_window` | Average price of the cheapest continuous upcoming block, with `start`, `end`, `time_window`, `min_price`, `max_price`, and `is_active_now`. |
| `binary_sensor` | `in_cheapest_window` | `on` while the current time falls inside the cheapest upcoming window. |
| `number` | `low_threshold`, `medium_threshold`, `high_threshold` | Persistent (`DKK/kWh`) threshold controls that survive restarts and update `price_level` immediately. |

## Actions and examples

### `danish_energy_prices.get_cheapest_window`

Calculate the cheapest continuous upcoming electricity price window for any duration and optional deadline (for example, charging an EV before 07:00). Requires `response_variable`.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `duration_hours` | Yes | `2.0` | Required continuous duration in hours (`0.25`–`24.0`, step `0.25`). |
| `not_after` | No | — | Optional ISO datetime deadline by which the window must finish (for example `"2026-12-14T07:00:00+01:00"`). |
| `config_entry_id` | No | First entry | Optional integration entry ID when multiple Danish Energy Prices entries are configured. |

**Response data**: Returns `found`, `start`, `end`, `time_window`, `average_price`, `min_price`, `max_price`, `duration_hours`, `slot_count`, and `is_active_now`.

```yaml
action: danish_energy_prices.get_cheapest_window
data:
  duration_hours: 3.0
  not_after: "2026-12-14T07:00:00+01:00"
response_variable: cheapest_ev_window
```

## Data updates

- Fetches spot prices (`DayAheadPrices`) on startup, at midnight, and after 13:00 CET until tomorrow's prices are published — making zero API calls once tomorrow's prices are cached.
- Fetches DataHub grid tariffs once every 24 hours with polite request spacing and automatic HTTP 429 exponential backoff.
- Updates current price, price level, remaining lowest, and cheapest window locally at exact 15-minute or 60-minute boundaries without network calls.
- Outages are logged once until recovery, and cached prices remain available for up to 12 hours before entities become unavailable.

## Known limitations

- Tomorrow's day-ahead prices are published by Nord Pool / Energinet around 13:00 CET; `tomorrow_lowest` and `tomorrow_highest` remain unavailable until published.

## Troubleshooting

- **Missing tomorrow prices before 13:00 CET**: Normal behavior — prices appear automatically shortly after Nord Pool / Energinet publishes them.
- **Inspecting tariffs or fetch status**: Download diagnostics from **Settings -> Devices & services -> Danish Energy Prices** (three-dot menu -> **Download diagnostics**) to inspect the full current price breakdown, active thresholds, slot counts, and fetch timestamps.

## Removal

1. Go to **Settings -> Devices & services -> Danish Energy Prices** and delete the entry.
2. Uninstall the integration in HACS (or delete `/config/custom_components/danish_energy_prices/`) and restart Home Assistant.

## License

Licensed under the [MIT License](LICENSE).
