# ClimateGuard AI: Dataset Acquisition Plan (Kalu Ganga Basin)

**Date:** 2026-11-28 *(Remediated 2026-11-29 per Research QA Review)*  
**Scope:** Research & planning roadmap for acquiring historical disaster events, meteorological archives, hydrometric records, soil, geology, land-cover, and authoritative geospatial boundaries for flood and landslide modeling in the Kalu Ganga Basin (Ratnapura & Kalutara Districts, Sri Lanka).

> **Planning Constraints:** This plan does not assume automatic access to restricted Sri Lankan government datasets. Publicly downloadable scientific datasets are separated from institutional datasets requiring formal permission. Items whose direct HTTP endpoints or archive download mechanics could not be probed from the sandbox are explicitly tagged **[UNRESOLVED]**.

---

## 1. Access Classification Summary (Free Public vs. Institutional Permission)

| Access Category | Datasets |
|---|---|
| **Freely Downloadable (No Formal Permission)** | DesInventar Sri Lanka (`desinventar.lk` / `desinventar.net`) & UNDRR HDX Archive *(2015 archival snapshot)*, NASA COOLR / GLC, Dartmouth Flood Observatory (DFO) / Global Flood Database, **CHIRPS v3.0** *(replacing sunsetting v2.0)*, Open-Meteo ERA5 / ERA5-Land Archive, ISRIC SoilGrids 250m v2.0, ESA WorldCover 10m v200 (`N06E078`), GLiM v1.0 (`PANGAEA 0.5°` grid; polygon `.gdb` URL *UNRESOLVED*), HydroSHEDS *(already acquired as candidate)*, Copernicus DEM GLO-30 *(already acquired)*. |
| **Freely Downloadable (Free Account / Token Required)** | NASA GPM IMERG (NASA Earthdata login), Copernicus CDS ERA5-Land & GloFAS River Discharge Reanalysis (free CDS account + `cdsapi` key). |
| **Formal Institutional Request / Restricted** | Sri Lanka Dept of Meteorology historical rain-gauge archives, Sri Lanka Dept of Irrigation water-level/discharge & surveyed gauge GPS/river/basin GIS layers, NBRO detailed landslide inventory & geotechnical hazard zonation maps, Survey Dept 1:10,000–1:50,000 vector hydrography/DEM, GSMB 1:100,000/1:50,000 geological & fault maps. |

---

## 2. Prioritized Dataset Catalog & Specifications

### A. Historical Flood & Landslide Events

#### 1. Sri Lanka DesInventar / UNDRR Disaster Loss & Damage Database *(Priority: **Critical**)*
- **Provider:** Disaster Management Centre (DMC, Sri Lanka) & UNDRR / UNDP
- **Official Source Pages:** `https://www.desinventar.lk/` | `https://data.humdata.org/dataset/disaster-loss-and-damage-dataset-for-sri-lanka` | `https://www.desinventar.net/`
- **Variables Available:** Event date, hazard type (flood, landslide, heavy rain), District & Divisional Secretariat Division (DSD), deaths, injuries, affected population, damaged houses.
- **Spatial Resolution:** DSD / GN administrative unit level (mostly non-point; some geocoded shapefiles). **Note:** DSD units span tens to hundreds of km², unsuitable alone as 30 m point labels for hillside landslides.
- **Temporal Resolution:** Daily / Event-based.
- **Historical Coverage:**
  - **Live portal (`desinventar.lk` / `desinventar.net` country `lka`):** 1974–2020s (search metadata spans into `2022–2025/2026`).
  - **UNDRR HDX Bulk Resource:** Archived snapshot (`Update Frequency: Never`, metadata temporal reference `01 Oct 2015`); **does NOT cover 2016–2026** unless superseded externally.
- **Geographic Coverage:** National (Sri Lanka), filterable to Ratnapura & Kalutara districts.
- **File Formats & Export Constraints:**
  - **HDX:** Static archive (`DI_report-SriLanka.xls`, `SriLanka.zip`) — 2015-era historical coverage only.
  - **`desinventar.lk` DesConsultar Portal:** Statistics tab exports aggregated Excel summaries (`"get it as Excel"`). **UNRESOLVED:** Whether the `View Data` raw individual-event table permits clean unauthenticated bulk CSV/XLS export and current HTTPS reachability must be verified live outside the sandbox before ingestion.
