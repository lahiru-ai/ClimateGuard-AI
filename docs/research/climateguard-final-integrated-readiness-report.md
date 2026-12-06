# ClimateGuard AI: Final Integrated Verification and Research Readiness Report

**Assessment Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Workspace:** `D:\ClimateGuard AI`  
**Scope:** End-to-end technical regression, live integrated API verification, dataset readiness audit, scientific model readiness evaluation, and security/deployment assessment.  
**Disclaimer:** ClimateGuard AI is an experimental computational decision-support research prototype. It does **not** issue official emergency directives, flood alerts, or landslide evacuation orders, and its provisional composite indices are **not** calibrated probabilities.

---

## 1. Executive Summary

ClimateGuard AI is **technically operational and regression-clean** across its full-stack architecture (FastAPI backend, Next.js 15 App Router + Leaflet frontend, Open-Meteo NWP integration, OpenRouteService journey routing, Copernicus DEM GLO-30 terrain extraction, and scientific integrity guardrails). All **172** backend `pytest` tests, TypeScript typecheck, ESLint, and clean Next.js production build passed without errors or skipped assertions. Live API verification on `2026-12-05` confirmed that Weather Explorer, Journey Weather Intelligence, Flood/Landslide endpoints, and the Dynamic Risk Map (tested across **Ratnapura, Kalutara, Colombo, Kandy, and Nuwara Eliya**) operate reliably with strict provenance separation, current-vs-forecast separation, uncertainty reporting, outside-study-area scoping, synthetic test isolation, and NBRO informational-only separation.

However, **scientifically, the flood and landslide risk models remain `NOT_VALIDATED` for predictive or operational use**. Key environmental and ground-truth gaps persist: zero physical rain-gauge or river-stage time series locally, stale station SQLite weather archives (`2026-11-26`), `99.43%` ungeocoded DesInventar disaster records (`1974–2019` only; `2020–2026` missing), `34` missing historical daily CHIRPS v3 years locally, `35` failed SoilGrids WCS layers, absence of digital GSMB `1:100,000` geology, and authentication-paused NASA IMERG V07 and Copernicus GloFAS v4.0/v5.0 archives.

### Component Readiness Classification Summary

| Major Component | Classification | Primary Evidence |
|---|---|---|
| **Backend Test Suite & Frontend Build** | `VERIFIED` | `172/172` pytest passed (`138.60 s`), `tsc --noEmit` exit `0`, `next lint` 0 warnings/errors, clean `next build` exit `0`. |
| **API Health, Provenance & Integrity Guardrails** | `VERIFIED` | Live `/api/v1/health`, `/api/v1/info`, `/api/v1/data/availability`, `/api/v1/gis/*`, and Risk Map integrity flags verified. |
| **Weather Explorer** | `VERIFIED_WITH_LIMITATIONS` | Live Open-Meteo NWP + Sri Lanka Admin-0 validation works (`200 OK`); relies on ~9–11 km NWP estimates (`is_physical_observation=false`), not physical gauges. |
| **Journey Weather Intelligence** | `VERIFIED_WITH_LIMITATIONS` | Live OpenRouteService `driving-car` (`87.64 km`, `97.0 min`, 6 checkpoints Colombo→Ratnapura) + Open-Meteo hourly forecasts verified; does not model traffic/road closures. |
| **Dynamic Risk Map (`/risk-map`)** | `VERIFIED_WITH_LIMITATIONS` | Live 5-location validation, input signatures, synthetic isolation, and outside-AOI reduced-capability verified; DEM/HydroSHEDS clipped to Kalu Ganga AOI and weights uncalibrated. |
| **Station SQLite Weather Archive (`data/weather.db`)** | `VERIFIED_WITH_LIMITATIONS` | Schema and ingestion verified, but `auto_collection_enabled=false` and `last_successful_collection=2026-11-26T22:36:16+05:30` (~9 days stale). |
| **Copernicus DEM GLO-30 & Terrain Service** | `VERIFIED_WITH_LIMITATIONS` | `SOURCE_VERIFIED` elevation/slope inside Kalu Ganga AOI (`2880×1980`, `~30.8 m`); D8 `flow_accumulation_cells` and `twi` remain `hydrology_validated=false` and excluded from scoring. |
| **HydroSHEDS Candidate Rivers & Watersheds** | `VERIFIED_WITH_LIMITATIONS` | `PROCESSED_CANDIDATE_UNVERIFIED` (`403` HydroRIVERS segments, `9` HydroBASINS L08 sub-basins); not official Survey/Irrigation Dept boundaries. |
| **CHIRPS v3.0, SoilGrids 250m, WorldCover 2021, DesInventar** | `VERIFIED_WITH_LIMITATIONS` | Local files verified & quality-audited, but have coverage/upstream gaps (34 missing CHIRPS daily years, 35 failed SoilGrids WCS layers, 99.43% ungeocoded DesInventar). |
| **Flood Risk Engine (`FloodRiskEngine`)** | `NOT_VALIDATED` | Software logic & missing-data/unvalidated-hydrology gates verified; weights/thresholds are provisional/uncalibrated with zero gauge discharge validation. |
| **Landslide Risk Engine (`LandslideRiskEngine`)** | `NOT_VALIDATED` | Software logic & NBRO informational separation verified; weights/thresholds are provisional/uncalibrated with zero NBRO inventory or geotechnical validation. |
| **Official Gauges, GSMB Geology, IMERG V07, GloFAS** | `BLOCKED` | Official Meteo/Irrigation/NBRO/GSMB datasets require formal institutional requests; IMERG V07 & GloFAS require Earthdata / EWDS authentication; `desinventar.lk:8081` returns HTTP 500. |

