# Danish Energy Prices

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mathias-jakobsen&repository=mj-ha-danish-energy-prices&category=integration)

All-in-one custom Home Assistant integration for Danish electricity spot prices (`DayAheadPrices`), DataHub grid operator tariffs (`DatahubPricelist`), Energinet system/transmission tariffs and electricity tax, built-in persistent price thresholds, hybrid price-level classification, daily min/max summaries, and cheapest contiguous window calculations — 100 % free without API keys or external dependencies.

## Entities created per entry

- `sensor.<name>_current_price`: Active total electricity price in `DKK/kWh`, with full breakdown attributes (`spot_price`, `grid_tariff`, `system_tariff`, `transmission_tariff`, `electricity_tax`, `supplier_surcharge`, `vat_included`) and `raw_today`/`raw_tomorrow` arrays compatible with custom energy charts and overlays.
- `sensor.<name>_price_level`: Enum sensor (`low`, `medium`, `high`, `extreme`) using hybrid absolute thresholds + daily relative span classification, with `is_extreme_day` attribute.
- `sensor.<name>_today_lowest`, `today_highest`, `remaining_today_lowest`, `tomorrow_lowest`, `tomorrow_highest`: Daily summary sensors with `hour` and `time_window` attributes.
- `sensor.<name>_cheapest_window`: Average price of the cheapest contiguous upcoming block of configured duration, with `start`, `end`, `time_window`, `min_price`, `max_price`, and `is_active_now`.
- `binary_sensor.<name>_in_cheapest_window`: `on` while current time falls inside the cheapest upcoming window.
- `number.<name>_low_threshold`, `medium_threshold`, `high_threshold`: Persistent (`RestoreNumber`) threshold controls in `DKK/kWh` that survive restarts and immediately recompute `price_level`.

## Action: `danish_energy_prices.get_cheapest_window`

Query the cheapest contiguous upcoming window for any duration and optional deadline:

```yaml
action: danish_energy_prices.get_cheapest_window
data:
  duration_hours: 3.0
  not_after: "2026-12-14T07:00:00+01:00"
response_variable: cheapest_ev_window
```

## Installation

### HACS (recommended)

1. Click the **Open in HACS** badge above, or open **HACS -> Custom repositories** in Home Assistant.
2. Add `https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices` with category **Integration**.
3. Search for **Danish Energy Prices** in HACS and click **Download**.
4. Restart Home Assistant.
5. Go to **Settings -> Devices & services -> Add integration -> Danish Energy Prices**.

### Manual installation

1. Copy `custom_components/danish_energy_prices/` into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration -> Danish Energy Prices**.

## Configuration parameters

- **Price area**: `DK1` (West of the Great Belt) or `DK2` (East of the Great Belt).
- **Grid operator**: Select any Danish netselskab (e.g. `Konstant`, `Radius`, `N1`, `Cerius`, `Dinel`, `TREFOR El-net`) or `None`.
- **Tariffs & VAT**: Toggle grid operator hourly tariffs, Energinet system/transmission tariffs + electricity tax, 25 % Danish VAT, and optional supplier surcharge (DKK/kWh ex VAT).
- **Price resolution**: `15 minutes` (native day-ahead) or `60 minutes` (hourly average).
- **Cheapest window duration**: Default duration in hours for the cheapest window sensor and binary sensor.

## Data updates and rate-limit handling

- Fetches `DayAheadPrices` on startup, at midnight rollover, and after 13:00 CET until tomorrow's prices are published — zero API calls once tomorrow's prices are cached.
- Fetches DataHub tariffs once every 24 hours with polite request spacing and automatic HTTP 429 exponential backoff.
- Updates current slot, price level, remaining lowest, and cheapest window locally at exact 15-minute or 60-minute boundaries without network calls.
- Outages are logged once until recovery; cached prices are retained up to 12 hours before marking entities unavailable.

## Known limitations

- Tomorrow's day-ahead prices are published by Nord Pool / Energinet around 13:00 CET; `tomorrow_lowest` and `tomorrow_highest` remain unavailable until published.

## Troubleshooting

- Download diagnostics from **Settings -> Devices & services -> Danish Energy Prices** to inspect the full current price breakdown, active thresholds, slot counts, and fetch timestamps.

## Removal

1. Delete the entry under **Settings -> Devices & services -> Danish Energy Prices**.
2. Uninstall the integration in HACS (or remove `/config/custom_components/danish_energy_prices/`) and restart Home Assistant.