- **Licensing:** CC BY 4.0 platform default (HDX) / public humanitarian UNDRR-DMC data (attribution required).
- **Registration / Permission:** None confirmed for web viewing; bulk event export mechanics **[UNRESOLVED]**.
- **Limitations & Uncertainty:** Administrative-unit aggregation (DSD centroids rather than exact slope/river coordinates), HDX archive cutoff (`~2015`), missing May 2016 / May 2017 Kalu Ganga events if using HDX alone, missing sub-daily onset times.

#### 2. NASA COOLR (Cooperative Open Online Landslide Repository) / Global Landslide Catalog *(Priority: **High**)*
- **Provider:** NASA Goddard Space Flight Center
- **Official Source Page:** `https://gpm.nasa.gov/landslides/data.html`
- **Variables Available:** Event ID, date, latitude/longitude, location accuracy radius, landslide category/size, trigger (downpour, monsoon), fatalities, source URL.
- **Spatial Resolution:** Point coordinates with explicit `location_accuracy` radius (exact to ~25 km).
- **Temporal Resolution:** Daily / Event-based.
- **Historical Coverage:** 2007–present (GLC + Landslide Reporter).
- **Geographic Coverage:** Global (filterable to Sri Lanka / Kalu Ganga bbox).
- **File Formats:** CSV, Shapefile (`.shp`), File Geodatabase (`.gdb`).
- **Licensing:** NASA Open Data Policy (public access, academic citation required).
- **Download Procedure:** Export filtered Sri Lanka records from NASA Landslide Viewer / Earthdata GIS portal as CSV + `.shp`.
- **Registration / Permission:** None for standard CSV/Shapefile portal export (free Earthdata login for API feeds).
- **Limitations & Uncertainty:** English-language media bias, incomplete inventory, coarse location accuracy on media-derived entries (must filter `location_accuracy <= 5 km` for point modeling).

#### 3. Dartmouth Flood Observatory (DFO) / Global Flood Database *(Priority: **Medium**)*
- **Provider:** University of Colorado / Cloud to Street
- **Official Source Page:** `https://floodobservatory.colorado.edu/` | `https://global-flood-database.cloudtostreet.ai/`
- **Variables Available:** Flood event ID, start/end dates, affected area polygon, MODIS 250 m satellite flood-extent raster, severity/displaced estimates.
- **Spatial Resolution:** 250 m (MODIS inundation rasters) / polygon centroids.
- **Temporal Resolution:** Event-based (major floods).
- **Historical Coverage:** 1985–present (DFO archive); 2000–2018 (MODIS Global Flood Database).
- **Geographic Coverage:** Global (major Sri Lanka flood events).
- **File Formats:** GeoTIFF (`.tif`), CSV, Shapefile.
- **Licensing:** CC BY 4.0 / CC BY-NC 4.0 (varies by mirror; attribution required).
- **Download Procedure:** Query Sri Lanka events in DFO/GFD archive and download clipped GeoTIFFs + CSV metadata.
- **Registration / Permission:** None (free public download).
- **Limitations & Uncertainty:** Captures only large-scale multi-day floods; cloud cover during Sri Lanka monsoons obscures MODIS optical detection; misses flash floods.

#### 4. NBRO Historical Landslide Inventory & DMC Situation Reports *(Priority: **Critical**)*
- **Provider:** National Building Research Organisation (NBRO) & Disaster Management Centre (DMC)
- **Official Source Pages:** `https://www.nbro.gov.lk/` | `https://www.dmc.gov.lk/`
- **Variables Available:** Verified landslide/cutting-failure coordinates, geological triggers, rainfall readings, DSD alert levels, daily flood/landslide situation PDFs.
- **Spatial Resolution:** Point coordinates / GN / DSD.
- **Temporal Resolution:** Event-based / Daily situation bulletins.
- **Historical Coverage:** Multi-decade (NBRO internal archive); 2010s–present (DMC PDF reports).
- **Geographic Coverage:** Ratnapura, Kalutara, and landslide-prone districts.
- **File Formats:** PDF bulletins (DMC public site); GIS Shapefile/CSV (NBRO institutional archive).
- **Licensing:** Sri Lanka Government public advisories (PDFs) / Restricted research sharing (NBRO GIS).
- **Download Procedure:** Public DMC reports require structured archival PDF extraction; NBRO point landslide inventory requires formal research collaboration request.
- **Registration / Permission:** **Formal institutional request required** for NBRO GIS point records.
- **Limitations & Uncertainty:** DMC PDFs vary in table layout; NBRO point GIS is not publicly downloadable.

