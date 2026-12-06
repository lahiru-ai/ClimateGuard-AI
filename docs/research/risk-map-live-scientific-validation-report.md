# ClimateGuard AI Risk Map: Live Scientific Validation Report

**Validation Date:** 2026-12-05 (`Asia/Colombo`, `+05:30`)  
**Target System:** `D:\ClimateGuard AI` — FastAPI (`http://127.0.0.1:8000`) & Next.js (`http://127.0.0.1:3000/risk-map`)  
**Scope:** Live scientific validation of coordinate selection, weather provenance, flood/landslide calculations, current vs. forecast separation, temporal comparison, spatial integrity, and full regression.

---

## 1. Test Locations & Geographic Coordinates

Coordinates were obtained from standard geographic references (`latitude.to`, `longitude-latitude-maps.com`, `geodatos.net`, `mindat.org`) prior to live API and UI testing:

| # | Location | Latitude (WGS84) | Longitude (WGS84) | Inside Kalu Ganga AOI? | Local Copernicus DEM Coverage? |
|---|---|---:|---:|:---:|:---:|
| 1 | **Ratnapura** | `6.6828` | `80.3992` | Yes | Yes (`SOURCE_VERIFIED`) |
| 2 | **Kalutara** | `6.5831` | `79.9593` | Yes | Yes (`SOURCE_VERIFIED`) |
| 3 | **Colombo** | `6.9271` | `79.8612` | No | No (`UNAVAILABLE`) |
| 4 | **Kandy** | `7.2906` | `80.6336` | No | No (`UNAVAILABLE`) |
| 5 | **Nuwara Eliya** | `6.9708` | `80.7832` | No | No (`UNAVAILABLE`) |

---

## 2. Live API Validation Results (`POST /api/v1/assessments/risk-map/point`)

### 2.1 Weather, Terrain, and Risk Outputs Across the 5 Locations

All 5 locations were queried live in `mode: "live_weather"` on `2026-12-05` between `17:21` and `17:25` (`+05:30`):

| Location | Freshness | Latest Obs Time (`+05:30`) | Rain 1h / 3h / 24h / 72h (mm) | Temp (°C) | Soil Moist. (%) | DEM Elev (m) / Slope (°) | Candidate River Dist (m) | Current Flood (Index) | Current Landslide (Index / NBRO) | Next 24h Fcst Rain (mm) | Fcst Flood (Index) | Fcst Landslide (Index) | `input_signature` |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---|
| **Ratnapura** | `fresh_cached` | `2026-12-05T17:00:00+05:30` | `0.2 / 4.4 / 12.1 / 50.4` | `25.9` | `100.0` | `46.39 m / 13.45°` | `222.4` | `Low` (`0.175`) | `Moderate` (`0.2895` / `NONE`) | `10.2` (peak 1h `2.7`) | `Low` (`0.1442`) | `Moderate` (`0.3203`) | `dffcec1abcc35078` |
| **Kalutara** | `fresh_live` | `2026-12-05T17:00:00+05:30` | `0.1 / 0.7 / 8.3 / 30.6` | `26.2` | `100.0` | `4.86 m / 1.53°` | `419.6` | `Moderate` (`0.2504`) | `Low` (`0.151` / `NONE`) | `6.6` (peak 1h `4.3`) | `Moderate` (`0.2566`) | `Low` (`0.2077`) | `946c06ac371923b1` |
| **Colombo** | `fresh_live` | `2026-12-05T17:00:00+05:30` | `0.1 / 2.0 / 5.8 / 22.0` | `26.9` | `73.3` | `None / None` | `25259.2` | `Low` (`0.0457`) | `Low` (`0.156` / `NONE`) | `4.8` (peak 1h `3.2`) | `Low` (`0.0457`) | `Low` (`0.2126`) | `7a5e9e9c0457e32f` |
| **Kandy** | `fresh_live` | `2026-12-05T17:00:00+05:30` | `0.2 / 4.0 / 8.5 / 19.8` | `23.6` | `100.0` | `None / None` | `54588.9` | `Low` (`0.0578`) | `Low` (`0.2108` / `NONE`) | `4.8` (peak 1h `0.9`) | `Low` (`0.0269`) | `Moderate` (`0.2662`) | `178fe19c78d945af` |
| **Nuwara Eliya** | `fresh_live` | `2026-12-05T17:00:00+05:30` | `0.4 / 3.1 / 12.3 / 33.6` | `15.7` | `100.0` | `None / None` | `35550.0` | `Low` (`0.0766`) | `Low` (`0.2225` / `NONE`) | `8.7` (peak 1h `1.3`) | `Low` (`0.0469`) | `Moderate` (`0.2777`) | `891c67122011385a` |

