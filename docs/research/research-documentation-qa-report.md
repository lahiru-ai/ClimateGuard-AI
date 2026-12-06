# ClimateGuard AI: Research Documentation Quality Assurance Report

**QA Review Date:** 2026-11-29  
**Scope:** Strict read-only quality assurance audit prior to DesInventar acquisition or further dataset integration.  
**Rules Enforced:** Zero changes to application code, existing datasets, model weights, or the three reviewed research documents; no large downloads; no DesInventar acquisition started; no git commits or pushes.

---

## 1. Documents Inspected

### Primary Research Documents Reviewed (in full)
1. [data-validity-and-sufficiency-audit.md](file:///d:/ClimateGuard%20AI/docs/research/data-validity-and-sufficiency-audit.md) (`140` lines; dated `2026-11-27`)
2. [dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md) (`349` lines; dated `2026-11-28`)
3. [candidate-river-watershed-report.md](file:///d:/ClimateGuard%20AI/docs/research/candidate-river-watershed-report.md) (`81` lines; dated `2026-11-27`)

### Project Source Files, Metadata & Verification Runs Cross-Checked
- [backend/config.py](file:///d:/ClimateGuard%20AI/backend/config.py)
- [backend/src/api/main.py](file:///d:/ClimateGuard%20AI/backend/src/api/main.py)
- [backend/src/data/data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py)
- [backend/src/features/feature_engineer.py](file:///d:/ClimateGuard%20AI/backend/src/features/feature_engineer.py)
- [backend/src/gis/river_watershed_service.py](file:///d:/ClimateGuard%20AI/backend/src/gis/river_watershed_service.py)
- [backend/src/models/flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py)
- [backend/src/models/landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py)
- [backend/src/services/assessment_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py)
- [backend/src/services/weather_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/weather_service.py)
- [data/geo/kalu_ganga_basin.geojson](file:///d:/ClimateGuard%20AI/data/geo/kalu_ganga_basin.geojson)
- [data/geo/dem/kalu_ganga_terrain_summary.json](file:///d:/ClimateGuard%20AI/data/geo/dem/kalu_ganga_terrain_summary.json) & [kalu_ganga_copernicus_glo30_clipped.asc.meta.json](file:///d:/ClimateGuard%20AI/data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json)
- [data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson](file:///d:/ClimateGuard%20AI/data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson) & [data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson](file:///d:/ClimateGuard%20AI/data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson)
- [data/reference/official_thresholds.json](file:///d:/ClimateGuard%20AI/data/reference/official_thresholds.json)
- `data/weather.db` (SQLite read-only inspection) & `python -m pytest backend/tests -q` (`126 passed in 4.56s` re-verified on `2026-11-29`)
- Session conversation transcript (`transcript.jsonl` / `transcript_full.jsonl` steps `746–804`)

---

## 2. Document Integrity Findings

| Document | Finding | Severity | Location | Details |
|---|---|---|---|---|
| `candidate-river-watershed-report.md` | **Minor Markdown formatting defect** | Low | [candidate-river-watershed-report.md](file:///d:/ClimateGuard%20AI/docs/research/candidate-river-watershed-report.md#L75-L76) | Missing blank line and `---` section separator between bullet line 75 (`- **Risk Engine:** ...`) and heading line 76 (`## 5. End-to-End Verification Results (2026-11-27)`). Some Markdown linters/parsers expect a blank line before ATX headings. |
| `dataset-acquisition-plan.md` | **Placeholder URL template & sample date ambiguity** | Medium | [dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L190), [L284-L306](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L284-L306) | Line 190 includes `<prop>` URI template (`https://maps.isric.org/mapserv?map=/map/<prop>.map`). Section 3's example manifest uses `temporal_coverage_end: "2025-12-31T00:00:00+05:30"` and `retrieved_at: "2026-11-28T10:00:00+05:30"` without labelling `"2025-12-31"` as synthetic template placeholder text. |
| `dataset-acquisition-plan.md` | **Domain vs. source count mismatch** | Low | [dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L20-L246), [L340-L349](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L340-L349) | Organizes 16 numbered source profiles across 5 lettered sections (`A`–`E`), whereas Section 5 ("First Three Datasets") bundles ~5–6 distinct sources into 3 steps. |
| `data-validity-and-sufficiency-audit.md` | **No broken Markdown or missing sections** | Pass | [data-validity-and-sufficiency-audit.md](file:///d:/ClimateGuard%20AI/docs/research/data-validity-and-sufficiency-audit.md#L1-L140) | All 10 numbered sections, all Markdown tables, and the final verdict are structurally intact and match repo file paths (`OPEN_METEO_HISTORICAL_URL` unused in `backend/config.py:196`, `backend/src/data/raw/.gitkeep` only, `data/historical/` and `data/warnings/` absent). |
| `data-validity-and-sufficiency-audit.md` | **Ephemeral vs. persisted terrain stats** | Low | [data-validity-and-sufficiency-audit.md](file:///d:/ClimateGuard%20AI/docs/research/data-validity-and-sufficiency-audit.md#L53) | Priority-Flood sink counts (`389,660 -> 2,309` boundary cells; `MAX_ACC=2,847,063`) match earlier script run logs, not fields saved inside `kalu_ganga_terrain_summary.json` (which stores station values and status flags). |

---

## 3. Broken or Inaccessible Source URLs

> **Verification Constraint Note:** Terminal commands run inside a network-isolated sandbox (direct outbound HTTP/DNS probes fail locally). External URL evidence below comes from live `search_web` index queries run on `2026-11-29` plus verified local downloads already in `data/`. Because direct HTTP `HEAD`/`GET` checks could not execute inside the sandbox, URLs without local downloaded artifacts are classified **`PARTIALLY VERIFIED`** (confirmed indexed/active in search) or **`INACCESSIBLE`** to direct HTTP probing due to sandbox restrictions — **never** classified as nonexistent solely due to access failure.

| URL | Intended Dataset / Role | Verification Result & Evidence | Classification |
|---|---|---|---|
| `https://www.desinventar.lk/` | Sri Lanka DesInventar portal (DMC/UNDP) | Indexed and referenced in live search; tracks `1974–2020s` down to DSD level; Statistics tab supports Excel export (`"get it as Excel"`), whereas raw event-card bulk export is unconfirmed; direct HTTPS/SSL reachability unprobed from sandbox. | **PARTIALLY VERIFIED** *(live HTTPS/export flow INACCESSIBLE in sandbox)* |
| `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka` | HDX Sri Lanka DesInventar bulk files (`DI_report-SriLanka.xls`, `SriLanka.zip`) | Indexed on HDX (`UNDRR` / `DMC Sri Lanka`, includes `SriLanka.zip`, CC BY 4.0 platform default). **Important conflict:** HDX metadata lists `Update Frequency: Never` and temporal reference `01 Oct 2015`, NOT `1974–present`. Direct file download headers unprobed in sandbox. | **PARTIALLY VERIFIED** *(scope claim contradicted by metadata)* |
| `https://www.desinventar.net/` | Global DesInventar mirror / download repository (`lka`) | Indexed and referenced in search (`desinventar.net`, country code `lka`). Exact current `.zip`/DB archive links and direct HTTP status unprobed in sandbox. | **PARTIALLY VERIFIED** *(direct HTTP INACCESSIBLE in sandbox)* |
| `https://gpm.nasa.gov/landslides/data.html` | NASA COOLR & Global Landslide Catalog (GLC) | Confirmed in search as primary gateway for NASA COOLR/GLC (`CSV`, `.shp`, `.gdb`, CC0 / NASA Open Data). Direct HTTP response unprobed in sandbox. | **PARTIALLY VERIFIED** |
| `https://floodobservatory.colorado.edu/` | Dartmouth Flood Observatory (DFO) Active Archive | Confirmed active host for Global Active Archive of Large Flood Events (`1985–present` / `2021` snapshot). Exact archive URLs unprobed by direct HTTP. | **PARTIALLY VERIFIED** |
| `https://global-flood-database.cloudtostreet.ai/` | Cloud to Street Global Flood Database (MODIS 250m) | Confirmed indexed for GFD (`2000–2018`, CC BY-NC 4.0). Direct TLS/HTTP status unprobed in sandbox. | **PARTIALLY VERIFIED** |
| `https://www.nbro.gov.lk/` | NBRO Sri Lanka landslide agency / Landslide Risk Portal | Indexed in live search and referenced in `official_thresholds.json` & `data_catalog.py`. No public bulk historical landslide inventory download found; direct HTTP unprobed. | **PARTIALLY VERIFIED** *(public site; bulk history restricted)* |
| `https://www.dmc.gov.lk/` | DMC Sri Lanka website & situation reports | Indexed (appears as both `http://www.dmc.gov.lk/` and `https://www.dmc.gov.lk`). SSL/TLS consistency and historical archive depth unprobed directly. | **PARTIALLY VERIFIED** |
| `https://www.chc.ucsb.edu/data/chirps` | UCSB CHIRPS v2.0 landing page | Indexed in search; CHC repo also hosts `data.chc.ucsb.edu/products/CHIRPS/` (GeoTIFF/COG/NetCDF, CC BY 4.0). CHIRPS v2.0 ends after Dec 2026 (replaced by CHIRPS v3). | **PARTIALLY VERIFIED** *(v2.0 deprecation noted)* |
| `https://open-meteo.com/en/docs/historical-weather-api` | Open-Meteo Historical Weather API docs | Confirmed in search: documents ERA5 (`1940+`, `0.25°`), ERA5-Land (`1950+`, `0.1°`), CC BY 4.0. | **PARTIALLY VERIFIED** |
| `https://archive-api.open-meteo.com/v1/archive` | Open-Meteo Archive JSON API base URL | Indexed and matches `backend/config.py:196` (`OPEN_METEO_HISTORICAL_URL`). Note: bare URL without query params returns HTTP 400 validation JSON rather than HTML landing page; not yet fetched in repo. | **PARTIALLY VERIFIED** *(unused in repo)* |
| `https://api.open-meteo.com/v1/forecast` | Open-Meteo Live Forecast JSON API | **Proven operational** in existing project ingestion (`data/weather.db` contains 855 past/current + 225 forecast rows from Open-Meteo NWP; CC BY 4.0). | **VERIFIED** *(via persisted ingestion & search)* |
| `https://gpm.nasa.gov/data/imerg` | NASA GPM IMERG portal | Confirmed indexed (`0.1°`, Early/Late/Final; V07/V07B spans `Jan 1998–present`). Direct HTTP unprobed in sandbox. | **PARTIALLY VERIFIED** |
| `https://urs.earthdata.nasa.gov` | NASA Earthdata Login (auth for GES DISC / IMERG) | Confirmed in search as central EOSDIS free-registration SSO endpoint required for NASA GES DISC IMERG downloads. Direct HTTP unprobed in sandbox. | **PARTIALLY VERIFIED** |
| `https://www.meteo.gov.lk/` | Department of Meteorology Sri Lanka | Indexed in search; public forecasts open, granular historical gauge records require formal request / service charges. | **PARTIALLY VERIFIED** |
| `https://www.irrigation.gov.lk/` | Department of Irrigation Sri Lanka (Hydrology / GIS) | Indexed in search; hosts public dashboards & basin maps, while raw multi-year gauge archives require institutional request. | **PARTIALLY VERIFIED** |
| `https://cds.climate.copernicus.eu/` | Copernicus Climate Data Store (`cems-glofas-historical`) | Confirmed in search (`cems-glofas-historical`, `1979–present`, `CEMS-FLOODS datasets licence`, registration + `cdsapi` key required). Direct HTTP unprobed in sandbox. | **PARTIALLY VERIFIED** |
| `https://soilgrids.org/` & `https://maps.isric.org/` | ISRIC SoilGrids 250m v2.0 & MapServer WCS | Both confirmed active in search (`CC BY 4.0`). Complementary `rest.isric.org` beta API faces 5 req/min limits and outages; WebDAV (`files.isric.org`) & GEE exist as fallbacks. | **PARTIALLY VERIFIED** |
| `https://maps.isric.org/mapserv?map=/map/<prop>.map` | SoilGrids WCS URI pattern | **Malformed as a clickable URL** due to `<prop>` placeholder; valid only as an endpoint pattern once `<prop>` (e.g., `clay`) and `SERVICE=WCS&VERSION=2.0.0&REQUEST=...` parameters are substituted. | **PARTIALLY VERIFIED** *(URI template only)* |
| `https://esa-worldcover.org/` | ESA WorldCover 10m v200 portal | Confirmed active in search (also AWS S3 `s3://esa-worldcover/`, Zenodo, GEE; `CC BY 4.0`). | **PARTIALLY VERIFIED** |
| `https://doi.pangaea.de/10.1594/PANGAEA.788537` | Intended for GLiM v1.0/v1.1 vector lithology | **Dataset mismatch:** DOI `10.1594/PANGAEA.788537` resolves to the **`0.5°` gridded GLiM v1.0 zip**, NOT the original high-resolution polygon `.gdb`/`.shp` release (which lives on University of Hamburg / CCGM repositories). Also prefer canonical `https://doi.org/10.1594/PANGAEA.788537`. | **PARTIALLY VERIFIED** *(wrong resolution target)* |
| `https://www.gsmb.gov.lk/` | Geological Survey and Mines Bureau (Sri Lanka) | Confirmed active institutional site in search (`1:100,000` & `1:50,000` geology sheets via Cartography/Library request, not open bulk download). | **PARTIALLY VERIFIED** |
| `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip` | HydroRIVERS v1.0 Asia Shapefile | Already downloaded (`90,510,995` bytes), passed `testzip` (`BAD_FILE: None`), extracted (`1,428,959` features; `403` in `MAIN_RIV=41407423`). | **VERIFIED** *(local file & TechDoc)* |
| `https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip` | HydroBASINS v1.c Level 08 Asia Shapefile | Already downloaded (`34,308,015` bytes), passed `testzip` (`BAD_FILE: None`), extracted (`28,907` features; `9` in `MAIN_BAS=4080049010`). | **VERIFIED** *(local file & TechDoc)* |
| Geofabrik (`sri-lanka-latest-free.gpkg.zip` / `.shp.zip`) | Sri Lanka OSM river network comparison | Previously stalled at `0` bytes / timed out; listed as `FAILED / STALLED` in `candidate-river-watershed-report.md`. Direct retry unrun in this read-only QA. | **UNVERIFIED / INACCESSIBLE** *(previous failure; unretried here)* |

---

## 4. Incorrect or Unsupported Claims

1. **GLiM DOI vs. Format/Resolution Mismatch ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L209-L215)):**
   - **Claimed:** `https://doi.pangaea.de/10.1594/PANGAEA.788537` supplies `File Geodatabase (.gdb), Shapefile, or derived GeoTIFF` at polygon compilation scale (`~1:3,750,000`).
   - **Verified Reality:** `10.1594/PANGAEA.788537` specifically distributes **"Global Lithological Map Database v1.0 (gridded to 0.5° spatial resolution)"** (~55 km grid). Over `KALU_GANGA_BBOX` (`0.80° × 0.55°`), a `0.5°` grid contains only ~2–3 cells and is unusable for catchment landslide susceptibility. High-resolution GLiM vector polygons (`.gdb`) come from University of Hamburg / CCGM companion archives, not `PANGAEA.788537`.
2. **HDX DesInventar Bulk Coverage Claim ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L27-L34), [L343](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L343)):**
   - **Claimed:** Both `desinventar.lk` and HDX (`DI_report-SriLanka.xls` / `SriLanka.zip`) provide `1974–present` disaster history directly downloadable for Phase 1.
   - **Verified Reality:** Live search metadata for `data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka` shows **`Update Frequency: Never`** and temporal metadata **`01 October 2015`**. If the HDX static dump stopped around 2015, it misses the major May 2016 and May 2017 Kalu Ganga flood/landslide disasters and the 2018–2026 decade. Meanwhile, `desinventar.lk` tracks into `2022–2025/2026`, but its DesConsultar export (`"get it as Excel"`) natively targets aggregated Statistics tables rather than guaranteed bulk CSV export of all raw individual event records (`View Data` tab).
3. **CHIRPS v2.0 Operational Longevity Omission ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L85-L97), [L344](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L344)):**
   - **Claimed:** Recommends `CHIRPS v2.0` (`1981–present`) as a primary Phase-1 multi-decade precipitation archive.
   - **Verified Reality:** Previous session search output (`transcript_full.jsonl` Step 775) and current `search_web` checks confirm **CHIRPS v2.0 production ends after December 2026**, superseded by **CHIRPS v3** (`data.chc.ucsb.edu/products/CHIRPS/`, CC BY 4.0, expanded gauge network and gauge-undercatch correction). Selecting v2.0 in November 2026 creates an immediate dead-end dependency.
4. **Open-Meteo ERA5-Land Start Year Conflation ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L100-L109)):**
   - **Claimed:** Temporal coverage is `1940–present` paired with `0.1° (~9–11 km) ERA5-Land / 0.25° ERA5`.
   - **Verified Reality:** `ERA5` (`0.25°`) begins **January 1940**, whereas **`ERA5-Land` (`0.1°`) begins January 1950** (`1950–present`). Requests targeting `1940–1949` rely exclusively on coarser `0.25°` ERA5 (`soil_moisture_0_to_7cm` / `land` improvements start 1950).
5. **NASA GPM IMERG Start Year & Version Omission ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L114-L124)):**
   - **Claimed:** `2000–present` without specifying release version.
   - **Verified Reality:** Current operational **IMERG V07 / V07B** spans **January 1998–present** (combining TRMM and GPM eras; legacy V06 is superseded by V07/V07B).
6. **ESA WorldCover Tile Index Uncertainty ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L201)):**
   - **Claimed:** `Kalu Ganga falls in tile N06E078 / N06E081—verify tile index`.
   - **Verified Reality:** ESA WorldCover tiles follow `3° × 3°` SW-corner indexing. `N06E078` covers `6°N–9°N, 78°E–81°E`, which spans **100%** of `KALU_GANGA_BBOX = (79.90, 6.40, 80.70, 6.95)`. Tile `N06E081` (`81°E–84°E`) lies completely east of Kalu Ganga and is unnecessary.
7. **Copernicus GloFAS Version Ambiguity ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L164-L174)):**
   - **Claimed:** `0.05° (~5 km)` resolution (`1979–present`) under `Copernicus CEMS / CDS Open License` without specifying GloFAS version.
   - **Verified Reality:** `0.05°` applies specifically to **GloFAS v4.0** (earlier v3.1 was `0.1°`), and the CDS dataset (`cems-glofas-historical`) is governed by the `CEMS-FLOODS datasets licence`.
