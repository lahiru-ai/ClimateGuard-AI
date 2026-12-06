# ClimateGuard AI: Complete Data Validity and Dataset Sufficiency Audit

**Audit Date:** 2026-11-27  
**Project:** ClimateGuard AI (`D:\ClimateGuard AI`)  
**Audit Scope:** Read-only end-to-end audit of all data files, weather records, DEM/terrain products, river/watershed geometries, historical disaster archives, risk engines, and evaluation readiness.

---

## 1. Executive Summary
ClimateGuard AI has a **well-engineered, provenance-aware software architecture** with strong anti-leakage, missing-data, and non-fabrication safeguards. However, **the current dataset portfolio is NOT sufficient for calibrated flood or landslide predictive modeling or scientific accuracy claims**.

- **Overall Suitability Category:** **Suitable with limitations** *(for continued software/GIS research prototyping and pipeline engineering ONLY; **Insufficient for intended use** as a calibrated predictive hazard model)*.
- **Key Strengths:** Genuine Copernicus DEM GLO-30 (~30.8 m) mosaic, genuine HydroSHEDS candidate river (`403` segments) and watershed (`9` sub-basins) layers, and validated Open-Meteo NWP weather records (`855` past/current + `225` forecast rows) with strict separation of synthetic test data.
- **Critical Gaps:** **Zero (`0`) verified historical flood or landslide events** (`data/historical/` does not exist), **no physical rain-gauge or river-gauge observations**, **insufficient weather history (`95 h` < `192 h`) for `api_7d_mm`**, **stale current weather (`>25 h` old)**, **approximate town/locality coordinates** (`is_verified_physical_gauge=False`), and **absent SoilGrids/geology/land-cover/official river surveys**.

---

## 2. Complete Dataset Inventory

| Dataset | File / Location | Source | Format | Size (bytes) | Current Usage | Audit Status |
|---|---|---|---|---:|---|---|
| **Open-Meteo Weather DB** | `data/weather.db` | Open-Meteo Forecast API (NWP) | SQLite | `430,080` | `WeatherService`, automatic flood/landslide assessments | **INSUFFICIENT** (95h < 192h for API7d; >25h stale) |
| **Copernicus DEM GLO-30 Tiles (2)** | `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif`, `..._E080_00_DEM.tif` | ESA / Airbus (AWS Open Data) | GeoTIFF | `2,995,555` + `47,653,237` | Source tiles for Kalu Ganga mosaic | **VERIFIED** (source/integrity) |
| **Clipped Kalu Ganga DEM** | `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif`, `.asc`, `.asc.meta.json` | Derived from Copernicus DEM GLO-30 | GeoTIFF / ASCII | `19,879,048` / `43,025,640` / `415` | `SpatialTerrainProcessor` & `TerrainService` | **PARTIALLY VERIFIED** (DSM; unvalidated D8/TWI) |
| **Precomputed Terrain Summary** | `data/geo/dem/kalu_ganga_terrain_summary.json` | `TerrainService` (Priority-Flood + Horn) | JSON | `14,160` | Fast station terrain lookup | **PARTIALLY VERIFIED** |
| **HydroRIVERS v1.0 (Asia + Candidate)** | `data/geo/rivers/raw/HydroRIVERS_v10_as_shp.zip` → `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson` | WWF / HydroSHEDS (CC-BY 4.0) | ZIP/SHP → GeoJSON | `90,510,995` → `488,113` | `RiverWatershedService`, `/risk-map` candidate layer | **PARTIALLY VERIFIED** (~500m, unnamed, not official) |
| **HydroBASINS v1.c L08 (Asia + Candidate)** | `data/geo/watersheds/raw/hybas_as_lev08_v1c.zip` → `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson` | WWF / HydroSHEDS (CC-BY 4.0) | ZIP/SHP → GeoJSON | `34,308,015` → `115,441` | `RiverWatershedService`, `/risk-map` candidate layer | **PARTIALLY VERIFIED** (candidate basin, not official) |
| **Schematic Kalu Ganga AOI** | `data/geo/kalu_ganga_basin.geojson` | Internal schematic placeholder | GeoJSON | `2,954` | `/gis/study-area`, map AOI outline | **UNVERIFIED** (`is_verified_watershed=False`) |
| **Official Reference Thresholds** | `data/reference/official_thresholds.json` | NBRO / Irrigation Dept (Sri Lanka) | JSON | `3,995` | Informational NBRO threshold checks | **VERIFIED** (reference criteria only) |
| **Historical Rainfall & Disaster Archives** | `data/historical/` *(absent)* | CHIRPS / IMERG / ERA5 / DMC / NBRO | N/A | `0` | Reported missing in `/data/availability` | **UNAVAILABLE** |
| **Official Warning Bulletins** | `data/warnings/` *(absent)* | DMC / NBRO / Meteo / Irrigation | N/A | `0` | `/warnings` returns empty list | **UNAVAILABLE** |
| **SoilGrids / Geology / Land Cover** | *(not ingested)* | ISRIC / GSMB / ESA WorldCover | N/A | `0` | Reported missing in `LandslideRiskEngine` | **UNAVAILABLE** |

