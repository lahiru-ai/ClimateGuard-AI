# ClimateGuard AI — Day 1 Technical & Scientific Verification Report

**Audit Date**: 2026-11-25  
**Scope**: Complete Day 1 codebase, configuration, datasets, GeoJSON, tests, and environment  
**Repository Commit Reviewed**: `fa35cfa` (followed by remediation changes)  

---

## Executive Summary

An independent technical, GIS, and disaster-risk scientific audit of the Day 1 deliverables uncovered **8 critical/high-severity scientific and engineering issues**, including unsubstantiated "historical calibration" claims on synthetic test values, an unverified 72-hour/200 mm NBRO threshold, an off-by-one/midnight index bug in Open-Meteo hourly parsing, a schematic polygon misattributed as a HydroSHEDS watershed, vertex-only river distance calculation, and a `.gitignore` path mismatch.

All identified code, threshold, metadata, and test gaps have been corrected and verified with **21/21 automated tests passing** (`unittest` and `pytest`). Remaining hardware/environment and external data-ingestion limitations are explicitly documented below.

---

## 1. Historical Data Verification

### Finding 1.1: Unsubstantiated "Historical Calibration" Claims on Synthetic Values
- **Severity**: **CRITICAL**
- **Evidence**:
  - `backend/src/data/open_meteo_collector.py` (original lines 90, 224–226, 247, 286) claimed fallback snapshots were *"calibrated benchmark records based on historical Kalu Ganga event baselines"* and *"Calibrated to May 2017 Kalu Ganga peak storm record"* (`precip_1h = 14.5, precip_24h = 118.0, precip_72h = 215.0`, `186.0`, `340.0`).
  - Inspection of `backend/src/data/raw/` and `data/` confirmed **zero historical observation datasets exist** in the repository.
- **Correction Made**:
  - Removed all claims of historical calibration and May 2017 storm records from `open_meteo_collector.py`.
  - Replaced `_generate_benchmark_snapshot` with `generate_synthetic_test_snapshot`, explicitly setting `is_synthetic: bool = True` and `data_source = "SYNTHETIC TEST DATA (Scenario: ...; NOT historical observations)"`.
  - Changed `fetch_station_weather` to raise `DataFetchError` on network/API failure by default instead of silently returning synthetic values (`allow_synthetic_fallback: bool = False`).
- **Remaining Limitation**: No actual historical meteorological or river-gauge archive is currently stored in the repo; historical Open-Meteo archive ingestion or Department of Meteorology / Irrigation Dept records remain to be ingested in Day 3.

---

## 2. NBRO Threshold Verification

### Finding 2.1: Unverified 72-Hour / 200 mm Threshold & Independent Evacuation Wording
- **Severity**: **CRITICAL**
- **Evidence**:
  - Original `backend/config.py` (line 218), `data/reference/official_thresholds.json` (line 33), `open_meteo_collector.py` (line 209), `data_catalog.py` (line 108), and `docs/DATASETS.md` (line 38) included a `rainfall_72h_mm >= 200.0` trigger for `LEVEL_3_RED`, and lacked the `>= 75 mm / 1 hour` intensity criterion.
  - Authoritative NBRO Sri Lanka Landslide Early Warning System documentation (NBRO / Disaster Management Centre / Asian Disaster Reduction Center summaries) specifies:
    - **Level 1 (Watch / Yellow)**: `>= 75 mm / 24 hours`
    - **Level 2 (Warning / Amber)**: `>= 100 mm / 24 hours`
    - **Level 3 (Evacuation / Red)**: `>= 150 mm / 24 hours` **OR** `>= 75 mm / 1 hour`
    - No authoritative NBRO 72-hour / 200 mm threshold could be verified.
  - Furthermore, `config.py` and `official_thresholds.json` contained directive wording (`"Alert Level 3 (Evacuate)"`, `"Immediate evacuation to designated safe centers"`), which violates the rule that the platform must never issue independent evacuation instructions.
- **Correction Made**:
  - Removed `rainfall_72h_mm: 200.0` from `backend/config.py`, `data/reference/official_thresholds.json`, `open_meteo_collector.py`, `data_catalog.py`, and `docs/DATASETS.md`.
  - Added `rainfall_1h_mm: 75.0` to `LEVEL_3_RED` in `config.py`, `official_thresholds.json`, and `evaluate_nbro_alert(rain_1h, rain_24h)`.
  - Reworded all level designations and descriptions to **informational reference criterion indicators** that direct users to official NBRO and DMC bulletins rather than issuing evacuation orders.