8. **ISRIC SoilGrids License & REST Stability Nuance ([dataset-acquisition-plan.md](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-plan.md#L184-L191)):**
   - **Claimed:** License cited as `CC BY 4.0 / ODbL` and assumes smooth WCS/GeoTIFF extraction.
   - **Verified Reality:** ISRIC SoilGrids v2.0 maps are explicitly **CC BY 4.0** (ODbL pertains to third-party/OSM stacks, not SoilGrids v2.0). Also, ISRIC's REST API has strict `5 calls/min` rate limits and intermittent downtime, making WCS (`maps.isric.org`), WebDAV (`files.isric.org`), or Google Earth Engine more reliable.

---

## 5. Numerical Inconsistencies & Cross-Check Results

### Direct Verification Against Repo Files, SQLite & Code (2026-11-29)

| Claim / Metric | Reported Value in Docs | Observed Value in Project (`2026-11-29`) | Match? |
|---|---|---|---|
| Copernicus DEM clipped dimensions & stats | `2880 × 1980`, `5,702,400` total, `5,700,420` valid, `1,980` nodata (`-9999.0`), `-9.875 m` to `2192.044 m` | Exact match in `kalu_ganga_terrain_summary.json` (`mean_elevation_m = 320.721 m`, `cell_size = 0.0002777777777777778°`) | **Exact Match** |
| File sizes across `data/` | `weather.db = 430,080`, DEM tiles `2,995,555` + `47,653,237`, clipped `.tif = 19,879,048`, `.asc = 43,025,640`, summary `.json = 14,160`, rivers ZIP `90,510,995` → GeoJSON `488,113`, watershed ZIP `34,308,015` → GeoJSON `115,441`, schematic basin `2,954`, thresholds `3,995` | All 11 file groups verified byte-for-byte on disk via Python `os.stat()` | **Exact Match** |
| `weather.db` row counts & bounds | `855` past/current (`95h × 9`), `225` forecast (`25h × 9`), `0` synthetic, `2026-11-23T00:00` to `2026-11-26T22:00` (+ forecast to `2026-11-27T23:00`), `collection_runs` latest `2026-11-26T22:36:16.696740+05:30` | Exact match in SQLite query (`OBS: [(0, 0, 855, 9, ...), (1, 0, 225, 9, ...)]`) | **Exact Match** |
| Weather staleness age | Audit (`2026-11-27T23:37+05:30`) reported **`>25 h` old** | Time elapsed naturally: as of `2026-11-29T12:30+05:30`, `weather.db` is **`~61.9 h` (>2.5 days)** past latest collection (`62.5 h` past last observation) | **Consistent with Audit Date** *(now >2.5 days stale)* |
| `api_7d_mm` window math | Audit states requires `192 h` (`7` prior `24h` blocks); only `95 h` stored | Verified in `feature_engineer.py:47-65`: sums `day=1..7` ending `target_time - 24h*day`, spanning `192 h` nominal (`>=186 h` with `25%` missingness tolerance); `95 h` guarantees `None` | **Exact Match** |
| HydroRIVERS & HydroBASINS candidate stats | `403` segments (`MAIN_RIV=41407423`, outlet `41407423`, `0` unconnected); `9` sub-basins (`MAIN_BAS=4080049010`, `2,942.4 km²`) | Verified in both GeoJSON metadata (`rivers`, `watersheds`) and `RiverWatershedService` output | **Exact Match** |
| Candidate `EPSG:32644` river distances (9 stations) | `KG-RAT=549.8`, `KG-ELL=521.1`, `KG-PUT=130.3`, `KG-MIL=1174.4`, `KG-MAG=977.2`, `KG-KAL=349.2`, `KG-PEL=783.1`, `KG-KUR=0.0`, `KG-ELA=1022.7` | Verified all 9 values to 0.1 m precision via `RiverWatershedService.get_river_network_summary()` | **Exact Match** |
| Backend test suite | `126 passed` | Re-executed `python -m pytest backend/tests -q`: **`126 passed in 4.56s`** (0 failed, 0 skipped) | **Exact Match** |
| **Inconsistency:** Audit vs. Plan acquisition priority | Audit Section 9 marks **In-Situ Rain & River Gauges** as **`P0 (Critical)`** and **SoilGrids/WorldCover** as **`P2 (Medium)`** | Plan Section 5 drops gauges from Phase 1 and promotes **ESA WorldCover / ISRIC SoilGrids (`P2`)** into the "First Three Datasets" alongside DesInventar + ERA5/CHIRPS without noting the calibration impact of lacking physical gauges | **Priority Drift** |
| **Codebase Audit Note:** `DataCatalog` vs. `data/` | Audit states no gauge observations exist and HydroSHEDS rivers/watersheds are unverified candidate layers | In [data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py#L111-L137), `irrigation-dept-gauge-stages` carries `DataTier.MEASURED` (`validation_status="VERIFIED"` default) even though only static stage reference definitions exist (zero time-series); `cod-ab-lka` is registered though not downloaded; `HydroRIVERS`/`HydroBASINS` are missing from `_register_default_datasets()` | **Minor Code/Catalog Drift** |

---

## 6. Scientific Suitability Issues

1. **Unvalidated D8 Flow Accumulation & TWI Currently Contaminate Composite Risk Scores (Critical Code-to-Doc Gap):**
   - `FloodRiskEngine._compute_terrain_drainage_indicator` ([flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py#L284-L298)) correctly blocks `distance_to_river_km` when `is_verified_river_geometry=False`, **but** still incorporates `flow_accumulation_cells` (`log10(acc+1)/4`) into `provisional_composite_index` whenever `fv.flow_accumulation_cells > 0`. Similarly, `LandslideRiskEngine._compute_antecedent_wetness_indicator` ([landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py#L306-L309)) includes `fv.twi / 15.0` whenever `fv.twi` is present.
   - Because `AssessmentService._resolve_automatic_features` ([assessment_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py#L229-L231)) populates both `flow_accumulation_cells` and `twi` from `TerrainService` whenever `hydrologically_conditioned=True`, **unvalidated D8 routing derivatives currently alter numerical prototype risk scores**. Because the 9 reference locations are approximate town/hillside coordinates (`flow_accumulation_cells = 1.0–29.0`), this under-represents riverine floodplain drainage at floodplain towns like Ratnapura (`KG-RAT: 1.0 cell`) and Putupaula (`KG-PUT: 1.0 cell`).
   - `data-validity-and-sufficiency-audit.md` lists them as "Currently used? Yes" in Section 7 tables, but does not flag that **gating unvalidated D8/TWI out of `provisional_composite_index`** (just like candidate river distance) is advisable until hydrological validation is completed.
2. **DesInventar Spatial Granularity vs. 30 m Landslide Modeling:**
   - `dataset-acquisition-plan.md` notes DSD-level geolocation uncertainty in DesInventar, **but** understates how severe this is for **landslide** modeling: a Sri Lankan Divisional Secretariat Division (DSD) spans tens to hundreds of km², whereas shallow cut-slope landslides depend on local `30 m` DEM slope/aspect and `10 m` land cover. DesInventar DSD-level flood counts can support **district/DSD-level flood incidence validation**, but **DSD-centroid DesInventar points alone cannot scientifically train or validate 30 m point-level landslide susceptibility** without NBRO / NASA COOLR point-coordinated landslide scars.
3. **Soil Moisture Depth Mismatch & Fixed `0.45 m³/m³` Porosity Normalization:**
   - `data/weather.db` stores GFS/ICON/ECMWF Forecast depth bands (`0–1`, `1–3`, `3–9`, `9–27 cm`), whereas `data/weather.db` observed max reached **`0.520 m³/m³`** (verified in audit Section 3), exceeding `WeatherService`'s nominal uniform `0.45 m³/m³` porosity denominator (`>100%` saturation). Meanwhile, Open-Meteo Historical Archive (ERA5-Land) uses **`0–7 cm` and `7–28 cm`** soil moisture depths (`dataset-acquisition-plan.md` line 101). Mixing these depth bands or normalizing against uncalibrated uniform `0.45` across distinct Ratnapura/Kalutara soils without ISRIC SoilGrids calibration introduces systematic bias between historical archive training and live forecast inference.
4. **Replacing In-Situ Gauges With NWP/Satellite Grid Means:**
   - Planning calibration on Open-Meteo ERA5 (`~9–25 km`) + CHIRPS (`~5 km`) against approximate town coordinates (`KG-RAT`..`KG-ELA`) avoids institutional delays in Phase 1, **but** gridded satellite/reanalysis products frequently underestimate localized orographic extreme rainfall in upper Kalu Ganga (Ratnapura/Pelmadulla/Elapatha) and provide **zero** observed river water-level stage (`m`). The docs should explicitly warn that any model calibrated solely on gridded rainfall + DesInventar dates without Irrigation Dept stage/Met Dept gauge checks remains an **uncalibrated regional susceptibility proxy**, not an operational flood stage forecaster.

---

## 7. Incomplete Research Caused by Connection Failures

Inspection of `transcript_full.jsonl` (Steps `746–804`) reveals **two categories** of research incompleteness:
1. **LLM Stream Drops (`wsasend` / `TLS handshake timeout`):** During the `Dataset Acquisition Planning` session (`2026-11-28T19:37–19:57+05:30`), repeated API socket resets occurred (`Steps 768–769`, `778–784`, `787–788`, `793`, `796–803` — 20 retry error events total). Although all **6** `search_web` tool calls that were invoked (`Steps 770`, `785`) did execute and return AI-summarized overviews (`Steps 773–777`, `786`), **no follow-up targeted URL verification, direct HTTP checks, HDX resource inspection, GLiM vector-link lookup, or CHIRPS v3 investigation occurred afterward** — instead, Step `789` generated the entire 16-source acquisition plan in a single write using broad summaries plus unverified priors.
2. **Prior Acquisition Network Failures (`candidate-river-watershed-report.md`):** Overpass API (`502 Bad Gateway`) and Geofabrik Sri Lanka OSM (`0 bytes` stalled download) failed earlier and remain unverified.

| Research task | Attempted | Evidence obtained | Completion status |
|---|---|---|---|
| **DesInventar Sri Lanka (`desinventar.lk`, HDX, `desinventar.net`)** | Broad query in Step 770 + targeted QA queries on `2026-11-29` | Indexed URLs found (`desinventar.lk`, HDX `disaster-loss-and-damage-dataset-for-sri-lanka`, `desinventar.net` `lka`). **Gap discovered:** HDX archive is static (`Update: Never`, `2015-10-01`), contradicting `1974–present`; live portal `desinventar.lk` spans `1974–2020s`, but raw bulk event export vs. Statistics-only Excel export and live SSL/HTTP status remain unverified in sandbox. | **Incomplete** *(needs live portal/HTTP check)* |
| **NBRO / DMC / Meteo / Irrigation / GSMB official portals** | Broad Step 770 & Step 785 search queries + QA site query | Institutional homepages and data-request governance confirmed; public bulk historical event/gauge downloads absent. Direct HTTP status and agency contact emails/forms not tested. | **Partially Complete** *(no bulk public downloads found; direct HTTP untested)* |
| **NASA COOLR / GLC & DFO / Global Flood Database** | Single combined query in Step 770 + QA queries | Gateways (`gpm.nasa.gov/landslides/data.html`, `floodobservatory.colorado.edu`, `global-flood-database.cloudtostreet.ai`), formats, licenses (`CC0`, `CC BY 4.0`, `CC BY-NC 4.0`), and general spans verified. **Gap:** Kalu Ganga Sri Lanka event counts inside COOLR/DFO not yet queried. | **Partially Complete** *(Sri Lanka Kalu Ganga coverage uncounted)* |
| **CHIRPS v2.0 vs. v3 & GPM IMERG & Open-Meteo ERA5** | Single combined query in Step 770 + 2 QA queries | **Gaps fixed in QA:** Discovered CHIRPS v2.0 production ends Dec 2026 (`CHIRPS v3` active), ERA5-Land (`0.1°`) starts `1950` (not `1940`), and IMERG V07B starts `Jan 1998` (not `2000`). Direct download URLs & checksums not yet inspected. | **Partially Complete** *(plan text stale on versions/dates)* |
| **SoilGrids 250m v2.0, ESA WorldCover, GLiM** | Single combined query in Step 770 + 2 QA queries | **Gaps fixed in QA:** Confirmed `N06E078` covers 100% of Kalu Ganga (`N06E081` unneeded), SoilGrids v2.0 license is `CC BY 4.0` (not ODbL) with REST outages/WCS fallback, and **`PANGAEA.788537` is `0.5°` gridded GLiM** (vector `.gdb` link still unresolved). | **Incomplete** *(true GLiM polygon URL still missing)* |
| **Copernicus GloFAS river discharge** | Combined Step 770 query + QA query | Confirmed `cems-glofas-historical` (`GloFAS v4.0` = `0.05°`, `1979–present`, `CEMS-FLOODS` license) on CDS. Not yet queried whether any GloFAS grid cells represent Kalu Ganga meaningfully (~`2,942 km²`). | **Partially Complete** |
| **Geofabrik / OSM Sri Lanka river comparison** | Earlier download (`fetch_osm_rivers.py` / Overpass) | Overpass `502`, Geofabrik stalled at `0 bytes`; HydroRIVERS v1.0 & HydroBASINS v1.c L08 succeeded and verified locally. | **Incomplete** *(OSM cross-check deferred)* |
| **Direct HTTP / TLS verification of 19 external URLs** | Not run in `dataset-acquisition-plan.md`; blocked by network sandbox during QA | Search-engine presence confirmed for active domains, but live HTTP status codes, redirects, TLS certificates, and robots/auth gates remain unverified by direct HTTP client. | **Incomplete / Blocked by Sandbox** |

---

## 8. Corrections Recommended Before Acquisition Begins

1. **Fix `dataset-acquisition-plan.md` Source Profiles (Mandatory before execution):**
   - **DesInventar (`Section A.1` & `Section 5`):** Separate **HDX static archive (`2015`-era snapshot, `Update Frequency: Never`)** from the **live `desinventar.lk` / `desinventar.net` (`lka`) DesConsultar portal (`1974–2020s`)**. Remove the unverified claim that HDX delivers `1974–present`, and add a mandatory pre-acquisition feasibility check on how `desinventar.lk` exports raw event records (vs. aggregated statistics) and whether `desinventar.lk` TLS/server is live.
   - **GLiM (`Section D.12`):** Remove `File Geodatabase (.gdb), Shapefile` from the `https://doi.pangaea.de/10.1594/PANGAEA.788537` entry (explicitly note `PANGAEA.788537` is **`0.5°` (~55 km) gridded only** and unsuitable for Kalu Ganga). Either locate and verify the official University of Hamburg / CCGM polygon `.gdb` distribution URL first, or drop GLiM in favor of GSMB 1:100,000 sheets.
   - **CHIRPS (`Section B.5` & `Section 5`):** Migrate recommendation from sunsetting **CHIRPS v2.0** (ends Dec 2026) to **CHIRPS v3** (`data.chc.ucsb.edu/products/CHIRPS/`, CC BY 4.0).
   - **Open-Meteo Archive (`Section B.6`):** Clarify **`ERA5` (`0.25°`, `1940–present`)** vs. **`ERA5-Land` (`0.1°`, `1950–present`)**, and note the soil-moisture depth-band alignment mismatch (`0–7 / 7–28 cm` in ERA5-Land vs. `0–1 / 1–3 / 3–9 / 9–27 cm` in Forecast DB).
   - **NASA GPM IMERG (`Section B.7`):** Update temporal range to **`1998–present` (`V07` / `V07B`)**.
   - **ESA WorldCover (`Section D.11`):** Specify single exact tile **`ESA_WorldCover_10m_2021_v200_N06E078_Map.tif`** and remove `N06E081`.
   - **ISRIC SoilGrids (`Section D.10`):** Fix `<prop>` template presentation, specify license cleanly as **`CC BY 4.0`**, and note WebDAV (`files.isric.org`) / GEE fallbacks due to `rest.isric.org` fair-use limits (`5 calls/min`).
   - **Copernicus GloFAS (`Section C.10`):** Specify **`GloFAS v4.0` (`cems-glofas-historical`, `0.05°`, `CEMS-FLOODS datasets licence`)**.
   - **Phase 1 Scope & Warning (`Section 5`):** Explicitly label Phase 1 ("First Three Datasets") as **hazard-event + gridded-climate exploratory baseline** — NOT calibrated predictive flood-stage modeling until **P0 In-Situ Rain & River Gauge Records** and surveyed gauge GPS coordinates are acquired or verified.
2. **Fix Minor Formatting & Traceability Items in Other Docs & Catalog:**
   - Insert a blank line (and `---`) between lines 75 and 76 in [candidate-river-watershed-report.md](file:///d:/ClimateGuard%20AI/docs/research/candidate-river-watershed-report.md#L75-L76).
   - Record an explicit architectural note (for future code work, after QA) that [flood_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/flood_risk_engine.py#L290-L298) and [landslide_risk_engine.py](file:///d:/ClimateGuard%20AI/backend/src/models/landslide_risk_engine.py#L306-L309) currently inject unvalidated `flow_accumulation_cells` and `twi` into numerical scores when `hydrologically_conditioned=True`, and that [data_catalog.py](file:///d:/ClimateGuard%20AI/backend/src/data/data_catalog.py#L111-L137) should eventually reconcile `irrigation-dept-gauge-stages` (`MEASURED`/`VERIFIED` with no time series), `cod-ab-lka`, and HydroSHEDS layers.

---

## 9. DesInventar Investigation Readiness

- **Readiness Verdict:** **Ready for a scoped, read-only technical feasibility check ONLY — NOT ready for bulk ingestion.**
- **What IS ready (`Low Risk`):**
  - The overall research audit ([data-validity-and-sufficiency-audit.md](file:///d:/ClimateGuard%20AI/docs/research/data-validity-and-sufficiency-audit.md)) accurately proves that `data/historical/` is empty (`0` events) and identifies historical disaster records as `P0 (Critical)`.
  - Provenance schemas, anti-leakage rules (`event_date <= observation_time`), missing-data rules, and planned directory conventions (`data/historical/events/desinventar/`) are well specified.
- **Prerequisites before downloading or ingesting DesInventar into `data/historical/`:**
  1. Perform an **unsandboxed live check** (browser or HTTP check outside the terminal sandbox, with user approval) on `https://www.desinventar.lk/`, `https://www.desinventar.net/` (`lka`), and `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka` to confirm:
     - Live reachability, TLS validity, and whether `desinventar.lk` requires login or allows anonymous queries.
     - Actual latest event year and Ratnapura/Kalutara DSD record counts on `desinventar.lk` vs. HDX `DI_report-SriLanka.xls` (checking whether HDX indeed stops in ~2015).
     - Exact export mechanism for **individual event rows** (`View Data` vs. Statistics-only Excel export), and exact columns returned (date precision, hazard taxonomy `FLOOD`/`LANDSLIDE`, DSD name/code, coordinates, damage fields).
  2. Define how **DSD-level spatial uncertainty** will be tagged (`is_point_geolocated=False`, `spatial_granularity="DSD"`), ensuring DSD-level records are NOT falsely fed as exact `30 m` point labels into DEM/slope landslide training.
  3. Refresh `data/weather.db` (`CG_WEATHER_PAST_DAYS=8` when ready to resume live work; currently `~61.9 h` stale).

---

## 10. Final Approval Decision

### Verdict: **`APPROVED WITH LIMITATIONS`**

**Justification:**
- **`data-validity-and-sufficiency-audit.md` and `candidate-river-watershed-report.md`** pass strict numerical, code, SQLite, GeoJSON, and regression-suite cross-checks (`126/126` backend tests verified passing on `2026-11-29`; all file sizes, DEM dimensions, station river distances, and `403`/`9` HydroSHEDS counts verified exact), with only one minor Markdown separator fix needed in `candidate-river-watershed-report.md` and two architectural caveats noted (`flow_accumulation_cells`/`twi` scoring coupling and `DataCatalog` sync).
- **`dataset-acquisition-plan.md` is NOT approved as an unedited bulk-download specification**, because prior LLM connection disruptions cut short source-level verification and left material factual discrepancies: GLiM `PANGAEA.788537` (`0.5°` grid vs. `.gdb` polygons), HDX DesInventar archival cutoff (`2015`-era `Never`-updated snapshot vs. `1974–present`), sunsetting **CHIRPS v2.0** (ending Dec 2026 vs. **CHIRPS v3**), **ERA5-Land `1950`** vs. `1940`, **IMERG V07B `1998`** vs. `2000`, and redundant WorldCover tile `N06E081`.
- **What can proceed next:** Correct Section 8 items (or carry these QA corrections directly into the next step), and proceed **solely** to a **scoped, live investigation of `desinventar.lk` / `desinventar.net` / HDX `SriLanka.zip`** (URL reachability, actual date span, Ratnapura & Kalutara DSD schemas, and event-level export feasibility) — **before** executing any dataset downloads or ingestion.

---

## 11. Post-QA Scientific Integrity Remediation Update (2026-11-29)

All Section 8 code, catalog, and documentation corrections implementable without external dataset downloads have now been completed (see [scientific-integrity-remediation.md](file:///d:/ClimateGuard%20AI/docs/research/scientific-integrity-remediation.md)):
- **Resolved:** Unvalidated D8 `flow_accumulation_cells` and `twi` gated out of `FloodRiskEngine` and `LandslideRiskEngine` composite scoring by default (`is_hydrology_validated=False`), preventing false shifts at lowland town stations (`KG-PUT`, `KG-KAL`).
- **Resolved:** `DataCatalog` (`backend/src/data/data_catalog.py`) corrected to distinguish `planned`, `registered`, `acquired`, `measured`, and `verified` states (`irrigation-dept-gauge-stages` moved to `OFFICIAL_ADVISORY` reference criteria, `hdx-srilanka-admin-boundaries` marked `planned`, HydroSHEDS candidate layers registered cleanly as `CANDIDATE_UNVERIFIED`, and safe `UNVERIFIED` defaults enforced).
- **Resolved:** `dataset-acquisition-plan.md` & `data-validity-and-sufficiency-audit.md` updated for CHIRPS v3.0 (v2.0 sunsetting Dec 2026), ERA5-Land `1950–present`, IMERG V07/V07B `Jan 1998–present`, ESA WorldCover single tile `N06E078`, GloFAS v4.0 (`CEMS-FLOODS` license), SoilGrids `CC BY 4.0` valid WCS syntax, HDX 2015 archival cutoff vs. `desinventar.lk`, and GLiM `PANGAEA.788537` (`0.5°` grid) vs. Universität Hamburg portal.
- **Unresolved Items Remaining:** Direct HTTP/TLS reachability of the 19 external URLs (sandbox has no outbound network), exact raw-event bulk export mechanism & active year range on `desinventar.lk`, direct `.gdb` download verification for `LiMW_GIS 2015.gdb.zip`, GloFAS `0.05°` cell alignment on Kalu Ganga, Geofabrik OSM river cross-check, and physical Irrigation/Met Dept/NBRO gauge & landslide data requests.
- **Regression Verification:** `python -m pytest backend/tests -q` passed (`129 passed in 7.54s`, 0 skipped, 0 failed).