---

## 3. Scenario-by-Scenario Scientific Verification

### Scenario A: Coordinate Selection
- **Verified**: Selecting each coordinate queries Open-Meteo NWP for that coordinate's snapped grid cell and extracts Copernicus DEM GLO-30 terrain when inside the clipped Kalu Ganga raster (`Ratnapura`: `46.39 m`, `13.45°`; `Kalutara`: `4.86 m`, `1.53°`).
- **Verified**: Changing location updates weather, terrain, river proximity, `input_signature`, and both Flood & Landslide risk indices.

### Scenario B: Weather Provenance
- **Provider**: `Open-Meteo NWP Forecast/Analysis API (Model Estimate, NOT physical gauge)` (`Weather data by Open-Meteo.com (CC-BY 4.0)`).
- **Model & Classification**: `data_tier: "remote_estimate"`, `is_physical_observation: false`. Open-Meteo Forecast API does not expose an explicit NWP model-run identifier in the JSON payload; `retrieval_timestamp` and `latest_observation_timestamp` (`+05:30`) are both explicitly recorded.
- **Units & Missing-Value Handling**: Rainfall in `mm`, temperature in `°C`, soil moisture normalized as `%` of nominal `0.45 m³/m³` porosity (capped at `100.0%`). Missing values remain `None` (`"Unavailable"` in UI) and are never coerced to `0.0`.
- **Freshness**: `fresh_live` on initial coordinate fetch, `fresh_cached` within TTL, and `stale_cached_fallback` when upstream fails with a cached entry available.

### Scenario C: Risk Calculations
- **Retrieved Inputs**: Flood and Landslide engines run independently using retrieved NWP rainfall, soil moisture (for Landslide), and Copernicus DEM elevation/slope (inside Kalu Ganga).
  - Example physical contrast: **Kalutara** (`4.86 m`, `1.53°`) scores higher on Flood (`Moderate`, `0.2504`) than **Ratnapura** (`46.39 m`, `13.45°`, `Low`, `0.175`), whereas **Ratnapura** scores higher on Landslide (`Moderate`, `0.2895`) than **Kalutara** (`Low`, `0.151`).
- **Rainfall Sensitivity (`synthetic_test` at Ratnapura)**:
  - High rainfall (`rain_1h=30.0`, `rain_24h=140.0`, `rain_72h=220.0`, `soil_moisture_pct=85.0`) -> Flood `Elevated (0.6989)`, Landslide `Elevated (0.5707)`, NBRO `LEVEL_2_AMBER`.
  - Missing rainfall (all `null`) -> Flood `Insufficient Data`, Landslide `Insufficient Data` (never claims "Safe").
- **Unchanged Inputs**: Re-running Ratnapura with `previous_input_signature = "dffcec1abcc35078"` returned `inputs_unchanged: true`, matching signature `dffcec1abcc35078`, and `change_summary: "Assessment inputs have not changed since the previous evaluation."`

### Scenario D: Current vs. Forecast Modes
- **Verified**: Forecast window (`2026-12-05T18:00:00+05:30` → `2026-12-06T17:00:00+05:30`) is strictly separated from past/current NWP hours (`<= 2026-12-05T17:00:00+05:30`).
- **Verified**: Forecast assessments carry `is_forecast_projection: true` and explicit `"FORECAST PROJECTION ONLY ... NOT observed rainfall"` provenance notes. In the UI, the **Next 24h Forecast** tab displays a dedicated amber warning banner.

### Scenario E: Temporal Comparison
- **Verified in API & Live UI**: Repeating the Ratnapura assessment in the browser updated the status banner to `"Assessment inputs have not changed since the previous evaluation."` and added a second row (`Unchanged`) in **Temporal Assessment Log & Comparison**. Clicking near the Kalutara coast (`6.6202, 79.9481`) appended a third row (`8.3 mm` 24h rain, `Low (0.22)` Flood, `Low (0.18)` Landslide) with distinct timestamps.