- **Remaining Limitation**: Official NBRO warnings are issued at the Divisional Secretariat Division (DSD) level incorporating real-time automated rain-gauge readings, soil moisture, and field geologist inspections, whereas ClimateGuard AI currently compares NWP grid estimates against the rainfall reference criteria.

---

## 3. Open-Meteo Verification

### Finding 3.1: Incorrect Current-Hour Index Selection (`now_idx = min(len(times)-1, 72)`) & Timezone Inconsistency
- **Severity**: **HIGH**
- **Evidence**:
  - In `open_meteo_collector.py` (original line 153), `now_idx` was hardcoded to `min(len(times) - 1, 72)`. Because Open-Meteo returns `past_days=3` starting at `00:00` local time 3 days prior, index `72` is always `00:00` of the current day—NOT the current hour (e.g., `17:00+05:30`).
  - Furthermore, Open-Meteo `hourly.time` returns naive local ISO strings (`"2026-11-25T17:00"`), whereas fallback snapshots used UTC (`+00:00`).
  - Requested URL did not explicitly specify `precipitation_unit=mm` or `temperature_unit=celsius`, and `rain` was requested without unit validation.
- **Correction Made**:
  - Implemented `_resolve_current_hour_index(times, reference_time)` using `COLOMBO_TZ = timezone(timedelta(hours=5, minutes=30))` to match the exact current `Asia/Colombo` hour and normalize all output timestamps to `+05:30`.
  - Added explicit `precipitation_unit="mm"` and `temperature_unit="celsius"` to `_build_url`, and enforced `hourly_units.precipitation == "mm"` validation in `parse_api_response`.
  - Added `missing_hours_24h` tracking, negative/NaN precipitation rejection, and explicit `attribution="Weather data by Open-Meteo.com (CC-BY 4.0)"` + `"NWP Forecast/Analysis (Remote Estimate, NOT physical gauge)"` labelling.
- **Remaining Limitation**: Live Open-Meteo network calls could not be executed inside the offline sandbox (`NameResolutionError`); parsing and accumulation were verified using structured mock payloads matching Open-Meteo's JSON schema.

---

## 4. GIS Verification

### Finding 4.1: Schematic Polygon Misattributed as HydroSHEDS Watershed Boundary
- **Severity**: **CRITICAL**
- **Evidence**:
  - `data/geo/kalu_ganga_basin.geojson` (original line 17) attributed a 16-vertex hand-drawn polygon to `"Irrigation Department Sri Lanka / HydroSHEDS Baseline"` with `"area_km2": 2719`.
  - `backend/config.py` presented `KALU_GANGA_BBOX` as `"Kalu Ganga Basin Extent"` and `elevation_service.py` named the containment flag `within_basin_boundary`.
- **Correction Made**:
  - Updated `kalu_ganga_basin.geojson` to `feature_type: "approximate_aoi_polygon"`, `is_verified_watershed: false`, and `source: "APPROXIMATE_SCHEMATIC_AOI_PLACEHOLDER (Not an official HydroSHEDS or Irrigation Dept watershed boundary)"`.
  - Renamed `within_basin_boundary` to `within_aoi_bbox` in `TopographicProfile` and documented `KALU_GANGA_BBOX` as an approximate rectangular AOI.

### Finding 4.2: False Copernicus DEM Calibration Claim & Vertex-Only River Distance
- **Severity**: **HIGH**
- **Evidence**:
  - `backend/src/data/elevation_service.py` (original line 79) claimed `estimate_elevation_and_slope` *"Uses verified benchmark topographic model calibrated to Copernicus GLO-30 DEM"*, when it was actually an analytical polynomial formula (`4.0 + (norm_east ** 2.2) * 550.0 + (norm_north * 40.0)`).
  - `get_distance_to_river_km` (original lines 67–74) only measured Haversine distance to the 8 discrete vertices of `KALU_GANGA_MAIN_STEM`, ignoring the line segments between them.
  - No coordinate range or NaN/Inf validation existed.
- **Correction Made**:
  - Explicitly labelled `TopographicProfile` with `is_synthetic_proxy: bool = True`, `crs: str = "EPSG:4326"`, and `data_source: "ANALYTICAL_TERRAIN_PROXY (Placeholder pending Day 2 Copernicus DEM ingestion)"`.
  - Replaced vertex-only distance with `_point_to_segment_distance_km` using local equirectangular tangent-plane projection across all polyline segments.
  - Added `validate_coordinates(lat, lon)` rejecting non-numeric, NaN, Inf, and out-of-range WGS84 values.
