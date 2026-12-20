# Changelog

All notable changes to Danish Energy Prices are documented in this file.

## [v1.2.0] - 2026-12-20

### Added
- **HACS packaging:** Added `hacs.json`, GitHub Actions validation (`hassfest`, `hacs/action`, and asset/translation checks), and standalone repository documentation.
- **Platinum quality scale:** Complete UI config, reconfigure, and options flows, typed `ConfigEntry.runtime_data`, downloadable diagnostics, local brand icons (`256x256` and `512x512`), and full English and Danish translations.
- **Electricity pricing and windows:** Day-ahead spot prices (`DayAheadPrices`), DataHub grid tariffs (`DatahubPricelist`), Energinet system/transmission tariffs and electricity tax, persistent threshold controls, cheapest contiguous window sensors, and `danish_energy_prices.get_cheapest_window` action.