### Scenario F: Spatial Integrity
- **No Fabricated Polygons**: Leaflet map renders only the approximate AOI, candidate HydroBASINS L08 watershed, candidate HydroRIVERS network, reference points, and the single selected coordinate marker. Risk Zones remain `Point-Only`.
- **Unverified River Geometry**: `is_verified_river_geometry: false` (`HydroSHEDS ~500m, unverified`).
- **DEM & Hydrology**: `hydrology_validated: false`; unvalidated hydrological indicators (`flow_accumulation_cells`, `twi`) remain excluded from scoring. Outside Kalu Ganga (`Colombo`, `Kandy`, `Nuwara Eliya`), DEM elevation and slope remain `None` (`UNAVAILABLE`).

---

## 4. Live UI Verification & Failure Observed / Resolved

- **Initial Failure Encountered**: During the first browser check on `http://127.0.0.1:3000/risk-map`, the pre-existing `next dev` process had left dev-mode `vendor-chunks` inside `frontend/.next`, causing an HTTP `500` (`Cannot find module './vendor-chunks/lucide-react.js'`) and `404` static chunk errors after `next build`.
- **Resolution**: Stopped the stale process, deleted `frontend/.next`, ran a clean `npm run build`, and started `npm run start`.
- **Post-Fix Live UI Result**: `http://127.0.0.1:3000/risk-map` returned `200 OK` with `API Connected`, zero console errors, zero failed network requests, no `"Day 9"` or other dev-day badges in the sidebar, and full interactive verification of Map Layers, Live Weather mode, Next 24h Forecast tab, Refresh (`Unchanged`), and map-click updates (screenshot `final_step_34.png`).

---

## 5. Scenario G: Full Regression Suite Results

| Check | Command | Result |
|---|---|---|
| **Complete Backend Suite** | `C:\Python314\python.exe -m pytest backend/tests -q` | **171 passed** in 136.58s (0 failures, 0 skipped) |
| **Frontend Typecheck** | `npm run typecheck` (`tsc --noEmit`) | **Passed** (exit code `0`) |
| **Frontend Lint** | `npm run lint` (`next lint`) | **Passed** (0 warnings, 0 errors) |
| **Frontend Production Build** | `npm run build` (`next build`) | **Passed** (exit code `0`; `/risk-map` 10.4 kB) |

---

## 6. Scientific Limitations

1. **Clipped DEM & River Scope**: Local Copernicus DEM GLO-30 and HydroSHEDS candidate layers cover only the Kalu Ganga AOI; coordinates outside (`Colombo`, `Kandy`, `Nuwara Eliya`) correctly report `dem_available: false` and measure river distance to the Kalu Ganga subset rather than a national river network.
2. **Uncalibrated Provisional Weights**: Existing flood and landslide weights/thresholds remain provisional and uncalibrated; composite indices are research indicators, not probabilities or official DMC/NBRO/Irrigation Dept warnings.
3. **Soil Moisture Saturation Cap**: Open-Meteo surface volumetric soil moisture >= `0.45 m³/m³` maps to `100.0%` under the nominal porosity normalization, which is uncalibrated for local Sri Lankan soils.
4. **No `api_7d` for Arbitrary Points**: Live coordinate queries use a 3-day past window (`72h`), so 7-day antecedent precipitation (`api_7d_mm`) remains `None` (`Unavailable`) for arbitrary coordinates.
5. **Stale Station SQLite Archive**: `data/weather.db` for the 9 reference stations remains stale (`2026-11-26`) until scheduled or admin-triggered collection is run.

---

## 7. Focused Scientific Integrity Audit & Hardening

A follow-up scientific integrity audit examined all 8 edge-case and communication safeguards without altering any provisional model weights or thresholds:

1. **Why Synthetic High-Rainfall Returned `NBRO: LEVEL_2_AMBER`**:
   - `LandslideRiskEngine._evaluate_nbro_reference(fv)` compares `rain_1h_mm` and `rain_24h_mm` against `NBRO_THRESHOLDS` regardless of `provenance_by_feature["rainfall_features"]`. Consequently, `rain_24h=140.0 mm` (> `100.0 mm` Level 2 threshold) returned `criterion_level: "LEVEL_2_AMBER"`.