**Missing/Unused Files Note:** `OPEN_METEO_HISTORICAL_URL` in `backend/config.py` is unused; `backend/src/data/raw/` contains only `.gitkeep`; `data/historical/` and `data/warnings/` do not exist.

---

## 3. Weather Dataset Quality Assessment (`data/weather.db`)
- **Status:** **INSUFFICIENT** (for `api_7d_mm` and current real-time operation; **PARTIALLY VERIFIED** as a 95h Open-Meteo NWP archive).
- **Evidence Observed in `data/weather.db`:**
  - **Locations:** `9` approximate town/locality points (`KG-RAT`, `KG-ELL`, `KG-PUT`, `KG-MIL`, `KG-MAG`, `KG-KAL`, `KG-PEL`, `KG-KUR`, `KG-ELA`); `is_verified_physical_gauge=False`.
  - **Past/Current (`is_forecast=0`, `is_synthetic=0`):** `855` rows (`95` continuous hours × `9` stations) from `2026-11-23T00:00:00+05:30` to `2026-11-26T22:00:00+05:30`. `0` gaps, `0` missing precipitation/temperature values, `0` duplicates.
  - **Forecast (`is_forecast=1`, `is_synthetic=0`):** `225` rows (`25` hours × `9` stations) from `2026-11-26T23:00:00+05:30` to `2026-11-27T23:00:00+05:30`.
  - **Ranges & Units:** `precipitation_mm` `0.0–16.8 mm/h`; `temperature_2m_c` `22.8–33.0 °C`; `soil_moisture_0_to_1cm` `0.299–0.520 m³/m³`; `soil_moisture_9_to_27cm` `0.322–0.520 m³/m³`.
  - **Freshness:** Latest collection completed `2026-11-26T22:36:16.696740+05:30` (`>25 h` old as of `2026-11-27T23:37+05:30` → `STALE`; all `225` stored forecast hours have now elapsed).
- **Feature Computability:**
  - `1h`, `3h`, `6h`, `24h`, `72h` rainfall & soil moisture (`0–7cm`, `7–28cm` normalized vs nominal `0.45 m³/m³` porosity): **Computable** (model-estimated, not gauge-measured).
  - `api_7d_mm`: **Unavailable (`None`)** — requires `192 h` (7 prior 24h blocks); only `95 h` exist (`past_days=3` was used during Day 15 collection). Missing values are preserved as `None`, never zeroed.
  - `Next 24h forecast`: **0 future hours remaining** as of audit timestamp because collection has not re-run.

---

## 4. DEM and Terrain Quality Assessment (`data/geo/dem/`)
- **Status:** **PARTIALLY VERIFIED** (source Copernicus DEM GLO-30 verified; hydrological derivatives unvalidated).
- **Evidence:**
  - `kalu_ganga_copernicus_glo30_clipped.tif` / `.asc`: `2880 × 1980` (`5,702,400` pixels; `5,700,420` valid; `1,980` nodata=`-9999.0`), `EPSG:4326`, `0.00027778°` (~`30.8 m`), bounds `[79.9, 6.4, 80.7, 6.95]`, elevation `-9.875 m` to `2192.044 m` (EGM2008). All 9 reference locations fall inside valid coverage.
  - **Hydrological Conditioning:** Priority-Flood (`epsilon=1e-5 m`) reduced sinks from `389,660` (`6.84%`) to `2,309` boundary-outlet cells (`MAX_ACC=2,847,063` cells).
  - **Critical Limitation:** The 9 reference coordinates yield `1.0–29.0` cells flow accumulation even after conditioning because they are approximate town/hillside points (e.g., `KG-RAT` at `44.04 m`, `KG-MIL` at `115.77 m`), not surveyed river-thalweg gauges. Moreover, Copernicus GLO-30 is a **DSM** (canopy/building height bias), and D8 + Priority-Flood routing is **not** hydrologically validated against surveyed river channels.