---

## 2. Architecture and Functionality Status

| Layer | Technology / Module | Status | Notes |
|---|---|---|---|
| **Backend API** | FastAPI (`backend/src/api/main.py`, `v1/routes.py`, `weather_routes.py`, `weather_explorer_routes.py`, `journey_routes.py`, `notifications_routes.py`, `assistant_routes.py`) | `VERIFIED` | Shared `httpx.AsyncClient` lifespan management, `WeatherBackgroundScheduler` (disabled by default), global safe error handlers, environment-driven CORS. |
| **Frontend UI** | Next.js `15.5.29` App Router + React `19` + Tailwind CSS + Leaflet (`frontend/src/app/*`) | `VERIFIED` | 15 static/app routes built cleanly (`/`, `/weather-explorer`, `/journey-weather`, `/risk-map`, `/flood-assessment`, `/landslide-assessment`, `/rainfall-analytics`, `/warning-centre`, `/notifications`, `/assistant`, `/data-sources`, `/about`). |
| **Risk Engines** | `FloodRiskEngine`, `LandslideRiskEngine`, `UncertaintyReporter` (`backend/src/models/`) | `NOT_VALIDATED` (scientifically) / `VERIFIED` (software) | Explicit `is_hydrology_validated=False` server-enforced gate excludes unvalidated D8 `flow_accumulation_cells` and `twi`; reduced-capability mode re-normalizes weights when terrain is absent. |
| **GIS & Terrain** | `TerrainService`, `ElevationService`, `StudyAreaValidator` (`backend/src/gis/`, `backend/src/data/`) | `VERIFIED_WITH_LIMITATIONS` | Copernicus DEM GLO-30 clipped to Kalu Ganga AOI (`79.90°E–80.70°E, 6.40°N–6.95°N`); HydroSHEDS candidate layers explicitly marked unverified. |
| **Weather & Routing Providers** | Open-Meteo NWP API, Open-Meteo Geocoding, OpenRouteService Directions V2 | `VERIFIED_WITH_LIMITATIONS` | Live connectivity verified; bounded TTL caches with grid snapping; missing values preserved as `null`/`None`. |

---

## 3. Complete Regression Results (Phase 1)

All four regression checks were executed on `2026-12-05` without modifying model weights, thresholds, or security controls:

| Check | Command | Result | Details |
|---|---|---|---|
| **Backend Test Suite** | `python -m pytest` (in `backend/`, Python `3.14.7`, pytest `9.2.0`) | **PASSED** | **172 passed in 138.60s** (`0` failed, `0` skipped). Covers API v1, reliability, assistant, data catalog, acquisition utils, elevation service, flood/landslide engines, notifications, Open-Meteo collector, dynamic risk map, spatial processor, study area validator, weather explorer, and weather integration. |
| **Frontend Typecheck** | `npm run typecheck` (`tsc --noEmit`) | **PASSED** | Exit code `0`, 0 TypeScript errors. |
| **Frontend Lint** | `npm run lint` (`next lint`) | **PASSED** | Exit code `0`, 0 ESLint warnings or errors. |
| **Clean Production Build** | `Remove-Item .next; npm run build` (`next build`) | **PASSED** | Exit code `0`, all 15 routes compiled (`/risk-map` 10.8 kB, `/journey-weather` 11.2 kB, `/weather-explorer` 10.3 kB). |

No regressions were introduced by the recent Risk Map scientific integrity updates.

---

## 4. Live API Verification Results (Phase 2)

Live verification was performed against `http://127.0.0.1:8000` and `http://127.0.0.1:3000/risk-map` on `2026-12-05` (`17:46–17:49 +05:30`).

### 4.1 Core Endpoints, Weather Explorer, Journey Weather, and Assessments

| Endpoint | Status | Key Observed Results |
|---|---|---|
| `GET /api/v1/health` | `200` | `api_status="ok"`, `environment="development"`, `operational=true`. |
| `GET /api/v1/info` | `200` | `project_name="ClimateGuard AI"`, `version="0.7.0-prototype"`. |
| `GET /api/v1/data/availability` | `200` | `is_verified_watershed=false`; lists local schematic AOI, reference thresholds, Copernicus DEM, and candidate HydroSHEDS without false `measured` claims. |
| `GET /api/v1/gis/terrain` | `200` | `dem_available=true`, `hydrologically_conditioned=true`, `hydrology_validated=false`. |
| `GET /api/v1/gis/rivers` & `/watershed` | `200` | `candidate_river_available=true` (`403` features, `hydrosheds_candidate`), `is_verified_river_geometry=false`, `watershed_boundary_verified=false`. |
| `GET /api/v1/weather/status` | `200` | `auto_collection_enabled=false`, `last_successful_collection="2026-11-26T22:36:16.696740+05:30"` (station SQLite archive is ~9 days stale). |
| `GET /api/v1/warnings/summary` | `200` | `total_records=0`, `active=0`, `official_sources_count=4`, `note` directs users to official Sri Lankan authorities. |
| `GET /api/v1/locations/search?q=Ratnapura` | `200` | `2` geocoding results returned. |
| `GET /api/v1/weather/explore?latitude=6.6828&longitude=80.3992` | `200` | `provider="Open-Meteo NWP Forecast API"`, `data_tier="remote_estimate"`, `is_physical_observation=false`, `boundary_validation.is_verified_boundary=true` (`LK`), `temp=25.6°C`, `hourly_forecast=24` hours. |
| `POST /api/v1/journey/route` & `/report` (Colombo → Ratnapura) | `200` | `routing_provider="OpenRouteService Directions V2 (driving-car)"`, `total_distance_km=87.64`, `estimated_duration_minutes=97.0`, `checkpoints_total=6`, `checkpoints_with_forecast=6`, `max_wind_gusts_kmh=42.5`. Explicit travel-safety disclaimer included. |
| `POST /api/v1/assessments/flood` (manual / missing) | `200` | Manual (`15/35/90/160 mm`): `Elevated (0.521)`, `is_official_warning=false`. Missing inputs: `Insufficient Data (None)`. |
| `POST /api/v1/assessments/landslide` (manual) | `200` | Manual (`15/110/180 mm`, `85%` soil moisture): `Elevated (0.5139)`, `nbro_reference_check="LEVEL_2_AMBER"`, `is_official_warning=false`. |
| `POST /api/v1/assessments/flood/automatic?station_id=KG-PUT` | `200` | `Low (0.1613)`, `is_official_warning=false` (uses `data/weather.db` snapshot). |
| `POST /api/v1/assessments/landslide/automatic?station_id=KG-ELA` | `200` | `Moderate (0.2991)`, `is_official_warning=false`. |
| `GET http://127.0.0.1:3000/risk-map` | `200` | Clean Next.js production HTML served (`28,332` bytes). |