2. **Preventing Synthetic Inputs from Implying an Official NBRO Warning**:
   - Updated `RiskMapService._format_landslide_output` (`backend/src/services/risk_map_service.py`) so that when `rainfall_features == "synthetic_test_data"`, `nbro_reference_check` is overridden to `criterion_level: "NOT_APPLICABLE_SYNTHETIC"` with `is_official_warning: false` and an explicit note that synthetic inputs cannot generate or imply an official NBRO warning.
3. **Separating Prototype Landslide Classifications from NBRO Reference Thresholds**:
   - Updated `frontend/src/app/risk-map/page.tsx` to render `nbro_reference_check` in a visually separate sub-card titled **"Informational NBRO Rainfall Threshold Check (Not an Official Advisory)"**, distinct from the prototype landslide risk index (`Low`/`Moderate`/`Elevated`/`High`). Forecast NBRO checks also carry explicit `scope_and_limitations` stating they are forecast-only comparisons, not active advisories.
4. **Why Scores Are Still Produced When DEM Terrain Is Unavailable**:
   - `FloodRiskEngine` and `LandslideRiskEngine` operate in reduced-capability mode by re-normalizing weights across available indicators when DEM terrain is missing (`elevation_m=None`, `slope_degrees=None`).
   - Outside Kalu Ganga (`Colombo`, `Kandy`, `Nuwara Eliya`), **Flood** scores are driven solely by `rainfall_intensity` + `accumulated_rainfall` (weights `0.30 + 0.40` re-normalized), and **Landslide** scores are driven solely by `rainfall_intensity` + `antecedent_rainfall_wetness` (rainfall + Open-Meteo `soil_moisture_pct`, weights `0.25 + 0.25` re-normalized).
   - `RiskMapService` now explicitly returns `contributing_indicators` and `reduced_capability_due_to_missing_terrain`, and the UI displays an amber `"Reduced-Capability Mode"` notice plus the exact `Contributing Indicators`.
5. **Missing Terrain Reflected in Uncertainty & Evidence Quality**:
   - Verified in `UncertaintyReporter._build_report` (`backend/src/models/uncertainty.py`): missing `elevation_m`/`slope_degrees` sets `unverified_terrain_information: true`, appends `"Real Copernicus DEM and/or verified river/geological layers are unavailable."` to `unreliability_reasons`, and keeps `model_uncertainty_level` at `"ELEVATED_UNCERTAINTY"` (with `evidence_quality_reason` noting reduced-capability mode).
6. **Outside-Kalu-Ganga Regional Exploratory Scope**:
   - Added `location.assessment_scope` (`"kalu_ganga_study_area_prototype"` vs. `"regional_exploratory_outside_kalu_ganga"`) in `RiskMapService`, and added an amber banner in `frontend/src/app/risk-map/page.tsx` explicitly identifying outside-AOI coordinates as **Regional Exploratory Assessments (Outside Kalu Ganga Study Area)**.
7. **Forecast-Based Scores Labelled as Model Projections**:
   - Forecast cards are explicitly titled `Flood Projection (Next 24h Model Forecast)` and `Landslide Projection (Next 24h Model Forecast)` with `is_forecast_projection: true`, exact forecast window timestamps, and `"NOT observed rainfall"` notices.
8. **Scores Never Described as Probabilities**:
   - UI index labels explicitly read `Provisional Index (0–1, Not a Probability)`, matching `uncertainty_report.prediction_probability_status: "NOT_AVAILABLE: Provisional composite index is NOT a calibrated probability."`.

### Post-Audit Regression Verification
- **Backend (`C:\Python314\python.exe -m pytest backend/tests/test_risk_map_dynamic.py backend/tests/test_api_v1.py backend/tests/test_weather_integration.py backend/tests/test_landslide_risk_engine.py backend/tests/test_flood_risk_engine.py -v`)**: **46 passed** in 38.95s (including `test_outside_kalu_ganga_exploratory_scope_and_missing_terrain_transparency` and `NOT_APPLICABLE_SYNTHETIC` NBRO assertion).
- **Frontend (`npm run typecheck` & `npm run lint`)**: Passed with 0 errors and 0 warnings.