---

## 5. River Network and Watershed Validation Assessment
- **Status:** **PARTIALLY VERIFIED** (HydroSHEDS candidate integrity & connectivity verified; **not** officially verified Sri Lankan government hydrography).
- **Evidence:**
  - `kalu_ganga_hydrorivers_candidate.geojson`: `403` connected `LineString` segments (`MAIN_RIV=41407423`, outlet `41407423` at `79.9562°E, 6.5854°N`, `UPLAND_SKM=2941.8 km²`, `0` unconnected segments). Derived from ~`500 m` SRTM/HydroSHEDS; lacks river names.
  - `kalu_ganga_hydrobasins_l08_candidate.geojson`: `9` connected sub-basins (`MAIN_BAS=4080049010`, outlet `4080049010`, `SUB_AREA=2,942.4 km²`, `UP_AREA=2,942.0 km²`).
  - **Gaps:** Geofabrik/Overpass OSM comparison failed (`502`/`0 bytes`); Sri Lanka Irrigation Dept & Survey Dept centrelines/watersheds are unavailable. `kalu_ganga_basin.geojson` retains `is_verified_watershed=False`.

---

## 6. Historical Flood and Landslide Data Assessment
- **Status:** **UNAVAILABLE** (`0` genuine flood events, `0` genuine landslide events).
- **Evidence:** `data/historical/` does not exist. Automated tests use explicitly labelled `synthetic_test_data` fixtures (`OpenMeteoCollector.generate_synthetic_test_snapshot`, `test_api_v1.py`, etc.) that are strictly blocked from real-world persistence and evaluation.
- **Consequence:** **Predictive performance of ClimateGuard AI on real Sri Lankan flood and landslide events CANNOT yet be meaningfully validated.**

---

## 7. Assessment-Engine Input Sufficiency

### A. Flood Risk Engine (`FloodRiskEngine`)
| Indicator | Dataset available? | Source verified? | Coverage | Missingness | Currently used? | Suitability |
|---|---|---|---|---|---|---|
| **Rainfall Intensity (`1h`, `3h`)** | Yes (Open-Meteo NWP) | Partially (NWP model, not gauge) | 9 points, 95h (`stale` >25h) | `0h` in window | Yes | Suitable with limitations (needs live refresh & gauge validation) |
| **Accumulated Rainfall (`24h`, `72h`, `api_7d`)** | Partial (`24h`/`72h` yes; `api_7d` no) | Partially (NWP model) | 9 points, 95h | `api_7d` 100% missing (`<192h`) | `24h`/`72h` yes; `api_7d` `None` | Insufficient for `api_7d` until 192h+ collected |
| **Elevation & Slope** | Yes (Copernicus GLO-30) | Source verified (DSM) | Full AOI (~30.8m) | `0` at 9 stations | Yes | Suitable with limitations (approximate station coords + DSM bias) |
| **Drainage (`flow_accumulation_cells`)** | Partial (D8 conditioned) | Unvalidated hydrology | Full AOI | `0` at 9 stations | **Excluded (Gated)** (`is_hydrology_validated=False`) | Gated out of flood composite scoring after scientific integrity remediation (2026-11-29) |
| **River Proximity** | Candidate only (HydroRIVERS ~500m) | Not official government data | 403 segments | `0` | Metadata only (`is_verified_river_geometry=False`) | Insufficient for official risk evidence |
| **Watershed Context** | Candidate only (HydroBASINS L08) | Not official government data | 9 sub-basins | `0` | Metadata only | Suitable as approximate AOI context only |
| **Historical Flood Evidence** | No | No | `0` events | 100% missing | `None` | **UNAVAILABLE** |