### 4.2 Dynamic Risk Map Live Validation Across 5 Locations (`POST /api/v1/assessments/risk-map/point`)

All 5 locations were queried live in `mode="live_weather"` on `2026-12-05` (`17:47 +05:30`, `latest_observation_timestamp="2026-12-05T17:00:00+05:30"`):

| Location (`lat, lon`) | Scope (`assessment_scope`) | Snapped NWP Grid | Rain 1h / 3h / 24h / 72h (mm) | Temp (°C) / SM (%) | DEM Elev (m) / Slope (°) | Cand. River Dist (m) | Current Flood (Idx) | Current Landslide (Idx / NBRO) | Next 24h Fcst Rain (mm) | Fcst Flood (Idx) | Fcst Landslide (Idx) | `input_signature` |
|---|---|---|---|---:|---:|---:|---|---|---:|---|---|---|
| **Ratnapura** (`6.6828, 80.3992`) | `kalu_ganga_study_area_prototype` | `6.71, 80.39` | `0.2 / 5.5 / 13.8 / 52.1` | `25.6 / 100.0` | `46.39 / 13.45°` | `222.4` | `Low (0.1831)` | `Moderate (0.295 / NONE)` | `5.5` | `Low (0.1223)` | `Moderate (0.3075)` | `bba529ad24118c71` |
| **Kalutara** (`6.5831, 79.9593`) | `kalu_ganga_study_area_prototype` | `6.57, 80.03` | `0.6 / 2.9 / 14.4 / 36.7` | `25.9 / 100.0` | `4.86 / 1.53°` | `419.6` | `Moderate (0.273)` | `Low (0.1655 / NONE)` | `0.5` | `Low (0.2109)` | `Low (0.1827)` | `3377289747d86593` |
| **Colombo** (`6.9271, 79.8612`) | `regional_exploratory_outside_kalu_ganga` | `6.92, 79.91` | `0.4 / 0.6 / 2.4 / 18.6` | `26.6 / 64.4` | `None / None` | `25259.2` | `Low (0.0293)` | `Low (0.1283 / NONE)` | `0.5` | `Low (0.0045)` | `Low (0.1638)` | `726469dbfaf97418` |
| **Kandy** (`7.2906, 80.6336`) | `regional_exploratory_outside_kalu_ganga` | `7.28, 80.63` | `0.2 / 5.8 / 8.2 / 19.5` | `23.3 / 100.0` | `None / None` | `54588.9` | `Low (0.0655)` | `Low (0.2184 / NONE)` | `4.6` | `Low (0.0237)` | `Moderate (0.2636)` | `16ea1fe3fd3c8741` |
| **Nuwara Eliya** (`6.9708, 80.7832`) | `regional_exploratory_outside_kalu_ganga` | `6.92, 80.82` | `0.7 / 3.6 / 10.9 / 32.2` | `15.5 / 100.0` | `None / None` | `35550.0` | `Low (0.0747)` | `Low (0.222 / NONE)` | `11.5` | `Low (0.0596)` | `Moderate (0.2842)` | `6410fb658212f61c` |

### 4.3 Integrity Guardrail Verification