---

### B. Historical & Current Rainfall

#### 5. CHIRPS v3.0 *(replaces sunsetting CHIRPS v2.0)* *(Priority: **Critical**)*
- **Provider:** UCSB Climate Hazards Center / USGS
- **Official Source Pages:** `https://www.chc.ucsb.edu/data/chirps` | `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/`
- **Variables Available:** Gridded daily/pentadal/dekadal/monthly/annual precipitation (`precip`, mm).
- **Spatial Resolution:** `0.05° × 0.05°` (~5.5 km).
- **Temporal Resolution:** Daily.
- **Historical Coverage:** **1981–present** via **CHIRPS v3.0** (`CC BY 4.0` copyright waiver). **Important Version Notice:** Legacy **CHIRPS v2.0 production ends after December 2026** and must NOT be selected for new workflows.
- **Geographic Coverage:** Quasi-global land (`60°S–60°N` in v3.0; `50°S–50°N` in v2.0; includes all of Sri Lanka).
- **File Formats:** NetCDF (`.nc`), GeoTIFF / COG (`.tif`), BIL.
- **Licensing:** Public Domain / CC BY 4.0.
- **Download Procedure:** Direct HTTP download from `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/` (or Google Earth Engine / ERDDAP) subsetted to `KALU_GANGA_BBOX` (`direct file directory HTTP probing UNRESOLVED from sandbox`).
- **Registration / Permission:** None.
- **Limitations & Uncertainty:** Daily resolution only (cannot capture 1h or 3h flash-flood/landslide peaks); smooths orographic rainfall gradients over Ratnapura escarpments.

#### 6. Open-Meteo Historical Weather API (ERA5 / ERA5-Land) *(Priority: **Critical**)*
- **Provider:** Open-Meteo / ECMWF Copernicus C3S
- **Official Source Page:** `https://open-meteo.com/en/docs/historical-weather-api` *(configured in `backend/config.py` as `OPEN_METEO_HISTORICAL_URL`)*
- **Variables Available:** Hourly/daily `precipitation`, `rain`, `temperature_2m`, `soil_moisture_0_to_7cm`, `soil_moisture_7_to_28cm`. *(Note: forecast DB stores `0–1/1–3/3–9/9–27 cm` bands; harmonizing historical vs. live depths requires ISRIC calibration).*
- **Spatial Resolution:** ~9 km (`0.1°` ERA5-Land) / ~28–31 km (`0.25°` ERA5).
- **Temporal Resolution:** Hourly and Daily.
- **Historical Coverage:** **ERA5 (`0.25°`): January 1940–present**; **ERA5-Land (`0.1°`): January 1950–present** (~5-day lag).
- **Geographic Coverage:** Global (point queries for the 9 Kalu Ganga reference points).
- **File Formats:** JSON, CSV (`API endpoint requires query parameters; bare URL returns HTTP 400 validation JSON`).
- **Licensing:** CC BY 4.0 (Open-Meteo data) + Copernicus C3S license.
- **Download Procedure:** HTTP `GET` requests to `https://archive-api.open-meteo.com/v1/archive` chunked by year/station (respecting free rate limits).
- **Registration / Permission:** None for non-commercial research tier.
- **Limitations & Uncertainty:** Reanalysis model output (~9–31 km grid), NOT physical rain-gauge observations; underestimates extreme convective 1h rainfall bursts in tropical terrain.

#### 7. NASA GPM IMERG (V07 / V07B) *(Priority: **High**)*
- **Provider:** NASA / JAXA (GES DISC / PPS)
- **Official Source Page:** `https://gpm.nasa.gov/data/imerg`
- **Variables Available:** Half-hourly and daily calibrated precipitation (`precipitationCal`, mm/hr).
- **Spatial Resolution:** `0.1° × 0.1°` (~10 km).
- **Temporal Resolution:** 30-minute and Daily (Early, Late, Final runs).
- **Historical Coverage:** **January 1, 1998 – present** (V07/V07B TRMM+GPM retroprocessing completed for Final in 2023/2024 and Early/Late in Dec 2024; ~3.5-month latency for Final Run; ~4h/14h for Early/Late).
- **Geographic Coverage:** Global (`90°S–90°N` V07 gridded domain; full Sri Lanka coverage).
- **File Formats:** HDF5 (`.HDF5`), NetCDF-4 (`.nc4`), GeoTIFF.
- **Licensing:** NASA Open Data Policy (free with attribution).
- **Download Procedure:** Subset via NASA GES DISC / OPeNDAP / Earthdata Search for `[79.90, 6.40, 80.70, 6.95]`.
- **Registration / Permission:** **Free NASA Earthdata Login required** (`https://urs.earthdata.nasa.gov`).
- **Limitations & Uncertainty:** ~10 km footprint smooths localized cloudbursts; satellite IR/MW retrieval bias over complex topography.

