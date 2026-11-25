# Datasets & Lineage: ClimateGuard AI

## Strict Data Ethics & Lineage Principles
- **No invented datasets or historical disaster records.**
- Every external dataset is documented with source URL, provider organization, license, attribution, and spatial/temporal resolution.
- Measured physical values (`measured`) are strictly distinguished from NWP/satellite remote estimates (`remote_estimate`), algorithmic model predictions (`model_prediction`), and official government advisories (`official_advisory`).
- Synthetic test fixtures are explicitly labelled `SYNTHETIC` (`is_synthetic=True`) and are never used as evidence of prediction accuracy.

---

## Dataset Register

### 1. Open-Meteo Weather Forecast & Analysis API
- **Provider**: Open-Meteo GmbH (blending ECMWF IFS, DWD ICON, GFS NWP models)
- **URL**: https://open-meteo.com/
- **Endpoint Used**: `https://api.open-meteo.com/v1/forecast`
- **License & Attribution**: CC-BY 4.0 — *"Weather data by Open-Meteo.com"*
- **Tier**: `remote_estimate` (NWP model output, **NOT** physical rain-gauge measurements)
- **Spatial Resolution**: ~9–25 km depending on underlying NWP model (e.g., ECMWF IFS / ICON)
- **Temporal Resolution**: Hourly (`past_days=3`, `forecast_days=2`, `timezone=Asia/Colombo`, normalized to `+05:30`)
- **Variables**: `precipitation` (mm), `rain` (mm), `soil_moisture_0_to_1cm`, `soil_moisture_1_to_3cm`, `soil_moisture_3_to_9cm`, `soil_moisture_9_to_27cm` (m³/m³), `temperature_2m` (°C).

### 2. Copernicus DEM GLO-30 (1 arc-second / ~30m)
- **Provider**: European Space Agency (ESA) / Airbus — Copernicus Data Space Ecosystem (`https://dataspace.copernicus.eu/`)
- **License & Attribution**: Copernicus Open Access License (free and open; user registration required for Copernicus Data Space API/Browser; also mirrored on AWS Open Data `copernicus-dem-30m`).
- **Tier**: `remote_estimate` (Digital Surface Model — includes canopy/structures, not bare-earth DTM)
- **Horizontal CRS**: `EPSG:4326` (WGS 84)
- **Vertical Datum**: `EPSG:3855` (EGM2008 geoid, meters)
- **Spatial Resolution**: 1 arc-second (~30 meters at the equator), 1°×1° tiles
- **Tiles Covering Study Area (`6.40°N–6.95°N`, `79.90°E–80.70°E`)**:
  - `N06E079` (`Copernicus_DSM_10_N06_00_E079_00`, covers `6°N–7°N, 79°E–80°E`)
  - `N06E080` (`Copernicus_DSM_10_N06_00_E080_00`, covers `6°N–7°N, 80°E–81°E`)
- **Current Day 2 Status**: Specifications and tile IDs verified. GeoTIFF tiles are **not yet downloaded** into the workspace; terrain processing pipeline is verified against clearly labelled `SYNTHETIC` ASCII Grid test rasters.

### 3. NBRO Landslide Early Warning Rainfall Criteria
- **Provider**: National Building Research Organisation (NBRO), Sri Lanka
- **URL**: https://www.nbro.gov.lk/
- **License**: Sri Lanka Official Disaster Public Information
- **Tier**: `official_advisory`
- **Spatial Resolution**: Divisional Secretariat Division (DSD) level
- **Verified Thresholds** (Informational reference criteria only):
  - **Level 1 (Watch / Yellow)**: 24h cumulative rainfall $\ge 75\text{ mm}$
  - **Level 2 (Alert / Amber)**: 24h cumulative rainfall $\ge 100\text{ mm}$
  - **Level 3 (Critical Threshold / Red)**: 24h cumulative rainfall $\ge 150\text{ mm}$ **OR** 1h rainfall intensity $\ge 75\text{ mm}$
  - *(Note: A previously included 72h / 200 mm criterion could not be verified in authoritative NBRO documentation and was removed.)*

### 4. Irrigation Department River Gauge Stages
- **Provider**: Hydrology Division, Department of Irrigation, Sri Lanka
- **URL**: https://irrigation.gov.lk/
- **License**: Official Government Hydrological Baseline
- **Tier**: `measured`
- **Spatial Resolution**: Point Sensor Stations (Ratnapura, Ellagawa, Putupaula, Millakanda, Magura, Kalutara)
- **Variables**: Alert, Minor Flood, Major Flood, and Critical Flood water levels (m).
- **Current Day 1 Status**: Station coordinates in `backend/config.py` are approximate town/locality reference coordinates, pending verification against official Irrigation Department gauge GPS records.

