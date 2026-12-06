# ClimateGuard AI: Dynamic Risk Map Investigation and Implementation Report

**Date:** 2026-12-05  
**Scope:** `D:\ClimateGuard AI` (Frontend Risk Map, FastAPI v1 API, AssessmentService, GIS Terrain/River Services, Weather Integration, and Verification)

---

## 1. Executive Summary

An end-to-end audit of the ClimateGuard AI Risk Map revealed that the page was previously a static, synthetic-input point tester: clicking the map did not retrieve weather data, did not query the locally available Copernicus DEM GLO-30 (~30.8 m) terrain raster, and hardcoded `"synthetic_test_data"` with a button labelled `"Assess Selected Point (Synthetic Test Input)"`. In addition, the Map Layers panel falsely marked HydroSHEDS candidate rivers and Copernicus DEM elevation/slope as `"Unavailable"`, and the interface provided no temporal comparison, no forecast separation, and no unchanged-input detection.

This enhancement transforms the Risk Map into a **time-aware, weather-integrated, scientifically defensible point assessment interface** backed by a new endpoint (`POST /api/v1/assessments/risk-map/point`), coordinate-level Open-Meteo NWP past/current and forecast windows, fast windowed Copernicus DEM point extraction, HydroRIVERS proximity, and deterministic input-change tracking—while preserving all provisional model weights, excluding unvalidated hydrological indicators, and never fabricating area-wide risk polygons.

---

## 2. Root Causes Identified During Audit

1. **Synthetic-Only Frontend Payload (`frontend/src/app/risk-map/page.tsx`)**:
   - The previous `runPointAssessment()` always submitted `station_id: "MAP-POINT"`, `provenance_label: "synthetic_test_data"`, `observation_time: new Date().toISOString()`, and only an optional manual `rain_24h` input (leaving `rain_1h`, `rain_3h`, `rain_72h`, `api_7d`, `elevation_m`, `slope_degrees`, and `soil_moisture_pct` as `null`).
   - Clicking the map only updated local `selectedCoords` state without fetching weather or terrain.
2. **Stale Station Archive & Disconnected Coordinate Weather**:
   - `data/weather.db` contained 95 hours of Open-Meteo NWP data for the 9 `KEY_MONITORING_STATIONS`, last collected on `2026-11-26T22:36:16+05:30` (211.26 hours old -> `stale`), with `CG_WEATHER_AUTO_COLLECT_ENABLED=false` by default.
   - `OpenMeteoExplorerClient` already supported coordinate-based forecasts for Weather Explorer, but only queried future `forecast_hours` without `past_days`, and was not wired into the Risk Map.
3. **Underutilized Local GIS Assets**:
   - `TerrainService` (`backend/src/gis/terrain_service.py`) had a verified local Copernicus DEM GLO-30 mosaic (`data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif`, ~30.8 m, `SOURCE_VERIFIED`), but only exposed station-level lookups (`get_station_terrain(station_id)`), not arbitrary-coordinate point lookups.
   - `RiverWatershedService` (`backend/src/gis/river_watershed_service.py`) already served HydroSHEDS HydroRIVERS v1.0 (`kalu_ganga_hydrorivers_candidate.geojson`, `candidate_river_available=True`) and HydroBASINS Level 08 (`kalu_ganga_hydrobasins_l08_candidate.geojson`, `candidate_watershed_available=True`), yet the Risk Map sidebar hardcoded them as `"Unavailable"`.
4. **No Temporal Comparison or Unchanged-Input Detection**:
   - Re-running an assessment sent a fresh `new Date().toISOString()` timestamp with no `input_signature` comparison and no session history log, making it impossible to see whether risk changed because inputs changed or remained identical.

---

## 3. Data Availability & Provenance Audit

| Dataset / Source | Local Status | Provenance / Tier | How Used in Risk Map |
|---|---|---|---|
| **Open-Meteo NWP Forecast/Analysis API** | Live via HTTP (`BoundedTTLCache`) | `model_estimated` (`remote_estimate`, NOT physical gauge) | Past 72h (`<= reference_hour`) drives Current Assessment; Next 24h (`> reference_hour`) drives separate Forecast Projection. |
| **SQLite Weather Archive (`data/weather.db`)** | Present (95h/station, last run `2026-11-26T22:36:16+05:30`, stale) | `model_estimated` | Shown as `nearest_station_reference` with distance (km), staleness, and `api_7d` context; never mixed into coordinate NWP series. |
| **Copernicus DEM GLO-30 Clipped (`kalu_ganga_copernicus_glo30_clipped.tif`)** | Present (~30.8 m, `SOURCE_VERIFIED`) | `satellite_estimated` (unvalidated hydrology) | Fast 3x3 windowed read extracts `elevation_m`, `slope_degrees` (Horn 1981), `aspect_degrees` at selected coordinate. |
| **HydroSHEDS HydroRIVERS v1.0 & HydroBASINS L08** | Present (candidate GeoJSONs) | `hydrosheds_candidate` (~500m, unverified) | Rendered as toggleable candidate layers; point proximity (m/km) computed in `EPSG:32644` with `is_verified_river_geometry=False`. |
| **DMC DesInventar (`desinventar_validation_summary.json`)** | Present (2,300 records, 1965–2026) | Administrative-level historical archive | Displayed as regional Ratnapura/Kalutara context with explicit spatial/temporal caveats; never used as point probability. |
| **In-Situ Gauges, SoilGrids/GSMB, Official Flood/Landslide Polygons** | Missing / Uncalibrated | `unavailable` | Area-wide risk zones remain disabled (`Point-Only`); missing values remain `None` (`Insufficient Data`). |

