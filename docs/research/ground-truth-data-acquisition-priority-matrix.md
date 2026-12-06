# Ground-Truth Data Acquisition Priority Matrix (Kalu Ganga Basin)

**Plan Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Scope:** Research planning and institutional data acquisition roadmap to close empirical validation gaps for ClimateGuard AI.  
**Machine-Readable Register:** [`ground-truth-acquisition-register.json`](file:///d:/ClimateGuard%20AI/data/manifests/ground-truth-acquisition-register.json)

---

## 1. Audit of Existing Data Inventory (Strict Evidence Classification)

None of the currently acquired datasets constitute local physical hydrometeorological ground truth:

| Existing Dataset | Evidence Type | Ground Truth? | Current Status & Coverage |
|---|---|---|---|
| **CHIRPS v3.0 (`rnl` & `sat`)** | Satellite / Reanalysis-Disaggregated Estimate | **No** | `PUBLICLY_AVAILABLE` (`16,740` `rnl` days `1981–2026-10`; `10,531` `sat` days `1998–2026-10`; `0.05°`) |
| **Open-Meteo NWP** | Modelled NWP Forecast/Analysis | **No** | `PUBLICLY_AVAILABLE` (live `72h` past + `24h` forecast; `data/weather.db` stale `2026-11-26`) |
| **Copernicus DEM GLO-30** | Satellite Radar DSM + Derived D8/TWI | **No** | `PUBLICLY_AVAILABLE` (`~30.8 m` Kalu Ganga AOI; elevation/slope verified, D8/TWI unvalidated) |
| **HydroSHEDS (HydroRIVERS / HydroBASINS)** | Derived Candidate Hydrography | **No** | `PUBLICLY_AVAILABLE` (`~500 m` candidate layers; not official Survey/Irrigation boundary) |
| **ESA WorldCover 2021 v200** | Satellite-Derived Land Cover | **No** | `PUBLICLY_AVAILABLE` (`10 m`, 2021 epoch, Kalu Ganga AOI) |
| **ISRIC SoilGrids 250m v2.0** | Global ML-Predicted Soil Properties | **No** | `PUBLICLY_AVAILABLE` (`94/129` WCS layers acquired; `35` failed upstream) |
| **DesInventar (`lka`)** | Administrative Historical Disaster Records | **No** (Impact archive) | `PUBLICLY_AVAILABLE` (`2,300` rows `1974–2019`; `6` verified inside-basin coords, `1,014` GN matches) |
| **HDX COD-AB (`lka`)** | Official Administrative Boundaries | **No** (Map reference) | `PUBLICLY_AVAILABLE` (`1,337` GNs, `32` DSDs in Ratnapura & Kalutara) |
| **Official Reference Thresholds** | Static Advisory Criteria | **No** (0 time series) | `PUBLICLY_AVAILABLE` (NBRO & Irrigation static thresholds JSON) |

---

## 2. Prioritized Institutional & Auxiliary Acquisition Matrix

| Priority | Institution / Source | Dataset Name | Required Variables | Spatial & Temporal Coverage | Resolution & Format | Access & Auth | Licensing | Status | Scientific Importance & Validation Role | Expected Limitations |
|---|---|---|---|---|---|---|---|---|---|---|
| **P0** | **Department of Irrigation** (`irrigation.gov.lk`, `hmis.gov.lk`) | Kalu Ganga River Stage, Rating Curves, Discharge & Official Basin GIS | Stage (`m`/`ft`), discharge (`m³/s`), rating curves, zero-gauge datum, official watershed/river GIS | Ratnapura, Ellagawa, Millakanda, Putupaula (`2003–present` / `1981–present`) | Point stations + vector GIS; Daily/sub-daily; `CSV`, `Shapefile`/`GeoJSON` | Formal written / RTI request (`RTI_01_english.pdf`); no bulk API | Govt. of Sri Lanka academic/RTI terms | `REQUEST_REQUIRED` | **Critical:** Only source for flood-stage calibration, D8/TWI validation, and official basin boundary | Datum shifts, rating-curve updates, missing telemetry gaps |
| **P0** | **Department of Meteorology** (`meteo.gov.lk`) | Daily `08:30 SLST` & Sub-Daily Rain Gauge Observations | `rain_mm`, station `lat/lon/elev`, QC/trace flags, missing codes | Kalu Ganga & adjacent stations (`1981–present`) | Point stations; Daily (`08:30 SLST`) + sub-daily if available; `CSV` | Formal data request (`info@meteo.gov.lk`); no open bulk CSV | Subject to Meteo Dept. research/data fees | `REQUEST_REQUIRED` | **Critical:** Bias-corrects CHIRPS v3.0 (`0.05°`) & Open-Meteo; validates storm peaks | `08:30 SLST` day boundary differs from UTC; sparse high-elevation gauges |
| **P0** | **NBRO — LRRMD** (`nbro.gov.lk`) | Historical Landslide Inventory & `1:10k`/`1:50k` Hazard Zonation | Event `lat/lon`/polygon, failure date, type, trigger, antecedent rain, zonation class | Ratnapura & Kalutara Districts (multi-decade to present) | Point/polygon + `1:10k`/`1:50k` GIS; `GeoJSON`/`Shapefile`/`CSV` | Formal institutional request; web tiles preview-only | Restricted govt. GIS; research MoU | `REQUEST_REQUIRED` | **Critical:** Enables slope-scale landslide ROC/PR validation & separates natural vs. cut-slope failures | Reporting completeness skewed to populated corridors |
| **P1** | **DMC** (`dmc.gov.lk`, `desinventar.lk`) | Post-2019 Disaster Records (`2020–2026`) & Pre-2020 QA Reconciliation | Incident date, DSD/GND, GPS if any, hazard, impacts, situation report PDFs | Ratnapura & Kalutara (`2020–2026` + QA of `373` ambiguous / `134` unresolved rows) | DSD/GND + point; `CSV`/`XLS`/`PDF` | Formal request (`directormrd@dmc.gov.lk`); `desinventar.lk:8081` HTTP 500 | Public/govt. attribution | `ACCESS_BLOCKED` / `REQUEST_REQUIRED` | **High:** Unblocks temporal holdout (`2020–2026`) and resolves `6` duplicate-flagged rows | Sub-DSD GPS coordinates may still be sparse |
| **P1** | **GSMB** (`gsmb.gov.lk`) | `1:100,000` Provisional Geology & `1:50,000` Kalutara Sheet 73 | Lithology units, faults, lineaments, metamorphic foliation, metadata | Kalu Ganga Basin sheets (1995–2016+) | `1:100k`/`1:50k`/`1:250k`; `Shapefile`/`GeoTIFF`/print | Formal map purchase / research request (`info@gsmb.gov.lk`) | Commercial/academic map licence | `REQUEST_REQUIRED` | **High:** Replaces unsuitable `0.5°` GLiM v1.0 for landslide susceptibility | Vector GIS may require digitization from raster sheets |
| **P2** | **NASA GES DISC** | GPM IMERG V07 Daily Final (`GPM_3IMERGDF.07`) | `precipitation`, `randomError`, `HQprecipitation` | Kalu Ganga AOI (`2000-06-01` to present) | `0.10°` (`~11.1 km`), Daily UTC; `NetCDF-4` | NASA Earthdata Login (`_netrc` / token) | NASA Earth Science Open Policy | `AUTHENTICATION_REQUIRED` | **Medium:** Independent satellite cross-check for CHIRPS `sat`/`rnl` | `~11.1 km` grid smooths orographic peaks; `~3.5 mo` latency |
| **P2** | **ECMWF / Copernicus EWDS** | CEMS GloFAS Historical Discharge (`v4.0`/`v5.0`) | `dis24` (`m³/s`), `upArea` | Kalu Ganga AOI (`1979–present`) | `0.05°` (`~5.5 km`), Daily; `NetCDF`/`GRIB` | EWDS account + `.cdsapirc` + licence acceptance | CEMS-FLOODS licence | `AUTHENTICATION_REQUIRED` | **Medium:** Modelled LISFLOOD discharge cross-check | Modelled reanalysis, **not** physical gauge discharge |

---

## 3. Prioritized Acquisition Roadmap

1. **Phase A (Immediate — Auth & Portal Unblocking):** Configure NASA Earthdata (`_netrc`) and Copernicus EWDS (`.cdsapirc`) for IMERG V07 & GloFAS v4.0/v5.0; submit **DMC** request for `2020–2026` incident tables.
2. **Phase B (Core Ground-Truth Requests — P0):** Submit formal requests to **Department of Irrigation** (stage/discharge/official GIS) and **Department of Meteorology** (`08:30 SLST` rain gauges) to unblock hydrological and rainfall calibration.
3. **Phase C (Landslide & Geology Requests — P0/P1):** Submit formal requests to **NBRO** (verified landslide GPS/polygons & zonation) and **GSMB** (`1:100,000` & `1:50,000` Sheet 73 geology).