- **Remaining Limitation**: True Copernicus DEM GLO-30 rasters, HydroSHEDS watersheds, and surveyed Irrigation Department gauge GPS coordinates are not yet ingested (scheduled for Day 2).

---

## 5. Automated Test Verification

### Audit of Original 13 Tests vs. Expanded 21 Tests
The original 13 tests verified basic catalog registration, scalar `evaluate_nbro_alert` calls, and basic bounding box/Haversine checks, but **failed to test**:
- `parse_api_response` accumulation math (1h, 24h, 72h) and missing `None` hours
- `Asia/Colombo` (`+05:30`) timestamp alignment
- Rainfall unit validation (`mm` vs non-`mm`) and negative/NaN rejection
- `timeout_seconds <= 0` validation
- WGS84 coordinate bounds and NaN/Inf rejection
- Point-to-segment river distance (midpoint between vertices)
- GeoJSON ring closure, coordinate order, and `is_verified_watershed == False`

All 8 missing test categories were added, bringing the suite to **21 tests**.

### Actual Terminal Test Output
```text
============================= test session starts =============================
platform win32 -- Python 3.14.7, pytest-9.2.0, pluggy-1.7.0 -- C:\Python314\python.exe
cachedir: .pytest_cache
rootdir: D:\ClimateGuard AI\backend
configfile: pytest.ini
plugins: anyio-4.16.0
collecting ... collected 21 items

backend\tests\test_data_catalog.py::TestDataCatalog::test_compute_payload_hash_consistency PASSED [  4%]
backend\tests\test_data_catalog.py::TestDataCatalog::test_default_registered_datasets PASSED [  9%]
backend\tests\test_data_catalog.py::TestDataCatalog::test_fetch_audit_hash PASSED [ 14%]
backend\tests\test_data_catalog.py::TestDataCatalog::test_filter_by_tier PASSED [ 19%]
backend\tests\test_data_catalog.py::TestDataCatalog::test_metadata_validation PASSED [ 23%]
backend\tests\test_elevation_service.py::TestElevationService::test_bounding_box_containment PASSED [ 28%]
backend\tests\test_elevation_service.py::TestElevationService::test_coordinate_validation_rejects_invalid PASSED [ 33%]
backend\tests\test_elevation_service.py::TestElevationService::test_geojson_integrity_and_provenance PASSED [ 38%]
backend\tests\test_elevation_service.py::TestElevationService::test_haversine_distance_accuracy PASSED [ 42%]
backend\tests\test_elevation_service.py::TestElevationService::test_point_to_segment_river_distance PASSED [ 47%]
backend\tests\test_elevation_service.py::TestElevationService::test_topographic_profile_kalutara_coast PASSED [ 52%]
backend\tests\test_elevation_service.py::TestElevationService::test_topographic_profile_ratnapura PASSED [ 57%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_basin_summary_aggregation_synthetic_fallback PASSED [ 61%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_build_url_explicit_units_and_timezone PASSED [ 66%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_invalid_station_id_raises_error PASSED [ 71%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_invalid_timeout_rejected PASSED [ 76%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_nbro_alert_rejects_negative_or_nan PASSED [ 80%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_nbro_alert_thresholds_verified_criteria PASSED [ 85%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_parse_api_response_accumulation_and_timestamps PASSED [ 90%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_parse_api_response_rejects_invalid_units_and_negative_values PASSED [ 95%]
backend\tests\test_open_meteo_collector.py::TestOpenMeteoCollector::test_synthetic_snapshot_explicitly_labelled PASSED [100%]

============================= 21 passed in 0.14s ==============================
```

---

## 6. Security & Software Quality Audit

| Check | Status | Details & Remediation |
|---|---|---|
| **Git Repository** | PASS | Initialized on `master` (`fa35cfa`); audit fixes ready to commit. |
| **`.gitignore`** | FIXED | Corrected `backend/data/raw/*.json` -> `backend/src/data/raw/*.json` to match `RAW_DATA_DIR` in `backend/config.py`. |
| **Secrets / Env Vars** | PASS | Zero hardcoded API keys or credentials; Open-Meteo is keyless. |
| **Python Compatibility** | WARNING | Host has **Python 3.14.7**. `pydantic-core` C-extension DLL loading was blocked by Windows Application Control in `AppData\Roaming\Python\Python314\site-packages`. **Recommendation: Use Python 3.11 or 3.12** for Day 2+ (`geopandas`, `rasterio`, `fastapi`, `pydantic`). |
| **Error Handling & Timeouts** | FIXED | `timeout_seconds <= 0` validated; network failures now raise `DataFetchError` unless `allow_synthetic_fallback=True` is explicitly passed. |
