# Copernicus CEMS GloFAS Historical Validation & Access Status Report (Dataset H)

## 1. Acquisition Status: `ACCESS_REQUIRES_AUTHENTICATION`
Metadata and licence constraints for **Copernicus CEMS GloFAS Historical (`cems-glofas-historical`)** were inspected from public EWDS STAC endpoints, and data retrieval was **paused without attempting bypass**:

- **Public STAC Metadata Endpoint:** `https://ewds.climate.copernicus.eu/api/catalogue/v1/collections/cems-glofas-historical` -> `HTTP 200`
- **Unauthenticated Execution Probe:** `POST https://ewds.climate.copernicus.eu/api/retrieve/v1/processes/cems-glofas-historical/execution` -> `HTTP 401` (`{"type":"permission denied","title":"permission denied","status":401,"detail":"authentication required","instance":"https://ewds.climate.copernicus.eu/api/retrieve/v1/processes/cem`)
- **Local EWDS Credentials Present:** `~/.cdsapirc`: `False`, `CDSAPI_KEY`/`ECMWF_DATASTORES_KEY`: `False`

## 2. Public Metadata Verified
- **Title:** River discharge and related historical data from the Global Flood Awareness System
- **DOI:** `10.24381/cds.a4fdd6b9`
- **Temporal Extent in Public STAC:** `['1979-01-01T00:00:00+00:00', '2026-11-25T00:00:00+00:00']`
- **Versions Exposed:** Operational `version_4_0` & Pre-operational `version_5_0` (LISFLOOD model, `consolidated` & `intermediate`, Daily 24h mean)
- **Resolution & Unit:** `0.05° × 0.05°` (~5.5 km), `river_discharge_in_the_last_24_hours` in `m^3/s`
- **Licence:** `CEMS-FLOODS datasets licence`

## 3. Essential Scientific Caveats Documented Ahead of Any Retrieval
1. **Modelled Reanalysis, NOT Observed Gauge Data:** GloFAS is LISFLOOD hydrological model output forced by ERA5 meteorological fields. It must **never** be labelled or presented as observed Sri Lanka Irrigation Department river discharge or water level.
2. **Grid-Routing (`upArea`) Verification Requirement:** Prior to analyzing extracted GloFAS pixels against Ratnapura (~600 km^2 upstream), Ellagawa, or Putupaula (~2,600+ km^2), candidate grid cells must be matched using GloFAS static upstream drainage area (`upArea`) rather than nearest coordinate alone, because 0.05° river networks can shift confluence pixels by 1–2 grid cells.

## 4. Exact User Action Required to Resume Acquisition
1. Register/log in at `https://ewds.climate.copernicus.eu/`.
2. Open `https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical` -> Download tab -> accept the **CEMS-FLOODS datasets licence**.
3. Save your EWDS URL & API token in `%USERPROFILE%\.cdsapirc` (do not commit to Git) and run a subsetted `[north=7.0, west=79.85, south=6.35, east=80.75]` API retrieval over priority flood years/climatology.