- **Location-Specific Weather & Provenance:** Each coordinate resolves to its Open-Meteo grid cell with `data_tier="remote_estimate"`, `is_physical_observation=false`, and `api_7d_mm=null` (explicitly noting 192h continuous history is required).
- **Terrain Availability & Outside-Study-Area Labels:** Inside Kalu Ganga (`Ratnapura`, `Kalutara`), `dem_available=true` and `reduced_capability_due_to_missing_terrain=false`. Outside Kalu Ganga (`Colombo`, `Kandy`, `Nuwara Eliya`), `dem_available=false`, `elevation_m=null`, `slope_degrees=null`, `reduced_capability_due_to_missing_terrain=true`, and `assessment_scope="regional_exploratory_outside_kalu_ganga"`. `hydrology_validated=false` across all 5 locations.
- **Current vs. Forecast Separation:** Current assessments carry `is_forecast_projection=false`; forecast assessments carry `is_forecast_projection=true`.
- **Uncertainty Indicators:** All 5 live assessments report `model_uncertainty_level="ELEVATED_UNCERTAINTY"` (due to NWP-only rainfall, unverified/missing terrain, and uncalibrated weights).
- **Synthetic Test & NBRO Separation:** Running Ratnapura in `mode="synthetic_test"` (`30/60/140/220 mm`, `85%` soil moisture) produced `Flood=Elevated (0.7212)`, `Landslide=Elevated (0.6192)`, and overridden `nbro_reference_check.criterion_level="NOT_APPLICABLE_SYNTHETIC"` (`is_official_warning=false`).
- **Input Signature Consistency:** Re-querying Ratnapura with `previous_input_signature="bba529ad24118c71"` returned `inputs_unchanged=true`, matching signature `bba529ad24118c71`, and `"Assessment inputs have not changed since the previous evaluation."`

---

## 5. Dataset Inventory and Readiness (Phase 3)

No new datasets were downloaded during this verification. Inventory reflects verified local files and manifests under `data/`:

| Dataset | Source | Spatial Coverage | Temporal Coverage | Resolution | Missing Data | Validation Status | Limitations | Flood Modelling Suitability | Landslide Modelling Suitability |
|---|---|---|---|---|---|---|---|---|---|
| **Copernicus DEM GLO-30** | ESA / Airbus (`EGM2008`, `EPSG:4326`) | Kalu Ganga AOI (`79.90°E–80.70°E, 6.40°N–6.95°N`, `2880×1980`) | Static | `~30.8 m` (`0.000278°`) | `1,980` ocean/edge NoData pixels (`-9999.0` preserved) | `SOURCE_VERIFIED` (DEM); `CONDITIONED_UNVALIDATED_HYDROLOGY` (D8/TWI) | Clipped to Kalu Ganga AOI; DSM (includes canopy/buildings); D8 routing unvalidated against gauge/surveyed channels | **Moderate (Screening):** Elevation & slope usable; D8 `flow_accumulation_cells` excluded until validated | **Moderate (Screening):** Slope & aspect usable; `twi` excluded until validated |
| **CHIRPS v3.0** | UCSB CHC (`rnl` & `sat` Final COGs) | Kalu Ganga AOI (`176` pixels, `EPSG:4326`) | Monthly: `1981-01..2026-10` (`550` mo); Daily: `2003` + `2016-01..2026-10` (`4,322` days) | `0.05°` (`~5.5 km`) | **`34` daily years missing locally** (`1981–2002`, `2004–2015`; `74.18%` of calendar) | `VERIFIED` (monthly closure `<0.00007 mm`; `rnl` vs `sat` `r=0.7841`) | Daily totals rescaled to monthly gauge totals without daily station blending; `sat` unavailable pre-1998 | **Limited:** Supports 46-yr monthly climatology & 2016–2026 daily screening; insufficient alone for sub-daily flash-flood peaks | **Limited:** Coarse 5.5 km grid & missing 2004–2015 limit historical event matching to `20.02%` |
| **ISRIC SoilGrids 250m v2.0** | ISRIC WCS (`maps.isric.org`) | Kalu Ganga AOI (`244×356`, `78,057` land px) | Static (global ML predictions) | `~250 m` (`0.00225°`) | **`35` of `129` WCS layers failed upstream**; `10.14%` ocean/urban mask | `VERIFIED_WITH_LIMITATIONS` (`clay+sand+silt` = `1000.0 g/kg`) | Topsoil `0–100 cm` QRF predictions, not local boreholes, dynamic moisture, or saprolite shear strength | **Low–Moderate:** Provides topsoil texture context; not calibrated infiltration/runoff | **Low–Moderate:** Useful screening context (`Q0.05–Q0.95`), lacks deep regolith/geotechnical properties |
| **ESA WorldCover 2021 v2.0** | ESA (`N06E078`, `EPSG:4326`) | Kalu Ganga AOI (`6600×9600`, `63.36M` px) | 2021 epoch | `10 m` (`0.000083°`) | `0` NoData pixels in AOI | `VERIFIED` (`86.83%` tree cover, `2.64%` built-up, `4.96%` water) | Conflates natural rainforest with tea/rubber agroforestry; static 2021 snapshot | **Moderate:** Useful for land-cover runoff/exposure screening | **Moderate:** Useful for cover screening, but cannot separate agroforestry from intact forest |
| **HydroSHEDS (HydroRIVERS & HydroBASINS L08)** | WWF / Lehner & Grill (2013) | Kalu Ganga candidate basin (`MAIN_BAS=4080049010`, `403` river segments, `9` sub-basins) | Static | `~500 m` (15 arc-sec) | None in candidate subset | `CANDIDATE_UNVERIFIED` | Approximate global model flowlines/basins; **not** official Survey/Irrigation Dept boundaries | **Screening Only:** Cannot substitute for surveyed river cross-sections or official basin bounds | **Screening Only:** Context only |
| **DesInventar (Ratnapura & Kalutara)** | UNDRR `desinventar.net` (`lka`) | Ratnapura (`1,650`) & Kalutara (`650`) districts (`2,300` rows) | `1974-10-01` to `2019-12-31` | District / DSD (`0.57%` geocoded) | **`99.43%` missing coords** (`2,287/2,300`); **`2020–2026` missing**; `2` invalid dates; `3` duplicate pairs | `VERIFIED_WITH_LIMITATIONS` | Severe 2000s reporting bias (`69.9%` of rows); `11/32` DSDs lie outside Kalu Ganga; `desinventar.lk:8081` HTTP 500 | **Low (DSD-level only):** Cannot validate pixel/gauge flood models without geocoding & post-2019 records | **Low:** Only `326` landslide + `11` subsidence rows, mostly ungeocoded & mixing cutting failures |
| **Open-Meteo NWP (Live & SQLite)** | Open-Meteo Forecast/Analysis API | Live: All Sri Lanka; SQLite: 9 Kalu Ganga reference points | Live: 72h past + 24h fcst; SQLite: stale (`2026-11-26`) | `~9–11 km` NWP grid | `api_7d` unavailable for arbitrary points | `SOURCE_VERIFIED` (`remote_estimate`) | Modelled NWP estimates, not physical rain gauges; soil moisture normalized by nominal `0.45 m³/m³` | **Moderate (Operational Screening):** Good for real-time prototype, uncalibrated against gauges | **Moderate (Operational Screening):** Surface soil moisture cap (`100%` at `>=0.45 m³/m³`) is uncalibrated |
| **Geology (GSMB / GLiM v1.0)** | GSMB Sri Lanka / PANGAEA `788537` | GLiM: `9` cells (`0.5°`); GSMB: `0` digital files | Static | GLiM `0.5°` (`~55.5 km`) | GSMB `1:100,000` digital GIS completely absent | `BLOCKED` / `NOT_SCIENTIFICALLY_SUITABLE` (GLiM) | GLiM `0.5°` is far too coarse for basin-scale lithology; GSMB has no public GIS downloads | **Unsuitable** | **Unsuitable (Critical Gap):** Lithology/faults missing |
| **Official Gauges, IMERG V07, GloFAS v4/v5** | Meteo / Irrigation / NASA / CEMS | Kalu Ganga / Global | Not acquired | Point / `0.10°` / `0.05°` | `100%` missing locally | `BLOCKED` | Auth/institutional barriers (`_netrc`, `.cdsapirc`, formal RTI/MoU) | **Blocked (Critical Gap):** Zero observed discharge/stage for calibration | **Blocked:** Zero Meteo daily rain gauges for threshold calibration |

---

## 6. Flood Model Readiness (`NOT_VALIDATED`)

