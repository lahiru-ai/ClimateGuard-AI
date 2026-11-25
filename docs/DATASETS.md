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

### 2. Copernicus DEM GLO-30 / SRTM 30m *(Pending Day 2 Ingestion)*
- **Provider**: European Space Agency (ESA) / Airbus / NASA
- **URL**: https://spacedata.copernicus.eu/
- **License**: Copernicus Open Access License
- **Tier**: `remote_estimate`
- **Spatial Resolution**: 30 meters
- **Current Day 1 Status**: Not yet ingested locally. Day 1 `ElevationService` uses an explicit analytical terrain proxy (`is_synthetic_proxy=True`) until Day 2 DEM raster processing.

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