#### 8. Sri Lanka Dept of Meteorology In-Situ Rain-Gauge Archives *(Priority: **Critical** for ground truth, **Restricted Access**)*
- **Provider:** Department of Meteorology, Sri Lanka
- **Official Source Page:** `https://www.meteo.gov.lk/`
- **Variables Available:** Observed daily/hourly station rainfall (mm), temperature, station metadata & surveyed GPS.
- **Spatial Resolution:** Point gauge stations (e.g., Ratnapura synoptic station).
- **Temporal Resolution:** Daily / Hourly (where AWS exists).
- **Historical Coverage:** Multi-decade (varies by station).
- **Geographic Coverage:** Sri Lanka station network.
- **File Formats:** CSV / Excel / PDF (provided upon formal request).
- **Licensing:** Sri Lanka Government data-sharing / fee-based or academic waiver policy.
- **Download Procedure:** Formal written/institutional data request to Dept of Meteorology (or via NSDI/partner university).
- **Registration / Permission:** **Formal permission / fee or research MoU required.**
- **Limitations & Uncertainty:** Not openly downloadable; spatial density in upper hillslopes is sparse.

#### 9. Current Rainfall: Open-Meteo Forecast API *(Already Integrated — Priority: **Critical**)*
- **Provider:** Open-Meteo (`https://api.open-meteo.com/v1/forecast`, CC BY 4.0)
- **Status:** Integrated in Day 15/16 (`CG_WEATHER_PAST_DAYS=8` configured; requires live collection in network-enabled runtime to populate 192h+ for `api_7d_mm`).

---

### C. River Water Levels & Discharge

#### 10. Sri Lanka Dept of Irrigation Hydrometric Gauge Records *(Priority: **High**, **Restricted Access**)*
- **Provider:** Department of Irrigation (Hydrology & Disaster Management Branch)
- **Official Source Page:** `https://www.irrigation.gov.lk/`
- **Variables Available:** Observed river stage (m), rating-curve discharge (m³/s), surveyed gauge coordinates (Ratnapura, Ellagawa, Putupaula, Millakanda, Magura, Kalutara), flood-stage exceedance timestamps.
- **Spatial Resolution:** Point river gauges.
- **Temporal Resolution:** Hourly / Sub-daily during floods; daily baseline.
- **Historical Coverage:** Multi-decade (operational hydrology logs).
- **Geographic Coverage:** Kalu Ganga basin gauge network.
- **File Formats:** CSV / Excel / PDF / Portal HTML.
- **Licensing:** Sri Lanka Government Hydrology Division records.
- **Download Procedure:** Formal institutional request to Hydrology & Disaster Management Branch (`irrigation.gov.lk`). Public dashboard displays live/recent notices only.
- **Registration / Permission:** **Formal permission required** for historical machine-readable archives and surveyed GPS coordinates.
- **Limitations & Uncertainty:** Rating curves shift after channel scouring; no public REST API.

#### 11. Copernicus GloFAS v4.0 River Discharge Reanalysis (`cems-glofas-historical`) *(Priority: **Medium**)*
- **Provider:** Copernicus Emergency Management Service (ECMWF / JRC)
- **Official Source Page:** `https://cds.climate.copernicus.eu/` (Dataset ID: `cems-glofas-historical` — *River discharge and related historical data from the Global Flood Awareness System*)
- **Variables Available:** Modeled daily river discharge (`dis24`, m³/s) driven by ERA5 + LISFLOOD.
- **Spatial Resolution:** **`0.05°` (~5 km) in GloFAS v4.0** (superseding `0.1°` in GloFAS v3.1).
- **Temporal Resolution:** Daily.
- **Historical Coverage:** **January 1, 1979–present**.
- **Geographic Coverage:** Global gridded river network *(extent of Kalu Ganga ~2,942 km² representation in 0.05° grid remains **UNRESOLVED** pending cell inspection)*.
- **File Formats:** NetCDF (`.nc`), GRIB.
- **Licensing:** **`CEMS-FLOODS datasets licence`** (free via Copernicus CDS with attribution).
- **Download Procedure:** Programmatic download via `cdsapi` Python client subsetted to Kalu Ganga bbox.
- **Registration / Permission:** **Free Copernicus CDS account & API key required.**
- **Limitations & Uncertainty:** ~5 km hydrological grid represents coarse main stem only; uncalibrated locally against Kalu Ganga gauges.