- **Input Suitability:** Uses `rain_1h`, `rain_3h`, `rain_24h`, `rain_72h`, optional `api_7d` (unavailable for arbitrary Risk Map points), Copernicus DEM `elevation_m` and `slope_degrees` (inside Kalu Ganga AOI only), and optional historical priors. Unvalidated D8 `flow_accumulation_cells` and unverified `distance_to_river_km` are **correctly excluded** (`is_hydrology_validated=False`).
- **Rainfall Accumulation:** Rolling windows (`1h`, `3h`, `6h`, `24h`, `72h`) are causally computed from Open-Meteo hourly NWP series; missing hours are preserved as `None` rather than coerced to `0.0`.
- **Terrain Indicators:** Outside Kalu Ganga AOI, `FloodRiskEngine` enters reduced-capability mode, re-normalizing weights solely across `rainfall_intensity` (`0.30`) and `accumulated_rainfall` (`0.40`).
- **Threshold Calibration & Historical Alignment:** `ProvisionalFloodWeights` (`intensity_1h_ref_mm=50.0`, `accum_24h_ref_mm=150.0`, `accum_72h_ref_mm=250.0`) are **uncalibrated research assumptions**. Zero Irrigation Department river-stage/discharge series exist locally to calibrate flood-stage exceedance or validate composite scores.
- **Uncertainty Reporting:** `UncertaintyReporter` accurately separates evidence quality, `ELEVATED_UNCERTAINTY`, uncalibrated status, and `is_official_warning=false`.

---

## 7. Landslide Model Readiness (`NOT_VALIDATED`)

- **Input Suitability:** Evaluates 6 conceptual indicators (`rainfall_intensity`, `antecedent_wetness`, `slope_terrain`, `soil_geology`, `land_cover`, `historical_evidence`), but in live Risk Map operation only rainfall, Open-Meteo surface soil moisture (`0–1 cm` normalized against nominal `0.45 m³/m³` porosity), and Copernicus DEM slope (inside AOI) are active. Unvalidated `twi` is **excluded** (`is_hydrology_validated=False`), and GSMB lithology/faults and NBRO inventories are unavailable.
- **NBRO Reference Separation:** `NBROReferenceCheck` compares `rain_1h` and `rain_24h` against informational NBRO guidelines (`>75 mm/24h` Level 1, `>100 mm/24h` Level 2, `>150 mm/24h` or `>75 mm/1h` Level 3). It is explicitly marked `is_official_warning=false` and overridden to `NOT_APPLICABLE_SYNTHETIC` in synthetic test mode.
- **Threshold Calibration & Historical Alignment:** `ProvisionalLandslideWeights` (`slope_critical_deg=35.0`, `accum_24h_ref_mm=150.0`, `accum_72h_ref_mm=200.0`) remain **uncalibrated**. DesInventar contains only `326` landslide records (`1974–2019`, `99.43%` ungeocoded), which is insufficient for pixel-level ROC/PR calibration.

---

## 8. Scientific Limitations

1. **No Independent Predictive Validation:** Zero empirical skill metrics (ROC-AUC, Brier score, false-alarm rate, hit rate) have been established against real Sri Lankan flood or landslide events.
2. **Absence of Physical Observations:** All live weather inputs are Open-Meteo NWP model estimates (`~9–11 km`), not Department of Meteorology rain gauges or Irrigation Department river-stage sensors.
3. **Clipped AOI & Unverified Hydrography:** Copernicus DEM GLO-30 and HydroSHEDS candidate layers cover only the rectangular Kalu Ganga AOI; outside locations (`Colombo`, `Kandy`, `Nuwara Eliya`) operate in rainfall-only reduced-capability mode.
4. **Soil Moisture Saturation Cap:** Open-Meteo volumetric soil moisture `>= 0.45 m³/m³` saturates at `100.0%` under an uncalibrated global porosity assumption.
5. **Incomplete Historical & Geological Archives:** `34` years of daily CHIRPS v3 (`1981–2002`, `2004–2015`), `2020–2026` DesInventar records, GSMB `1:100,000` geology, and `35` SoilGrids WCS layers are missing.