### 5. Administrative Boundaries & Watersheds *(Pending Day 2 Ingestion)*
- **Provider**: UN OCHA HDX / Survey Department of Sri Lanka / HydroSHEDS
- **URL**: https://data.humdata.org/dataset/cod-ab-lka
- **License**: CC BY-IGO
- **Tier**: `remote_estimate`
- **Current Day 1 Status**: `data/geo/kalu_ganga_basin.geojson` currently holds an approximate schematic AOI polygon (`is_verified_watershed=false`), NOT an official watershed boundary.

---

## Historical Rainfall & Disaster Record Sources (Day 3 Investigation)

### 6. CHIRPS (Climate Hazards Group InfraRed Precipitation with Station Data)
- **Provider**: Climate Hazards Center (CHC), UC Santa Barbara (`https://chc.ucsb.edu/`)
- **Historical Coverage**: 1981 to near-present (CHIRPS v3: 60°N–60°S land; v2: 50°N–50°S)
- **Spatial / Temporal Resolution**: $0.05^\circ \times 0.05^\circ$ (~5 km), Daily / Pentad / Dekad / Monthly
- **Units**: `mm/day` (or `mm/timestep`)
- **License & Attribution**: Public Domain / CC0; cite Funk et al. (2015)
- **Registration**: None required for direct UCSB CHC HTTP/AWS S3 downloads; Google Earth Engine requires free account.
- **Limitations**: Daily temporal resolution cannot resolve sub-daily flash-flood or 1-hour NBRO landslide intensity spikes; gauge sparsity in upper Kalu Ganga hills increases uncertainty.
- **Workspace Status**: Not yet downloaded locally.

### 7. NASA GPM IMERG (V07)
- **Provider**: NASA GES DISC / Precipitation Processing System (`https://gpm.nasa.gov/`)
- **Historical Coverage**: June 2000 to present (TRMM-era extension back to Jan 1998)
- **Spatial / Temporal Resolution**: $0.1^\circ \times 0.1^\circ$ (~10 km), Half-hourly, Daily, Monthly (Early ~4h, Late ~14h, Final ~3.5 months)
- **Units**: `mm/hr` (half-hourly rate) or `mm/day`
- **License & Attribution**: Open / Public Domain (NASA Earth Science Data Policy); citation required.
- **Registration**: Free **NASA Earthdata Login** (`https://urs.earthdata.nasa.gov/`) required.
- **Limitations**: Satellite retrievals can underestimate orographic rainfall in steep terrain like Ratnapura/Sinharaja.
- **Workspace Status**: Not yet downloaded locally.

### 8. Open-Meteo Historical Weather API (ERA5 / ERA5-Land)
- **Provider**: Open-Meteo / Copernicus ECMWF Reanalysis (`https://archive-api.open-meteo.com/v1/archive`)
- **Historical Coverage**: 1940 to 5 days prior to present
- **Spatial / Temporal Resolution**: ~9–25 km (ERA5-Land / ERA5), Hourly & Daily
- **Units**: `mm`
- **License & Attribution**: CC-BY 4.0 (*Weather data by Open-Meteo.com*)
- **Registration**: None required for non-commercial research.
- **Limitations**: Reanalysis grid cells smooth localized convective storm peaks.
- **Workspace Status**: Not yet downloaded locally.

### 9. Sri Lanka Historical Disaster Records (DMC / DesInventar / NBRO / Irrigation Dept)
- **Sources**:
  - **DMC / UNDP DesInventar Sri Lanka** (`https://www.desinventar.lk/`): Historical disaster impacts (1974–present) by District, DSD, date, and hazard type.
  - **NBRO** (`https://www.nbro.gov.lk/`): Slope-failure archives and DSD/GN hazard zonation maps.
  - **Department of Irrigation** (`https://irrigation.gov.lk/`): River gauge water-level logs and flood inundation maps for Kalu Ganga.
- **Limitations**: Public portals are often HTML/PDF situation reports rather than standardized machine-readable hourly tables; missing entries represent *unrecorded/unknown* status and must **never** be treated as confirmed negative ("no-disaster") events.
- **Workspace Status**: No local historical disaster files exist in `data/historical/`.

---

## Day 4 Flood Risk Engine Provenance Note
- The Day 4 `FloodRiskEngine` consumes `FeatureVector` (rainfall/terrain) and `HistoricalEventRecord` (verified prior flood records only) without introducing any external unverified dataset.
- All provisional reference scales (`intensity_1h_ref_mm=50.0`, `intensity_3h_ref_mm=90.0`, `accum_24h_ref_mm=150.0`, `accum_72h_ref_mm=250.0`, `api_7d_ref_mm=200.0`) and indicator weights (`0.30 / 0.40 / 0.20 / 0.10`) are **uncalibrated provisional research assumptions**—not official Irrigation Department flood thresholds or NBRO landslide criteria.

---