### B. Landslide Risk Engine (`LandslideRiskEngine`)
| Indicator | Dataset available? | Source verified? | Coverage | Missingness | Currently used? | Suitability |
|---|---|---|---|---|---|---|
| **Rainfall Intensity (`1h`, `3h`)** | Yes (Open-Meteo NWP) | Partially (NWP model) | 9 points, 95h (`stale`) | `0h` in window | Yes | Suitable with limitations |
| **Antecedent Wetness (`24h`, `72h`, `api_7d`, `soil_moisture_pct`)** | Partial (`api_7d` missing; `soil_moisture` NWP) | Partially (uncalibrated `0.45 m³/m³` porosity) | 9 points, 95h | `api_7d` 100% missing | Yes (`soil_moisture_pct` + `24h`/`72h`; **unvalidated `twi` excluded**) | Suitable with limitations |
| **Slope, Elevation, Aspect** | Yes (Copernicus GLO-30) | Source verified (DSM) | Full AOI (~30.8m) | `0` at 9 stations | Yes (`slope_degrees` + metadata) | Suitable with limitations (30m DSM smooths <15m road cuts; unvalidated TWI gated out) |
| **Soil & Geology** | No | No | `0%` | 100% missing | `None` | **UNAVAILABLE** |
| **Land Cover** | No | No | `0%` | 100% missing | `None` | **UNAVAILABLE** |
| **Historical Landslide Evidence** | No | No | `0` events | 100% missing | `None` | **UNAVAILABLE** |
| **NBRO Reference Thresholds** | Yes (`official_thresholds.json`) | Verified reference criteria | National/District | `0%` | Informational check only | **VERIFIED** (informational, not calibrated probability) |

**Missing-Data & Calibration Behavior:** Missing data never silently becomes `0.0` or low risk (missing weather returns `Insufficient Data`). Composite indices are explicitly uncalibrated (`UNVALIDATED_PROVISIONAL_WEIGHTS`) and never presented as probabilities.

---

## 8. Model Evaluation Readiness (`backend/src/models/evaluation.py`)
- **Software Correctness:** **Verified** (`129` backend pytest tests pass as of `2026-11-29` post-remediation, including anti-leakage splitters, `InsufficientEvaluationDataError` guards, `DataCatalog` provenance guards, and unvalidated D8/TWI scoring exclusion).
- **Scientific Validity & Predictive Performance:** **NOT READY**. Because `0` real historical flood/landslide events exist, **precision, recall, F1-score, ROC-AUC, confusion matrices, and probability calibration cannot be computed** on real-world Sri Lankan events. Passing automated software tests does **not** establish predictive accuracy.

---