---

## 9. Security and Deployment Readiness

- **Production Hardening (`VERIFIED`):** `CG_ENV=production` disables `/docs`, `/redoc`, and `/openapi.json` and blocks `X-User-Id` demo authentication with HTTP `403` (verified by `test_production_hardening_disables_docs_and_blocks_x_user_id`).
- **Admin Endpoint Protection (`VERIFIED`):** Manual weather collection (`POST /api/v1/weather/collect`) is protected by `CG_ADMIN_API_KEY`.
- **Input Validation & Error Handling (`VERIFIED`):** Strict Pydantic schemas reject out-of-range coordinates, negative rainfall, and extra fields (`422`), and global exception handlers never leak stack traces.
- **Operational Note:** Before public deployment, configure `CG_ENV=production`, `CG_ADMIN_API_KEY`, explicit `CORS_ORIGINS`, and enable `WeatherBackgroundScheduler` (`WEATHER_AUTO_COLLECT_ENABLED=true`) if station-level automatic assessments are used.

---

## 10. Critical Outstanding Issues

| Priority | Issue | Impact |
|---|---|---|
| **P0** | Zero Irrigation Dept river stage/discharge or Dept. of Meteorology daily rain-gauge archives locally | Blocks hydrological validation of D8/TWI, flood-stage calibration, and NWP bias correction. |
| **P0** | Zero NBRO historical landslide GPS/polygon inventory & missing GSMB `1:100,000` digital geology | Blocks landslide susceptibility calibration and lithological/structural modelling. |
| **P1** | Station SQLite archive (`data/weather.db`) stale since `2026-11-26` (`auto_collection_enabled=false`) | Automatic station endpoints (`/assessments/*/automatic`) evaluate 9-day-old weather until refreshed. |
| **P1** | `34` missing CHIRPS v3 daily years (`1981–2002`, `2004–2015`) & DesInventar `2020–2026` gap (`desinventar.lk` HTTP 500) | Limits historical storm-event matching to `20.02%` (`460` records) and excludes recent 2020–2026 events. |
| **P2** | `35` failed SoilGrids WCS layers & auth-blocked IMERG V07 / GloFAS v4.0 | Leaves gaps in soil uncertainty bands and blocks independent satellite/reanalysis cross-validation. |

---

## 11. Prioritized Research Roadmap

1. **Immediate (Data Completeness & Operational Hygiene):**
   - Acquire missing **CHIRPS v3.0 `2004–2015` (and `1998–2002`)** daily `rnl` and `sat` grids to unlock antecedent rainfall analysis for the `1,608` DesInventar events in the 2000s.
   - Enable `WeatherBackgroundScheduler` or scheduled admin collection so `data/weather.db` remains current.
   - Retry the `35` failed ISRIC SoilGrids WCS layers via WebDAV/GEE fallback.
2. **Short-Term (External Auth & Geocoding):**
   - Configure NASA Earthdata (`_netrc`) and Copernicus EWDS (`.cdsapirc`) credentials to acquire **IMERG V07** and **GloFAS v4.0/v5.0** for independent multi-source rainfall/discharge cross-checking.
   - Clean DesInventar QA exclusions (`2005-02-30`, `2001-04-31`, `3` duplicate pairs) and geocode verified GN/locality strings against `lka_adm4` GNDs.
3. **Medium-Term (Institutional Data & Hydrological Validation):**
   - Submit formal data/RTI requests to **Department of Meteorology**, **Department of Irrigation**, **NBRO**, **GSMB**, and **DMC** for station observations, surveyed river/basin geometry, landslide inventories, `1:100,000` geology, and post-2019 DesInventar exports.
   - Validate Copernicus DEM D8 flow accumulation and TWI against surveyed river networks before lifting `is_hydrology_validated=False`.
4. **Long-Term (Model Calibration & Probabilistic Output):**
   - Perform out-of-sample hindcasting and threshold calibration against verified gauge and landslide inventories before reporting calibrated probabilities.
