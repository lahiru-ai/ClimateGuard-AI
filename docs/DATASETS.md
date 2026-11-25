# Datasets & Lineage: ClimateGuard AI

## Strict Data Ethics & Lineage Principles
- **No invented datasets or simulated disaster history.**
- Every external dataset is documented with source URL, provider organization, license, and spatial/temporal resolution.
- Measured physical values are strictly distinguished from numerical model estimates and algorithmic predictions.

---

## Dataset Register

### 1. Open-Meteo Weather API
- **Provider**: Open-Meteo GmbH / ECMWF & DWD assimilation
- **URL**: https://open-meteo.com/
- **License**: CC-BY 4.0 / Open Access
- **Tier**: `remote_estimate`
- **Spatial Resolution**: ~11 km (0.1° grid)
- **Temporal Resolution**: Hourly & Daily
- **Variables**: Precipitation (mm), Rain sum, Soil Moisture (0-1cm, 1-3cm, 3-9cm, 9-27cm), Temperature (2m).

### 2. Copernicus DEM GLO-30 / SRTM 30m
- **Provider**: European Space Agency (ESA) / Airbus / NASA
- **URL**: https://spacedata.copernicus.eu/
- **License**: Copernicus Open Access License
- **Tier**: `remote_estimate`
- **Spatial Resolution**: 30 meters
- **Variables**: Elevation (meters above sea level), derived slope (degrees), aspect.

### 3. NBRO Landslide Early Warning Rainfall Criteria
- **Provider**: National Building Research Organisation (NBRO), Sri Lanka
- **URL**: https://www.nbro.gov.lk/
- **License**: Sri Lanka Official Disaster Public Information
- **Tier**: `official_advisory`
- **Spatial Resolution**: Divisional Secretariat Division (DSD) level
- **Thresholds**:
  - Alert Level 1 (Yellow / Watch): 24h rainfall $\ge 75\text{ mm}$
  - Alert Level 2 (Amber / Warning): 24h rainfall $\ge 100\text{ mm}$
  - Alert Level 3 (Red / Evacuate): 24h rainfall $\ge 150\text{ mm}$ or 72h rainfall $\ge 200\text{ mm}$

### 4. Irrigation Department River Gauge Stages
- **Provider**: Hydrology Division, Department of Irrigation, Sri Lanka
- **URL**: https://irrigation.gov.lk/
- **License**: Official Government Hydrological Baseline
- **Tier**: `measured`
- **Spatial Resolution**: Sensor Point Locations (Ratnapura, Ellagawa, Putupaula, Millakanda, Magura, Kalutara)
- **Variables**: Alert, Minor Flood, Major Flood, and Critical Flood water levels (m).

### 5. Administrative Boundaries (Districts and DSDs)
- **Provider**: UN OCHA HDX / Survey Department of Sri Lanka
- **URL**: https://data.humdata.org/dataset/cod-ab-lka
- **License**: CC BY-IGO
- **Tier**: `remote_estimate`
- **Spatial Resolution**: Vector administrative polygons.
