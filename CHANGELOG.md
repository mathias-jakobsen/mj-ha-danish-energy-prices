# Changelog

All notable changes to Danish Energy Prices are documented in this file.

## [v1.3.0] - 2026-12-29

### Improved
- **Live threshold persistence:** Persisted low, medium, and high price thresholds directly in config entry options without reloading the integration, including automatic one-time migration from existing restored states and full preservation across Options Flow saves.
- **Home Assistant Platinum quality and validation:** Added offline unit test coverage across threshold persistence, legacy migration, price level classification, cheapest window lookup, and Options Flow validation, added official Home Assistant integration categories (`energy.energy_prices`), and standardized GitHub and action documentation.

### Fixed
- **Hassfest translation compliance:** Normalized price area selector translation keys (`dk1`/`dk2`) while keeping stored config entries (`DK1`/`DK2`), Energinet API requests, and entity attributes 100 % backwards-compatible.

## [v1.3.0-beta01] - 2026-12-29

### Improved
- **Live threshold persistence:** Persisted `low_threshold`, `medium_threshold`, and `high_threshold` directly in config entry options without reloading the integration (including automatic one-time migration from existing `RestoreNumber` states and full preservation across Options Flow saves).
- **Platinum unit test suite:** Added offline unit tests covering threshold persistence, legacy migration, price level classification, cheapest window lookup, and Options Flow validation, closing all remaining Platinum `quality_scale.yaml` rules.

## [v1.2.0] - 2026-12-20

### Added
- **HACS packaging:** Added `hacs.json`, GitHub Actions validation (`hassfest`, `hacs/action`, and asset/translation checks), and standalone repository documentation.
- **Platinum quality scale:** Complete UI config, reconfigure, and options flows, typed `ConfigEntry.runtime_data`, downloadable diagnostics, local brand icons (`256x256` and `512x512`), and full English and Danish translations.
- **Electricity pricing and windows:** Day-ahead spot prices (`DayAheadPrices`), DataHub grid tariffs (`DatahubPricelist`), Energinet system/transmission tariffs and electricity tax, persistent threshold controls, cheapest contiguous window sensors, and `danish_energy_prices.get_cheapest_window` action.