---

### D. Soil Properties, Geology, Land Cover & Geospatial Baselines

#### 12. ISRIC SoilGrids 250m v2.0 *(Priority: **High**)*
- **Provider:** ISRIC — World Soil Information
- **Official Source Page:** `https://soilgrids.org/` | `https://maps.isric.org/`
- **Variables Available:** `clay`, `sand`, `silt` (g/kg), `bdod` (bulk density), `soc` (soil organic carbon), `cfvo` (coarse fragments), across 6 depths (`0–5`, `5–15`, `15–30`, `30–60`, `60–100`, `100–200 cm`).
- **Spatial Resolution:** 250 m.
- **Temporal Resolution:** Static soil baseline.
- **Historical Coverage:** N/A (static).
- **Geographic Coverage:** Global land.
- **File Formats:** GeoTIFF (`.tif`) via OGC WCS / WebDAV (`files.isric.org`) / Google Earth Engine (`ISRIC/SoilGrids250m_v2_0`).
- **Licensing:** **CC BY 4.0**. *(ODbL is not SoilGrids v2.0's license).*
- **Download Procedure:** Query ISRIC OGC WCS endpoint using a valid concrete map path (e.g., `https://maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCapabilities`, substituting valid property map files `clay.map`, `sand.map`, `silt.map`, `bdod.map`) clipped to `[79.90, 6.40, 80.70, 6.95]`. Fallback to WebDAV (`files.isric.org`) or GEE because the complementary `rest.isric.org` API is rate-limited (`5 calls/min`) and faces intermittent downtime.
- **Registration / Permission:** None.
- **Limitations & Uncertainty:** Global ML soil predictions (250 m) have high local uncertainty in steep Sri Lankan lateritic/colluvial slopes and do not measure regolith depth-to-bedrock directly.

#### 13. ESA WorldCover 10m v200 (2021) *(Priority: **High**)*
- **Provider:** European Space Agency (ESA) / VITO
- **Official Source Page:** `https://esa-worldcover.org/`
- **Variables Available:** Discrete 11-class land cover (`Tree cover`, `Shrubland`, `Grassland`, `Cropland`, `Built-up`, `Bare/sparse vegetation`, `Permanent water bodies`, `Herbaceous wetland`, etc.).
- **Spatial Resolution:** 10 m.
- **Temporal Resolution:** Static annual snapshot (2021; v100 covers 2020).
- **Historical Coverage:** 2020 (v100), 2021 (v200).
- **Geographic Coverage:** Single exact `3° × 3°` tile **`N06E078`** (`6°N–9°N, 78°E–81°E`) covers **100%** of `KALU_GANGA_BBOX = (79.90, 6.40, 80.70, 6.95)`; filename **`ESA_WorldCover_10m_2021_v200_N06E078_Map.tif`**. *(Tile `N06E081` is outside Kalu Ganga and not needed).*
- **File Formats:** Cloud-Optimized GeoTIFF (`.tif`).
- **Licensing:** CC BY 4.0.
- **Download Procedure:** Download tile `N06E078` from AWS Open Data (`s3://esa-worldcover/`), Zenodo, or ESA WorldCover portal and clip to `KALU_GANGA_BBOX`.
- **Registration / Permission:** None (AWS S3/Zenodo) or free ESA login (portal).
- **Limitations & Uncertainty:** Static 2021 snapshot; does not distinguish specific Sri Lankan plantation types (tea vs. rubber vs. dense natural forest) or post-2021 road-cut clearing.

#### 14. Global Lithological Map (GLiM v1.0 / v1.1) *(Priority: **Low/Optional** — open surrogate, vector link **UNRESOLVED**)*
- **Provider:** University of Hamburg (Hartmann & Moosdorf, 2012)
- **Authoritative Sources:**
  - Portal: `https://www.geo.uni-hamburg.de/en/geologie/forschung/aquatische-geochemie/glim.html`
  - PANGAEA `0.5°` Gridded Supplement: `https://doi.org/10.1594/PANGAEA.788537`
  - Vector GIS Mirror *(community-referenced; direct HTTP/file verification **UNRESOLVED**)*: `LiMW_GIS 2015.gdb.zip` (Dropbox link cited via CSDMS/Univ. of Colorado portals)
- **Variables Available:** Surface lithology classes (`su`, `vb`, `mt`, `pa`, `sc`, etc. — 16 main classes).
- **Spatial Resolution & Format Clarification:** **`PANGAEA.788537` provides only the `0.5°` (~55 km) gridded version** (~2–3 cells over Kalu Ganga — unsuitable for catchment modeling). Polygon vector `.gdb` data (`~1.2M` polygons, ~`1:3,750,000` average scale) is hosted separately; **authoritative direct vector download verification remains UNRESOLVED**.
- **Licensing:** CC BY 3.0 (PANGAEA / AWI) + academic citation (`doi:10.1029/2012GC004370`).
- **Limitations & Uncertainty:** Even polygon GLiM is too coarse for local Kalu Ganga landslide shear zones/foliation; prioritize GSMB `1:100,000`/`1:50,000` sheets.

#### 15. GSMB Geological & Fault Maps *(Priority: **High**, **Restricted Access**)*
- **Provider:** Geological Survey and Mines Bureau (GSMB), Sri Lanka
- **Official Source Page:** `https://www.gsmb.gov.lk/`
- **Variables Available:** 1:100,000 / 1:50,000 lithology, Highland/Wanni/Vijayan Complex boundaries, faults, lineaments, Quaternary alluvium.
- **Spatial Resolution:** 1:50,000 – 1:100,000.
- **Temporal Resolution:** Static.
- **Geographic Coverage:** National (Ratnapura/Alutgama/Avissawella sheets).
- **File Formats:** Hardcopy maps / GIS Shapefiles via institutional request.
- **Licensing:** Restricted / Commercial / Research MoU.
- **Download Procedure:** Formal request to GSMB Cartography/Library (`gsmb.gov.lk`).
- **Registration / Permission:** **Formal permission / purchase required.**
- **Limitations & Uncertainty:** Not available for automated download.

#### 16. Elevation, River Network & Watersheds *(Status Recap)*
- **Already Acquired:** Copernicus DEM GLO-30 (`~30.8 m`, **PARTIALLY VERIFIED** — DSM bias, unvalidated D8/TWI), HydroRIVERS v1.0 (`403` candidate segments, **~500 m**, unnamed), HydroBASINS L08 (`9` candidate sub-basins, `2,942.4 km²`).
- **Still Needed (Priority: **High**, Restricted):** Official Sri Lanka Survey Dept / Irrigation Dept 1:10,000–1:50,000 river centrelines, official watershed polygon, bare-earth DTM/LiDAR, and surveyed gauge coordinates.

---

## 3. Proposed Storage Structure & Metadata Schema

### A. Proposed Folder Structure (`data/`)
```text
data/
├── weather.db                                # Operational SQLite NWP cache (existing)
├── reference/
│   └── official_thresholds.json              # NBRO & Irrigation Dept criteria (existing)
├── geo/
│   ├── kalu_ganga_basin.geojson              # Unverified AOI placeholder (existing)
│   ├── dem/                                  # Copernicus DEM GLO-30 (existing)
│   ├── rivers/                               # HydroRIVERS candidate + future official rivers
│   ├── watersheds/                           # HydroBASINS candidate + future official basin
│   ├── soil/
│   │   ├── raw/                              # Original SoilGrids WCS GeoTIFFs (read-only)
│   │   ├── processed/                        # Clipped EPSG:4326 / EPSG:32644 layers
│   │   └── soilgrids_manifest.json
│   ├── geology/
│   │   ├── raw/                              # Original GLiM / GSMB files
│   │   ├── processed/                        # Clipped Kalu Ganga lithology GeoJSON/GPKG
│   │   └── geology_manifest.json
│   └── land_cover/
│       ├── raw/                              # Original ESA WorldCover COG tiles
│       ├── processed/                        # Clipped 10m land-cover GeoTIFF
│       └── worldcover_manifest.json
└── historical/
    ├── events/
    │   ├── raw/                              # Unmodified DesInventar XLS/SHP, COOLR CSV, DFO
    │   ├── processed/                        # Normalized HistoricalEventRecord JSON/Parquet
    │   └── events_manifest.json
    ├── rainfall/
    │   ├── raw/                              # CHIRPS .nc, IMERG .nc4, Open-Meteo ERA5 JSON
    │   ├── processed/                        # Validated Asia/Colombo station/basin CSV/Parquet
    │   └── rainfall_manifest.json
    └── hydrology/
        ├── raw/                              # GloFAS .nc / Irrigation Dept gauge logs
        ├── processed/                        # Normalized discharge/stage time series
        └── hydrology_manifest.json
```

### B. Standard Sidecar Metadata Schema (`<dataset>_manifest.json`)
*(Illustrative template example only — `temporal_coverage_end` and checksum below are example placeholders, not claimed verified file metadata.)*
Every ingested dataset must ship with a validated JSON manifest matching `DataCatalog` + `FeatureSchema`:
```json
{
  "dataset_id": "chirps-v3-daily-kalu-ganga",
  "name": "CHIRPS v3.0 Daily Gridded Precipitation (Clipped AOI - Example Template)",
  "provider": "UCSB Climate Hazards Center / USGS",
  "source_url": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/",
  "version": "3.0",
  "license": "CC BY 4.0 / Public Domain Waiver",
  "data_tier": "remote_estimate",
  "provenance_label": "satellite_estimated",
  "is_official_government_data": false,
  "is_synthetic": false,
  "crs": "EPSG:4326",
  "spatial_resolution": "0.05 deg (~5.5 km)",
  "temporal_resolution": "daily",
  "temporal_coverage_start": "1981-01-01T00:00:00+05:30",
  "temporal_coverage_end": "<verified-end-date-iso>",
  "bounding_box_wgs84": [79.90, 6.40, 80.70, 6.95],
  "variables": [{"name": "precipitation", "unit": "mm/day", "nodata": -9999.0}],
  "retrieved_at": "<retrieval-timestamp-iso>",
  "sha256_raw_checksum": "<hex>",
  "qc_status": "PASSED",
  "limitations": ["Daily resolution smooths sub-daily convective peaks."]
}
```

---

## 4. Mandatory Data Acceptance Quality Checks (QC Gate)

Before any acquired file is accepted into `processed/` or used by `AssessmentService` / `ModelEvaluator`:
1. **File Integrity & Manifest:** Non-empty file, valid ZIP/NetCDF/GeoTIFF/CSV parse, SHA-256 checksum recorded, complete manifest present.
2. **Coordinate Reference System & Bounds:** Explicit CRS (`EPSG:4326` or `EPSG:32644`), all coordinates finite and overlapping `[79.90, 6.40, 80.70, 6.95]`.
3. **Timestamp Normalization:** Strict ISO-8601 normalized to `Asia/Colombo (+05:30)`; no future timestamps in historical series.
4. **Unit & Physical Plausibility:** Units explicitly verified (`mm`, `m³/m³`, `m³/s`, `g/kg`, `%`); reject negative rainfall/discharge or values exceeding `DataQualityValidator` bounds (`400 mm/h`, `1500 mm/day`).
5. **NoData & Missingness Preservation:** Explicit `NaN`/`None` mapping (`-9999.0` never converted to `0.0`); missingness percentage reported per station/event.
6. **Deduplication & Spatial Precision Filter:** No duplicate `(station_id, timestamp)` or `(event_id, date, location)` rows; events lacking date or DSD/coordinate precision flagged and excluded from point calibration.
7. **Provenance & Anti-Leakage Enforcement:** `is_synthetic=False` verified; historical event labels stored strictly in `data/historical/events/` and prohibited inside `FeatureVector` (`assert_no_feature_leakage`).

---

## 5. Dataset Role Suitability Matrix

| Dataset | Model Inputs | Historical Event Validation | Independent Evaluation | Visualization Only | Notes |
|---|---|---|---|---|---|
| **DesInventar Sri Lanka + NBRO / DMC Events** | No *(forbidden: label leakage)* | **Yes** | **Yes** *(temporal/spatial holdout)* | Yes | Ground-truth hazard labels (`HistoricalEventRecord`). |
| **NASA COOLR + DFO Global Flood DB** | No *(label leakage)* | **Yes** *(filtered accuracy)* | **Yes** *(secondary check)* | Yes | Supplementary event validation where `location_accuracy <= 5 km`. |
| **CHIRPS v3.0 / GPM IMERG V07B / Open-Meteo ERA5** | **Yes** *(historical training/backtesting)* | No | **Yes** *(as input features on held-out dates)* | Yes | Cross-check satellite vs. ERA5 rainfall uncertainty. |
| **Open-Meteo Forecast API** | **Yes** *(near-real-time prototype inputs)* | No | No | Yes | Current/short-term NWP estimates only. |
| **Meteo & Irrigation Gauge Archives** | **Yes** *(highest quality)* | **Yes** *(flood exceedance stages)* | **Yes** *(in-situ benchmark)* | Yes | Requires formal agency request. |
| **Copernicus DEM GLO-30** | **Yes** *(elevation, slope, aspect)* | No | No | Yes | D8/TWI gated out until hydrologically validated. |
| **ISRIC SoilGrids 250m & ESA WorldCover 10m** | **Yes** *(landslide context)* | No | No | Yes | Replaces currently `None` soil & land-cover indicators. |
| **GLiM v1.0 / GSMB Geology** | **Yes** *(GSMB)* / Context *(GLiM)* | No | No | **Yes** *(GLiM coarse scale)* | `PANGAEA.788537` (`0.5°` grid) & coarse GLiM cannot resolve slope failures; await vector check or GSMB sheets. |
| **HydroRIVERS / HydroBASINS Candidates** | Context only | No | No | **Yes** *(candidate layers)* | Not official surveys; keep `is_verified_river_geometry=False`. |
| **GloFAS v4.0 River Discharge Reanalysis** | **Yes** *(experimental basin runoff)* | Partial *(modeled)* | No | Yes | Requires comparison against Irrigation Dept gauge stages. |

---

## 6. Prioritized Action List: First Three Datasets to Obtain

> **Scope Caveat:** Phase 1 builds an **exploratory regional event-and-climate baseline**. Because **In-Situ Rain & River Gauge Records** (`P0 Critical`) require institutional permission, Phase-1 gridded rainfall + DSD-level DesInventar records **do NOT calibrate river water-level stage forecasting or 30 m point-scale landslide probability** without subsequent physical gauge and NBRO point records.

1. **Sri Lanka DesInventar Live Investigation -> `desinventar.lk` / `desinventar.net` + HDX (`2015`-era Archive) — *Critical***
   - **Why first:** ClimateGuard AI currently has **zero (`0`) historical flood or landslide events**. Run a scoped live feasibility check first to confirm `desinventar.lk` raw event-row export mechanics and latest active year (since HDX is an un-updated ~`2015` snapshot), tag DSD-level uncertainty (`is_point_geolocated=False`), and populate `HistoricalBaselinePipeline`.
2. **Open-Meteo Historical Weather API (`ERA5 1940+` / `ERA5-Land 1950+`) & CHIRPS v3.0 Daily Rainfall (`1981+`) — *Critical***
   - **Why second:** Historical disaster events require matching multi-year historical rainfall (`1h/3h/24h/72h` and `api_7d_mm`). Pair `archive-api.open-meteo.com/v1/archive` hourly NWP/reanalysis with **CHIRPS v3.0** (`data.chc.ucsb.edu/products/CHIRPS/v3.0/`, avoiding sunsetting v2.0), harmonizing `0–7/7–28 cm` archive soil moisture against live forecast bands.
3. **ISRIC SoilGrids 250m v2.0 (WCS / WebDAV, `CC BY 4.0`) & ESA WorldCover 10m v200 (`N06E078`) — *High* (paired static landslide baseline)**
   - *(Note: If counting strictly three discrete dataset acquisitions, acquire **ISRIC SoilGrids 250m v2.0** third—and **ESA WorldCover 10m v200 tile `N06E078`** fourth.)*
   - **Why third:** Supplies `clay`/`sand`/`silt`/bulk density (resolving uniform `0.45 m³/m³` porosity) via OGC WCS (`maps.isric.org/mapserv?map=/map/clay.map&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCapabilities`) or WebDAV/GEE, alongside parallel formal data-request letters to **DMC/NBRO/Irrigation Dept/Meteo Dept/GSMB** for surveyed gauge and point landslide records.
