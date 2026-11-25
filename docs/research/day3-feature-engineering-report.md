# ClimateGuard AI — Day 3 Feature Engineering & Historical Baseline Report

**Date**: 2026-11-25  
**Base Commit**: `17e73c4`  
**Status**: Complete (43/43 tests passing; awaiting approval for Day 4)  

---

## 1. What Was Implemented

1. **Feature Schema & Provenance Registry** ([backend/src/features/feature_schema.py](file:///d:/ClimateGuard%20AI/backend/src/features/feature_schema.py)):
   - Documented `FEATURE_SCHEMA_REGISTRY` with definition, unit, source, calculation method, missing-data handling, limitations, and MVP availability for all rainfall (`rain_1h_mm`, `rain_3h_mm`, `rain_6h_mm`, `rain_24h_mm`, `rain_72h_mm`, `api_7d_mm`) and terrain (`elevation_m`, `slope_degrees`, `aspect_degrees`, `distance_to_river_km`, `flow_accumulation_cells`, `twi`) features.
   - Enforced the 5 provenance labels: `observed`, `satellite_estimated`, `model_estimated`, `historical_event_record`, `synthetic_test_data`.
   - Structurally separated `FeatureVector` (model inputs) from `HistoricalEventRecord` (event labels) via `FORBIDDEN_LEAKAGE_FIELDS`.
2. **Data Quality & Anti-Leakage Validator** ([backend/src/features/data_quality.py](file:///d:/ClimateGuard%20AI/backend/src/features/data_quality.py)):
   - Validates and normalizes ISO-8601 timestamps to `Asia/Colombo (+05:30)`.
   - Converts rainfall units (`mm`, `cm`, `m`, `inch`) to `mm`, rejecting negative or physically unrealistic values (`>400 mm/h` or `>1500 mm/day`) and inconsistent temporal resolutions.
   - Reuses `elevation_service.validate_coordinates` for WGS84 coordinate checks.
   - Detects and handles duplicate `(station_id, timestamp)` records and missing (`None`/`NaN`) values.
   - Enforces `assert_no_feature_leakage` so no forbidden label fields or future observations (`observation_time > event_date`) can enter `FeatureVector`.
3. **Causal Feature Engineer** ([backend/src/features/feature_engineer.py](file:///d:/ClimateGuard%20AI/backend/src/features/feature_engineer.py)):
   - Computes strictly backward-looking causal rolling rainfall sums (`1h`, `3h`, `6h`, `24h`, `72h`) and 7-day Antecedent Precipitation Index (`api_7d_mm`, $k=0.85$), returning `None` when missingness exceeds 25%.
   - Gates `twi` to `None` unless both valid `slope_degrees` and positive `flow_accumulation_cells` are provided.
4. **Historical Baseline Preparation Pipeline** ([backend/src/data/historical_baseline.py](file:///d:/ClimateGuard%20AI/backend/src/data/historical_baseline.py)):
   - Scans `data/historical/` without inventing records (`BaselineManifest`).
   - Validates official historical disaster event records (`HistoricalEventRecord`) and pairs only causal feature vectors (`observation_time <= event_date`).

---

## 2. Sources Investigated & Availability

| Source | Type | Resolution / Coverage | Registration | Real Data Obtained? |
|---|---|---|---|---|
| **CHIRPS (UCSB CHC)** | `satellite_estimated` | ~5 km ($0.05^\circ$), Daily, 1981–present | None (direct/S3) | No (not yet downloaded) |
| **NASA GPM IMERG V07** | `satellite_estimated` | ~10 km ($0.1^\circ$), 30-min/Daily, 1998/2000–present | Free Earthdata Login | No (not yet downloaded) |
| **Open-Meteo Archive (ERA5)** | `model_estimated` | ~9–25 km, Hourly, 1940–present | None (non-commercial) | No (not yet downloaded) |
| **DMC DesInventar / NBRO / Irrigation Dept** | `historical_event_record` | District/DSD/Gauge, 1974–present | Public web portals | No (no local files in `data/historical/`) |

---

## 3. Automated Test Results

Added 11 Day 3 tests in [test_feature_engineering.py](file:///d:/ClimateGuard%20AI/backend/tests/test_feature_engineering.py) using explicitly labelled `SYNTHETIC_TEST_DATA`.

- `python -m pytest backend/tests`: **43 passed in 0.31s**
- `python -m unittest discover -s backend/tests -v`: **Ran 43 tests in 0.090s — OK**

---

## 4. Known Limitations
1. No real historical rainfall files (CHIRPS, GPM IMERG, ERA5) or official disaster archives (DMC DesInventar, NBRO, Irrigation Dept) are currently downloaded into `data/historical/`.
2. Real Copernicus DEM rasters and HydroSHEDS flow-accumulation grids are not yet ingested, so `elevation_m`, `slope_degrees`, `aspect_degrees`, `flow_accumulation_cells`, and `twi` remain `None` in MVP feature vectors unless explicitly supplied.
3. Missing historical disaster records represent `UNKNOWN` status and must never be converted into negative labels.