---

## 4. Implementation Changes

### Backend
- **`backend/src/gis/terrain_service.py`**: Added `TerrainService.get_point_terrain(latitude, longitude)` using a 3x3 `rasterio` windowed read (or `SpatialTerrainProcessor` fallback for `.asc`) to extract `elevation_m`, `slope_degrees`, and `aspect_degrees` for arbitrary coordinates while keeping `hydrology_validated=False` and preserving NoData as `None`.
- **`backend/src/gis/river_watershed_service.py`**: Added cached `EPSG:32644` river geometry lookup `RiverWatershedService.get_point_river_context(latitude, longitude)` returning nearest candidate river distance with `is_verified_river_geometry=False`.
- **`backend/src/data/open_meteo_explorer_client.py`**: Added `PointWeatherWindowBundle` and `fetch_point_weather_window(latitude, longitude, past_days=3, forecast_hours=24)` with strict separation at `reference_hour_iso` between `past_current_hours` and `forecast_hours`, preserving `None` for missing values and supporting stale cached fallback on upstream errors.
- **`backend/src/services/risk_map_service.py`**: Created `RiskMapService.assess_point(...)` orchestrating Sri Lanka boundary validation, live NWP vs. synthetic test modes, independent Flood & Landslide assessments for both Current Conditions and Next 24h Forecast, DesInventar regional context, nearest station reference, and deterministic `input_signature` SHA-256 hashing (`inputs_unchanged` detection).
- **`backend/src/api/schemas.py`, `backend/src/api/v1/routes.py`, `backend/src/api/main.py`**: Added `RiskMapPointRequest`, `RiskMapPointResponse`, `POST /api/v1/assessments/risk-map/point`, and shared `httpx.AsyncClient` lifecycle attachment.

### Frontend
- **`frontend/src/lib/types.ts` & `frontend/src/lib/api-client.ts`**: Added TypeScript interfaces and `climateGuardApi.assessRiskMapPoint(...)`.
- **`frontend/src/app/risk-map/page.tsx`**:
  - Replaced synthetic-only flow with **Live Weather** default mode (auto-evaluates on coordinate click) and a clearly separated **Synthetic Test Mode**.
  - Updated **Map Layers** to dynamically reflect real availability (toggleable HydroSHEDS Candidate River Network & HydroBASINS Candidate Watershed, `Point-Query` status for Copernicus DEM GLO-30, and `Point-Only` for Flood/Landslide Risk Zones).
  - Added weather & freshness display (observation timestamp, retrieval timestamp, freshness pill, missing-as-`"Unavailable"`), **Current Conditions vs. Next 24h Forecast** tabs, **Temporal Assessment Log & Comparison** table, `inputs_unchanged` status banner, and regional DesInventar historical context.

---

## 5. Verification & Test Results

- **Backend Automated Tests** (`C:\Python314\python.exe -m pytest backend/tests/test_risk_map_dynamic.py backend/tests/test_api_v1.py backend/tests/test_weather_integration.py backend/tests/test_spatial_processor.py -v`):
  - **36 passed** in 25.99s (`6` new dynamic Risk Map tests + `30` existing regression tests):
    - Two locations with different weather inputs
    - Same location with different rainfall inputs and unchanged-input detection (`inputs_unchanged=True` vs `False`)
    - Missing and stale weather data (`None` preserved, never `0.0`, `Insufficient Data` returned)
    - Forecast vs. current/past separation (`is_forecast_projection=True`, explicit `"NOT observed rainfall"` note)
    - Upstream API failure and recovery
    - FastAPI `POST /api/v1/assessments/risk-map/point` integration and outside-Sri-Lanka rejection (`HTTP 422`)
- **Frontend Verification**:
  - `npm run typecheck` (`tsc --noEmit`): passed (exit code `0`)
  - `npm run lint` (`next lint`): passed with no ESLint warnings or errors

---

## 6. Scientific Limitations & Remaining Work

1. **Uncalibrated Provisional Weights & Thresholds**: Existing `ProvisionalFloodWeights` and `ProvisionalLandslideWeights` remain unchanged and uncalibrated; model indices are research indicators, not probabilities or official warnings.
2. **Unvalidated Hydrological Indicators**: `flow_accumulation_cells` and `twi` remain excluded from Risk Map scoring (`is_hydrology_validated=False`) pending field/gauge validation.
3. **7-Day Antecedent Precipitation (`api_7d`)**: Arbitrary coordinate live queries fetch a 3-day past window (`72h`), so `api_7d_mm` remains `None` (`Unavailable`) for arbitrary coordinates rather than being fabricated.
4. **Local Weather DB Staleness**: `data/weather.db` for the 9 reference stations is stale (`2026-11-26`); enabling `CG_WEATHER_AUTO_COLLECT_ENABLED=true` or running admin collection is required to keep station-level `api_7d_mm` current.
5. **No Area-Wide Risk Polygons**: Flood and landslide assessments remain strictly point-based until calibrated inundation/susceptibility models and verified government hydrography/geology layers are ingested.