## Landslide-Relevant Datasets (Day 5 Investigation)

### 10. ISRIC SoilGrids 250m (v2.0)
- **Provider**: ISRIC — World Soil Information (`https://soilgrids.org/`)
- **Spatial / Temporal**: 250 m global grid; static soil property predictions (clay, sand, silt, bulk density, depth to bedrock)
- **License**: CC-BY 4.0
- **Access**: REST API (fair-use ~5 calls/min) or WebDAV/VRT tiles
- **Limitations**: Macro-scale digital soil mapping; ISRIC explicitly advises against local slope/farm-level decisions without ground-truthing. *Not yet downloaded locally.*

### 11. Geological Survey and Mines Bureau (GSMB) Sri Lanka Maps
- **Provider**: GSMB Sri Lanka (`https://www.gsmb.gov.lk/`)
- **Coverage**: 1:100,000 Sheet 16 (Colombo–Ratnapura) & 1:250,000 South-West Quadrant; Highland Complex (charnockites, garnet-sillimanite gneisses/khondalites, quartzites, marbles)
- **License / Access**: Physical/digital purchase via GSMB Cartography Unit (not an open public vector download)
- **Limitations**: Not freely downloadable via open API. *Not locally available in workspace.*

### 12. ESA WorldCover 10m (v100 / v200)
- **Provider**: European Space Agency (`https://esa-worldcover.org/`)
- **Spatial / Temporal**: 10 m global grid; annual baseline years 2020 (v100) and 2021 (v200), 11 UN-FAO land-cover classes
- **License**: CC-BY 4.0
- **Access**: AWS Open Data COGs, Google Earth Engine, Zenodo (`10.5281/zenodo.7254221`)
- **Limitations**: 2020 vs 2021 algorithm differences complicate change detection; 10m grid may miss recent small road-cut clearings. *Not yet downloaded locally.*

---

## Day 6 NBRO Reference Criteria & Evaluation Provenance Update
- Updated NBRO reference threshold checks across `backend/config.py`, `data/reference/official_thresholds.json`, `open_meteo_collector.py`, and `landslide_risk_engine.py` to use **strict greater-than (`>`)** comparisons (`>75 mm/24h` Level 1, `>100 mm/24h` Level 2, `>150 mm/24h` or `>75 mm/1h` Level 3) and preserve `source_url` (`https://www.nbro.gov.lk/`).
- No real historical disaster evaluation datasets exist locally; predictive performance remains **UNVALIDATED**.

---

## Day 9 Interactive GIS Basemap Provenance
- **OpenStreetMap Standard Tiles**: `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (`© OpenStreetMap contributors`, ODbL). Used strictly under OSM tile usage policy with visible map attribution.
- **Study-Area Endpoint**: `GET /api/v1/gis/study-area` serves `data/geo/kalu_ganga_basin.geojson` alongside its `StudyAreaValidator` report (`is_verified_watershed: false`), ensuring the frontend renders it with a dashed outline and explicit unverified labels.

---

## Day 10 Official Disaster Warning Sources
- **DMC (`https://www.dmc.gov.lk/`)**: Flood (`report_type_id=8`) & Landslide (`report_type_id=5`) Joomla PDF archives (`en`, `si`, `ta`), hotline `117`.
- **Department of Irrigation (`https://irrigation.gov.lk/web/index.php?lang=en`)**: Flood warning PDF notices (`Itemid=206&id=35`), `en`/`si`/`ta`, no public JSON API.
- **Department of Meteorology (`https://meteo.gov.lk/`, `https://was.meteo.gov.lk/`)**: CAP 1.2 XML/RSS feeds (`/cap/rss.xml`, `/cap/{lang}/rss.xml`), read-only JSON endpoint (`/api/warnings?lang={lang}`), and PDFs (`en`/`si`/`ta`).
- **NBRO (`https://www.nbro.gov.lk/`)**: District/DSD landslide early-warning PDFs via NBRO & DMC portals (`en`/`si`/`ta`).
- **Current Workspace Status**: `0` verified bulletins stored locally; `GET /api/v1/warnings` returns `[]` honestly until verified bulletins are ingested.

---

## Day 11 Official API Connector Investigation (`was.meteo.gov.lk`)
- **Department of Meteorology Weather Advisory System (WAS)**: `https://was.meteo.gov.lk/api` (`https://was.meteo.gov.lk/api-docs`).
- **Endpoints**: `GET /api/warnings?lang={en|si|ta}` and `GET /api/warnings/changes`.
- **Authentication & Rate Limit**: Backend-only `X-API-Key` header (`METEO_WAS_API_KEY` env var); documented rate limit `120 requests / 60 seconds`; timestamps in `UTC+05:30`.
- **Error Policy**: Missing keys or 401/5xx/network errors raise `MeteoAPIError` and are never treated as evidence that no warnings exist.