### Post-QA Scientific Integrity Remediation Update (2026-11-29)
- Unvalidated D8 `flow_accumulation_cells` and `twi` are now gated out (`is_hydrology_validated=False`) of `FloodRiskEngine` and `LandslideRiskEngine` numerical indices while remaining visible as telemetry via `/api/v1/gis/terrain` (`CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING`).
- `DataCatalog` (`backend/src/data/data_catalog.py`) has been remediated: `irrigation-dept-gauge-stages` is classified `OFFICIAL_ADVISORY` (`REFERENCE_CRITERIA_ONLY`, `has_measured_observations=False`), `hdx-srilanka-admin-boundaries` is `planned` (`local_files_verified=False`), HydroSHEDS `HydroRIVERS v1.0` & `HydroBASINS v1.c L08` are registered as `CANDIDATE_UNVERIFIED`, and `list_available_measured_datasets()` returns `[]`.
- `data/weather.db` remains stale (`~61.9 h` past `2026-11-26T22:36:16+05:30` as of `2026-11-29T12:30+05:30`). See [scientific-integrity-remediation.md](file:///d:/ClimateGuard%20AI/docs/research/scientific-integrity-remediation.md).

---

## 9. External Dataset Requirements (Prioritized)

| Dataset | Source / Organization | Required Variables | Spatial Resolution | Temporal Resolution | Access Method | Priority |
|---|---|---|---|---|---|---|
| **Historical Disaster Event Records** | DMC (`DesInventar` / situation reports), NBRO, Irrigation Dept | Event date, location/GN/DSD, lat/lon, flood/landslide type, impact | Point / DSD | Event-based (10–20+ yrs) | Public reports (PDF/HTML) + formal agency request | **P0 (Critical)** |
| **In-Situ Rain & River Gauge Records** | Sri Lanka Dept of Meteorology & Dept of Irrigation | Observed hourly/daily rainfall (mm), river water level (m), minor/major flood dates | Point gauge stations + surveyed GPS | Hourly / Daily (10+ yrs) | Formal agency data request (`meteo.gov.lk`, `irrigation.gov.lk`) | **P0 (Critical)** |
| **Multi-Year Historical Rainfall** | CHIRPS v2.0 / NASA GPM IMERG / Open-Meteo ERA5 Archive | Daily/hourly precipitation (mm) | `0.05°` (~5 km) / `0.1°` (~11 km) | Daily / Hourly (20+ yrs) | Public download (UCSB CHIRPS / NASA Earthdata / Open-Meteo Archive) | **P1 (High)** |
| **Official River & Basin Boundaries** | Sri Lanka Irrigation Dept & Survey Dept | Surveyed river centrelines, official Kalu Ganga watershed polygon | 1:10,000 – 1:50,000 | Static | Formal agency request | **P1 (High)** |
| **Soil Properties & Geology** | ISRIC SoilGrids 250m & GSMB Sri Lanka | Clay/sand/silt %, porosity, depth to bedrock, lithology, fault lines | 250 m / 1:100,000 | Static | Public WCS/REST (SoilGrids); formal request (GSMB) | **P2 (Medium)** |
| **Land Cover / Land Use** | ESA WorldCover 10m | Land-cover classes (forest, tea/rubber, urban, bare slope) | 10 m | Annual (2020/2021) | Public download (ESA / AWS Open Data) | **P2 (Medium)** |

---

## 10. Final Decision & Prioritized Remediation Roadmap

- **A. Ready for continued research development?** **Yes — for data engineering, GIS integration, and prototype UI/API work**, provided all outputs remain explicitly labelled as unvalidated research estimates. **No** for operational deployment or predictive accuracy claims.
- **B. Sufficiently supported components:** FastAPI/Next.js software architecture, provenance/uncertainty reporting, Copernicus DEM GLO-30 elevation/slope/aspect base, HydroSHEDS candidate topology, NBRO reference threshold checks, and automated Open-Meteo ingestion pipeline (once scheduled/refreshed).
- **C. Components needing more data before further modeling:** `api_7d_mm` (needs 192h+ continuous weather history), `FloodRiskEngine` & `LandslideRiskEngine` calibration/weights, `ModelEvaluator` predictive metrics, soil/geology/land-cover indicators, and surveyed gauge/river geometry.
- **D. Datasets to acquire first:** (1) Refresh Open-Meteo with `CG_WEATHER_PAST_DAYS=8` (192h+) + enable scheduled collection; (2) Historical flood/landslide event records (DMC/NBRO/Irrigation Dept); (3) CHIRPS/IMERG/ERA5 multi-year historical rainfall; (4) Surveyed gauge coordinates + official Irrigation Dept river/basin shapefiles.
- **E. Minimum data requirements before predictive calibration & evaluation:**
  1. At least **50–100+ verified, dated, geolocated historical flood and landslide events** (plus verified non-event baseline days) across Kalu Ganga.
  2. **10+ years** of continuous daily/hourly historical rainfall (gauge + CHIRPS/IMERG/ERA5) aligned to `Asia/Colombo`.
  3. Surveyed physical gauge coordinates and verified SoilGrids/geology/land-cover layers for landslide susceptibility.
  4. Strict temporal + spatial holdout splits (`ModelEvaluator`) showing reproducible out-of-sample precision, recall, F1, and calibration without data leakage.

---

### Concise Verdict
ClimateGuard AI's current datasets are **not yet sufficient for a scientifically validated flood or landslide predictive model**, because **zero historical disaster events, zero physical gauge observations, and zero soil/geology/land-cover layers exist locally**, and the stored Open-Meteo series (`95 h`, `>25 h` stale) cannot yet compute `api_7d_mm`. However, the **software architecture, provenance tracking, Copernicus DEM GLO-30 mosaic, and HydroSHEDS candidate layers** make it **suitable with limitations** as a research-engineering foundation once historical event archives and multi-year rainfall/gauge datasets are ingested.
