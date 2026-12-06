# ClimateGuard AI: Scientific Integrity Remediation Report

**Remediation Date:** 2026-11-29  
**Milestone Scope:** Address critical scientific integrity findings from [research-documentation-qa-report.md](file:///d:/ClimateGuard%20AI/docs/research/research-documentation-qa-report.md) without changing provisional model weights arbitrarily, downloading new external datasets, fabricating data, or committing/pushing changes.

---

## 1. Changes Made

| Component | File | Summary of Change |
|---|---|---|
| **Flood Risk Engine** | [flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py) | Added explicit `is_hydrology_validated: bool = False` gate on `assess()` and `_compute_terrain_drainage_indicator()`; excludes unvalidated D8 `flow_accumulation_cells` from `provisional_composite_index`, logs `"flow_accumulation_cells (excluded: unvalidated hydrology)"` in `missing_features`, and surfaces `excluded_unvalidated_indicators` + explicit limitations while keeping `ProvisionalFloodWeights` unchanged. |
| **Landslide Risk Engine** | [landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py) | Added explicit `is_hydrology_validated: bool = False` gate on `assess()` and `_compute_antecedent_wetness_indicator()`; excludes unvalidated `twi` from wetness scoring, logs `"twi (excluded: unvalidated hydrology)"` in `missing_features`, and populates `excluded_unvalidated_indicators` while keeping `ProvisionalLandslideWeights` unchanged. |
| **Terrain Service** | [terrain_service.py](file:///d:/ClimateGuard%20AI/backend/src/gis/terrain_service.py) | Added explicit `hydrology_validated: False` flag on station and summary payloads (including cached loads from `kalu_ganga_terrain_summary.json`), keeping raw `flow_accumulation_cells` and `twi` inspectable as diagnostic telemetry under `CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING`. |
| **Assessment Service & Schemas** | [assessment_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py), [schemas.py](file:///d:/ClimateGuard%20AI/backend/src/api/schemas.py) | Server-enforced `is_hydrology_validated=False` across manual and automatic assessment flows; exposed `excluded_unvalidated_indicators` and `hydrology_validated` in API responses; updated `get_data_availability()` to include acquired `hydrosheds_candidate` files and missing in-situ gauges / official hydrography. |
| **Data Catalog** | [data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py) | Added `AcquisitionStatus`, `VerificationStatus`, `local_files_verified`, `has_measured_observations`, and `local_paths`; replaced `"VERIFIED"` default with `"UNVERIFIED"`; moved `irrigation-dept-gauge-stages` from `DataTier.MEASURED` to `DataTier.OFFICIAL_ADVISORY`; added planned `irrigation-dept-gauge-observations`; marked `hdx-srilanka-admin-boundaries` (`cod-ab-lka`) `planned`; registered HydroSHEDS candidate layers as `CANDIDATE_UNVERIFIED`; added anti-misclassification guards and disk file checks. |
| **Test Suites** | [test_data_catalog.py](file:///d:/ClimateGuard%20AI/backend/tests/test_data_catalog.py), [test_flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/tests/test_flood_risk_engine.py), [test_landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/tests/test_landslide_risk_engine.py), [test_geospatial_integration.py](file:///d:/ClimateGuard%20AI/backend/tests/test_geospatial_integration.py), [test_api_v1.py](file:///d:/ClimateGuard%20AI/backend/tests/test_api_v1.py) | Added unit/integration assertions verifying unvalidated D8/TWI gating, category-flip sensitivity, missing-value preservation, `DataCatalog` anti-misclassification guards, and honest API inventory responses (`129 passed in 7.54s`). |
| **Research Documentation** | [dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md), [data-validity-and-sufficiency-audit.md](file:///d:/ClimateGuard%20AI/docs/research/data-validity-and-sufficiency-audit.md), [research-documentation-qa-report.md](file:///d:/ClimateGuard%20AI/docs/research/research-documentation-qa-report.md) | Applied all verified Part 3 corrections (GLiM `PANGAEA.788537`, DesInventar HDX vs. live portal, ERA5 vs. ERA5-Land, CHIRPS v3.0, IMERG V07/V07B, WorldCover `N06E078`, GloFAS v4.0, SoilGrids WCS/`CC BY 4.0`) and synced QA/audit statuses. |

---

## 2. Terrain Indicator Investigation & Scoring Comparison (Part 1)

### A. Exact Algorithmic Contribution & Normalization Issues
1. **Flood Engine (`flow_accumulation_cells`):**
   - Previously, `FloodRiskEngine._compute_terrain_drainage_indicator` averaged `flow_accumulation_cells` via `min(1.0, max(0.0, log10(fa + 1.0) / 4.0))` equally with `elevation_m` and `slope_degrees` whenever `fa > 0`.
   - Over the clipped `2880 × 1980` 30 m Copernicus DEM, basin outlet accumulation reaches `MAX_ACC = 2,847,063` cells, yet `log10(fa + 1)/4` saturates at `1.0` around `9,999` cells and drops sharply to **`0.0753`** when a town coordinate falls 1 pixel outside a modeled D8 channel (`fa = 1.0`). Because the 9 reference locations are approximate town/hillside points (`is_verified_physical_gauge=False`, `fa = 1.0–29.0` cells), averaging `0.075–0.175` with high floodplain vulnerability (`0.87–0.94` from low elevation/slope) **artificially suppressed** the drainage sub-score by up to `-0.265`.
2. **Landslide Engine (`twi`):**
   - Previously, `LandslideRiskEngine._compute_antecedent_wetness_indicator` blended static topographic `twi / 15.0` (`4.261–8.195` → `0.284–0.546`) directly into time-varying `antecedent_rainfall_wetness` (`24h`, `72h`, `api_7d`, `soil_moisture_pct`) without a hydrological validation gate.
3. **Why `hydrologically_conditioned=True` Is Insufficient:**
   - `TerrainService` sets `hydrologically_conditioned=True` simply because Priority-Flood depression filling (`Barnes et al., 2014, eps=1e-5`) completed geometrically. Its explicit status remains `CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING` (`hydrology_validated=False`): D8 channel routing over a DSM (`Copernicus GLO-30`) has NOT been validated against surveyed Kalu Ganga river centrelines, gauge coordinates, or observed runoff.
4. **Missing Values (`None`):**
   - When `flow_accumulation_cells` or `twi` is `None`, neither engine ever coerces it to `0.0`; both remain `None` and appear in `missing_features` (`"flow_accumulation_cells"` / `"twi"`).

### B. Scoring Comparison Across All 9 Stations (`2026-11-26T22:00:00+05:30` Weather DB Snapshot)
Evaluated with unchanged `ProvisionalFloodWeights` and `ProvisionalLandslideWeights`, comparing prior unvalidated D8/TWI scoring (`is_hydrology_validated=True`) against the remediated gated baseline (`is_hydrology_validated=False`):

| Station | `elev (m)` / `slope (°)` | `fa` / `twi` | Flood Index & Category *(Old → Remediated)* | Landslide Index & Category *(Old → Remediated)* | Category Changed? |
|---|---|---|---|---|---|
| `KG-RAT` | `44.04` / `15.61` | `1.0` / `4.705` | `0.1380 (Low)` → `0.1613 (Low)` | `0.2888 (Moderate)` → `0.2991 (Moderate)` | No |
| `KG-ELL` | `58.71` / `14.84` | `1.0` / `4.758` | `0.1216 (Low)` → `0.1409 (Low)` | `0.2803 (Moderate)` → `0.2909 (Moderate)` | No |
| **`KG-PUT`** | `12.82` / `2.66` | `1.0` / `6.498` | **`0.2199 (Low)` → `0.2787 (Moderate)`** | `0.1836 (Low)` → `0.1875 (Low)` | **Yes (Flood: `Low → Moderate`)** |
| `KG-MIL` | `115.77` / `23.53` | `1.0` / `4.261` | `0.0710 (Low)` → `0.0654 (Low)` | `0.3615 (Moderate)` → `0.3740 (Moderate)` | No |
| `KG-MAG` | `45.83` / `17.44` | `4.0` / `5.974` | `0.1507 (Low)` → `0.1626 (Low)` | `0.3231 (Moderate)` → `0.3294 (Moderate)` | No |
| **`KG-KAL`** | `6.05` / `2.43` | `4.0` / `7.977` | **`0.2203 (Low)` → `0.2747 (Moderate)`** | `0.1845 (Low)` → `0.1781 (Low)` | **Yes (Flood: `Low → Moderate`)** |
| `KG-PEL` | `145.50` / `8.04` | `16.0` / `8.160` | `0.1369 (Low)` → `0.1363 (Low)` | `0.2369 (Low)` → `0.2288 (Low)` | No |
| `KG-KUR` | `29.18` / `8.04` | `7.0` / `7.333` | `0.1579 (Low)` → `0.1896 (Low)` | `0.2213 (Low)` → `0.2141 (Low)` | No |
| `KG-ELA` | `118.95` / `13.88` | `29.0` / `8.195` | `0.1247 (Low)` → `0.1087 (Low)` | `0.2917 (Moderate)` → `0.2827 (Moderate)` | No |

> **Key Scientific Result:** Excluding unvalidated `flow_accumulation_cells` changed the flood assessment category at **2 of 9 stations** (`KG-PUT` Putupaula and `KG-KAL` Kalutara South, crossing the `0.25` threshold from `Low` to `Moderate`) because approximate town coordinates caused unvalidated off-channel `fa` values (`1.0`–`4.0`) to artificially dilute legitimate low-elevation/flat-slope floodplain scores (`0.869–0.909`).

---

## 3. Data Catalogue Provenance Corrections (Part 2)

`DataCatalog` ([data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py)) now separates `DataTier`, `AcquisitionStatus` (`planned`, `registered`, `acquired`), `VerificationStatus` (`unverified`, `reference_criteria_only`, `candidate_unverified`, `source_verified`, `measured_verified`), `local_files_verified`, and `has_measured_observations`:

| Dataset ID | Tier *(Remediated)* | Acquisition Status | Verification Status | Verified Local Records | Notes |
|---|---|---|---|---:|---|
| `open-meteo-weather` | `remote_estimate` | `acquired` | `source_verified` | `1080` (`data/weather.db`) | Non-synthetic NWP model estimates (`855` past + `225` forecast); `has_measured_observations=False`. |
| `copernicus-dem-30m` | `remote_estimate` | `acquired` | `source_verified` | `1` (`.tif` verified) | Removed inaccurate `/ SRTM` label; D8/TWI marked unvalidated. |
| `hydrosheds-hydrorivers-v10` | `remote_estimate` | `acquired` | `candidate_unverified` | `403` (`GeoJSON`) | `is_official_government_data=False`; ~500 m model flowlines. |
| `hydrosheds-hydrobasins-l08` | `remote_estimate` | `acquired` | `candidate_unverified` | `9` (`GeoJSON`) | `is_official_government_data=False`; `MAIN_BAS=4080049010`. |
| `nbro-landslide-thresholds` | `official_advisory` | `acquired` | `reference_criteria_only` | `3` (`official_thresholds.json`) | Static informational criteria; `is_official_warning=False`. |
| `irrigation-dept-gauge-stages` | **`official_advisory`** *(was `measured`)* | `acquired` | `reference_criteria_only` | `6` (`official_thresholds.json`) | Reclassified cleanly: static threshold rules ONLY, zero observed sensor time-series. |
| `irrigation-dept-gauge-observations` | `measured` | **`planned`** | `unverified` | `0` (`[]`) | Planned physical gauge archive; `list_available_measured_datasets()` returns `[]`. |
| `hdx-srilanka-admin-boundaries` | `remote_estimate` | **`planned`** | `unverified` | `0` (`[]`) | External target (`cod-ab-lka`); zero files stored locally. |

---

## 4. Acquisition Plan Corrections Verified Against Authoritative Sources (Part 3)

| Topic | Verified Correction Applied in `dataset-acquisition-plan.md` | Authoritative Evidence / Unresolved Remainder |
|---|---|---|
| **1. GLiM DOI & Resolution** | Clarified `10.1594/PANGAEA.788537` holds only the **`0.5°` (~55 km) gridded version** (~2–3 cells over Kalu Ganga); added Universität Hamburg portal (`geo.uni-hamburg.de/.../glim.html`) & vector note (`LiMW_GIS 2015.gdb.zip`). | Confirmed via `pangaea.de` & `uni-hamburg.de` search metadata; direct `.gdb.zip` HTTP retrieval remains **[UNRESOLVED]**. |
| **2. DesInventar HDX vs. Live** | Separated **HDX static snapshot** (`Update Frequency: Never`, temporal ref `01 Oct 2015`) from **`desinventar.lk` / `desinventar.net` (`lka`)** (`1974–2020s`). | Live HTTPS health and raw `View Data` bulk CSV/XLS export vs. Statistics-only Excel export remain **[UNRESOLVED]** inside sandbox. |
| **3. ERA5 vs. ERA5-Land** | Distinguished **`ERA5` (`0.25°`, `Jan 1940–present`)** from **`ERA5-Land` (`0.1°`, `Jan 1950–present`)** and flagged depth-band mismatch (`0–7/7–28 cm` vs. forecast `0–1/1–3/3–9/9–27 cm`). | Confirmed via `open-meteo.com/en/docs/historical-weather-api` documentation. |
| **4. CHIRPS v2.0 -> v3.0** | Replaced sunsetting **CHIRPS v2.0** (production ends after Dec 2026) with **CHIRPS v3.0** (`data.chc.ucsb.edu/products/CHIRPS/v3.0/`, `1981–present`, `CC BY 4.0`). | Confirmed via UCSB CHC official repository & sunset advisories; direct directory HTTP probe **[UNRESOLVED]** in sandbox. |
| **5. NASA GPM IMERG V07/V07B** | Updated to **IMERG V07 / V07B (`Jan 1, 1998–present`)**, noting Final & Early/Late retroprocessing back to 1998. | Confirmed via `gpm.nasa.gov` V07/V07B release notes. |
| **6. ESA WorldCover Tile** | Replaced `N06E078 / N06E081` uncertainty with exact single `3° × 3°` tile **`ESA_WorldCover_10m_2021_v200_N06E078_Map.tif`** (`6°N–9°N, 78°E–81°E`). | Confirmed against `esa-worldcover.org` / NASA tile conventions and `KALU_GANGA_BBOX`. |
| **7. GloFAS Version** | Specified **GloFAS v4.0** (`cems-glofas-historical`, `0.05°`, `1979–present`, `CEMS-FLOODS datasets licence`). | Confirmed via Copernicus CEMS/CDS docs; Kalu Ganga grid-cell representation **[UNRESOLVED]**. |
| **8. URL Templates & SoilGrids** | Replaced `<prop>` URI template with valid WCS example (`maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCapabilities`), corrected license to **`CC BY 4.0`**, noted `rest.isric.org` 5 req/min outages + WebDAV/GEE fallbacks, and marked Section 3 manifest dates illustrative. | Confirmed via ISRIC documentation; direct HTTP `HEAD`/`GET` status across all 19 URLs **[UNRESOLVED]** due to sandbox isolation. |

---

## 5. Verification, Tests & API Check Results (Part 4)

- **Complete Backend Pytest Suite (`python -m pytest backend/tests -q`):** **`129 passed in 7.54s`** (`0` failed, `0` skipped — run after all final code edits).
  - Software tests confirm anti-misclassification, missing-data preservation, and indicator gating; **passing software tests does NOT constitute scientific or predictive validation on real Sri Lankan disaster events.**
- **FastAPI ASGI Endpoint Checks (2026-11-29):**
  - `GET /api/v1/data/availability` -> `200` (`5` locally available, `5` missing, `8` catalog entries; `0` false `measured` or local `cod-ab-lka` claims).
  - `GET /api/v1/gis/terrain` -> `200` (`dem_available=True`, `hydrologically_conditioned=True`, `hydrology_validated=False`, `CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING`).
  - `GET /api/v1/gis/rivers` -> `200` (`candidate_river_available=True`, `is_verified_river_geometry=False`, `river_provenance="hydrosheds_candidate"`, `feature_count=403`).
  - `GET /api/v1/gis/watershed` -> `200` (`candidate_watershed_available=True`, `watershed_boundary_verified=False`).
  - `POST /api/v1/assessments/flood/automatic` (`KG-PUT`) -> `200` (`risk_category="Moderate"`, `provisional_composite_index=0.2787`, `excluded_unvalidated_indicators=["distance_to_river_km (unverified river geometry)", "flow_accumulation_cells (unvalidated D8 hydrology)"]`, `is_official_warning=False`).
  - `POST /api/v1/assessments/landslide/automatic` (`KG-ELA`) -> `200` (`risk_category="Moderate"`, `provisional_composite_index=0.2827`, `excluded_unvalidated_indicators=["twi (unvalidated D8 hydrology)"]`, `is_official_warning=False`).

---

## 6. Remaining Research Limitations & DesInventar Readiness

### Remaining Scientific & Environmental Limitations
- **Zero historical flood/landslide events** locally (`data/historical/` absent) — predictive calibration and accuracy metrics remain uncomputed.
- **Zero observed physical rain-gauge or river-stage observations** locally; `data/weather.db` relies on NWP estimates, lacks `192 h` (`api_7d_mm=None`), and is **`~61.9 h` stale** (`2026-11-26T22:36:16+05:30`).
- **Missing environmental predictors:** ISRIC SoilGrids (needed to replace uniform `0.45 m³/m³` porosity and soil-depth band differences), ESA WorldCover (`N06E078`), GSMB lithology/faults, surveyed gauge GPS coordinates, and official Irrigation/Survey Dept hydrography.
- **Unresolved external network checks:** Direct HTTP/TLS verification of 19 URLs, live `desinventar.lk` raw-event export capability, direct GLiM `.gdb.zip` verification, GloFAS Kalu Ganga cell matching, and Geofabrik OSM comparison.

### DesInventar Investigation Readiness
**Yes — ready to proceed strictly to a scoped, live DesInventar feasibility investigation** (checking `desinventar.lk`, `desinventar.net` (`lka`), and HDX `SriLanka.zip` reachability, date coverage, Ratnapura/Kalutara DSD schemas, and raw individual-event export mechanics) prior to bulk ingestion or empirical modeling.
