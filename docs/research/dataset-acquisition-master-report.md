# ClimateGuard AI — Master Dataset Acquisition & Scientific Validation Report (Kalu Ganga Basin)

> **Scope & Research Disclaimer:** ClimateGuard AI is a flood and landslide research intelligence prototype for the Kalu Ganga basin, Sri Lanka — **not** an operational public early-warning service. Existing application code, risk weights, thresholds, API endpoints, frontend UI, `data/weather.db`, Copernicus DEM, and candidate HydroSHEDS layers were left strictly unmodified during this acquisition cycle.

## 1. Executive Summary
Across the 10 priority dataset categories (**A–J**), all openly accessible scientific datasets required to upgrade the Kalu Ganga research foundation were downloaded, integrity-verified, AOI-clipped, projected/formatted for GIS use, and documented:
- **`ACQUIRED_VALIDATED` (2):** ESA WorldCover 2021 v200 (`N06E078` 10 m) and Official Sri Lanka Administrative Boundaries (Survey Dept via HDX `cod-ab-lka`, ADM0–ADM4 + UTM 44N subsets); plus **CHIRPS v3.0** (`1981–2026` 550-month baseline + `2003, 2016–2026` daily `rnl` & `sat` separately) validated `ACQUIRED_VALIDATED` with `ACQUIRED_WITH_LIMITATIONS` scientific suitability due to pentadal disaggregation.
- **`ACQUIRED_WITH_LIMITATIONS` (3):** DesInventar (`countrycode=lka`, **2,300** Ratnapura/Kalutara hydro events `1974–2019` via `.xls` null-preserving export while `desinventar.lk:8081` returned HTTP 500 MySQL error), ISRIC SoilGrids 250m v2.0 (WCS quantiles/central/uncertainty layers; modelled ML output), and Geology (open `PANGAEA 788537` 0.5° GLiM reference demonstrating coarse global inadequacy; marked `NOT_SCIENTIFICALLY_SUITABLE` locally pending GSMB 1:100,000 sheets).
- **`ACCESS_REQUIRES_AUTHENTICATION` (2 — Paused Without Bypass):** NASA GPM IMERG V07 (`GPM_3IMERGDF.07`, Earthdata Login HTTP 302/401) and Copernicus CEMS GloFAS Historical (`cems-glofas-historical`, EWDS HTTP 401 + CEMS-FLOODS licence).
- **`SOURCE_IDENTIFIED` Institutional Requests Required (2):** Sri Lanka Official Meteo/Irrigation Gauges (`meteo.gov.lk`, `irrigation.gov.lk`, `hmis.gov.lk`) and DMC/NBRO Bulk Historical Disaster & Landslide Archives (`dmc.gov.lk`, `nbro.gov.lk`, `realtimerainfallmap.nbri.lk`).

## 2. Complete Inventory & Status Summary
| Category | Acquisition Status | Scientific Suitability | Resolution | CRS |
|---|---|---|---|---|
| A. Historical Disaster Events | `ACQUIRED_WITH_LIMITATIONS` | `ACQUIRED_WITH_LIMITATIONS` | Administrative Division (DSD, ADM3 equivalent); event-level DataCards | Admin-level (Province -> District -> DSD Division) + optional point WGS84 (`EPSG:4326`) where recorded |
| B. Historical Rainfall (Satellite + Station Blend) | `ACQUIRED_VALIDATED` | `ACQUIRED_WITH_LIMITATIONS` | 0.05 deg x 0.05 deg (~5.5 km at Kalu Ganga latitude 6.7 deg N) | EPSG:4326 (WGS 84 Geographic Grid) |
| C. Satellite Precipitation (Cross-Check) | `ACCESS_REQUIRES_AUTHENTICATION` | `ACCESS_REQUIRES_AUTHENTICATION` | 0.10 deg x 0.10 deg (~11.1 km at Kalu Ganga latitude 6.7 deg N), Daily (00:00-23:59 UTC) | EPSG:4326 (WGS 84 Geographic Grid) |
| D. Land Cover (10 m) | `ACQUIRED_VALIDATED` | `ACQUIRED_VALIDATED` | 10 m nominal (0.000083333 deg) | EPSG:4326 (WGS 84 Geographic Grid, 1/12000 deg ~ 10 m) |
| E. Soil Properties & Uncertainty (250 m) | `ACQUIRED_VALIDATED` | `ACQUIRED_WITH_LIMITATIONS` | 0.00225 deg (~250 m nominal) | EPSG:4326 (WGS 84 WCS reprojection from native EPSG:152160 Interrupted Goode Homolosine) |
| F. Geology & Lithology | `ACQUIRED_WITH_LIMITATIONS` | `NOT_SCIENTIFICALLY_SUITABLE` | 0.5 deg (~55.5 km) for GLiM PANGAEA 788537 (~1:3,750,000 vector source); 1:100,000 needed from GSMB | EPSG:4326 (GLiM 0.5-deg ASCII grid) |
| G. Official Administrative Boundaries | `ACQUIRED_VALIDATED` | `ACQUIRED_VALIDATED` | Survey Department cadastral/administrative polygons (ADM0 National, ADM1 Province, ADM2 District, ADM3 DSD, ADM4 Grama Niladhari Division) | EPSG:4326 (raw GeoJSONs); EPSG:32644 WGS 84 / UTM Zone 44N (processed Kalu Ganga working copies) |
| H. Global Modelled River Discharge | `ACCESS_REQUIRES_AUTHENTICATION` | `ACCESS_REQUIRES_AUTHENTICATION` | 0.05 deg x 0.05 deg (~5.5 km), Daily 24h mean river discharge (LISFLOOD hydrological model) | EPSG:4326 (WGS 84 Geographic Grid) |
| I. Official Meteo & Irrigation Gauge Data | `SOURCE_IDENTIFIED` | `SOURCE_IDENTIFIED` | Daily / sub-daily point rain gauge totals & river stage/discharge gauge stations (e.g., Ratnapura, Ellagawa, Millakanda, Putupaula) | Point gauge station WGS84 / national grid coordinates (when provided with institutional release) |
| J. Official Disaster & Landslide Inventories | `SOURCE_IDENTIFIED` | `SOURCE_IDENTIFIED` | Bulletin/event level (DMC situation PDFs) & point/polygon landslide inventories (NBRO formal archive) | Admin DSD/GND or landslide site point coordinates (institutional NBRO inventory) |

*(Full machine-readable metadata & checksums reside in [`data/manifests/`](file:///d:/ClimateGuard%20AI/data/manifests/) and [`dataset-acquisition-master-matrix.csv`](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-master-matrix.csv).)*

## 3. Pre-Existing Workspace & Protected File Integrity Verification
All baseline assets audited prior to Stage 2 remain 100% intact (`data/weather.db` SHA-256 baseline match = `True`):

| Protected File | Size (Bytes) | Verified SHA-256 |
|---|---:|---|
| `data/weather.db` | 430,080 | `98b537e2bc6635a07110479ae89e87746a78c66f3a4ea64b28b206855bb88d29` |
| `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson` | 115,441 | `d71b5c0e466a45c16acf1c30ddffe35d6db964cad90610bad781cfaee4ca387b` |
| `data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson` | 488,113 | `ab6729e52c5ec715045f7fc19f4229c076a41feb9fed25da17531ce91ba28af2` |
| `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif` | 2,995,555 | `74c8e6a977714030250e9ad9fcd6e0945494a421fb60ebb34e59b37f7aa3de8b` |
| `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E080_00_DEM.tif` | 47,653,237 | `bfa222f4daa21161409146061c752439eefdb3c6b16264799a25dae9f8f8655f` |
| `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` | 43,025,640 | `17afdcbf5618a717b1377b3c21c4551bf6dd873987d13a97f2d1c269dd5ba44f` |
| `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json` | 415 | `11d838c741266730402295194c3853cce002ab4e2f20600607be3222db32abce` |
| `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif` | 19,879,048 | `bf084a3285bd5d6415911e1a60faff9395770b44505e7b37dcc548c475adb9ac` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c.zip` | 34,308,015 | `878c56bb4253a7c86273dbf5babb0b7093d344f8448d71163b88605860074c16` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.dbf` | 3,556,011 | `9ab3cfea88968af8958a703c9b6b28ec77386667cba06863a4fd301806faa665` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.prj` | 219 | `514d90b133d45328d2d8a70e74c01e5cddc18196b90fff7cf818f0f381a11673` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.sbn` | 278,324 | `0f0e0426c53eb8f9738e21e7bcc6483583051ab948167e1efa9b975c568d0e02` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.sbx` | 15,068 | `7f1eb5b1df79b306c715fb2cc7de5db639efa363ad9540a6469e209c6c00e8ee` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.shp` | 83,669,308 | `eb54a8060e7220f3f54d2143a1f59d349d17f7bafc28f2d95bea94421e3acd16` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.shp.xml` | 3,595 | `6f50ca810466c263b07ddaf462176505424c9c6411b5b55e87035dafb1ef752a` |
| `data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.shx` | 231,356 | `31df6904922f44f6c981d0b13ac091de4678bf4770d03e1c3f58b2f6c889fbdf` |
| `data/geo/rivers/raw/HydroRIVERS_v10_as_shp.zip` | 90,510,995 | `29780b0a75f90024f22e7e2029e5e3045f7325cda0528db65c5cc4c864b98525` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.dbf` | 147,183,259 | `676f21c0ffa68f4655d21263067e57a99f05608a03db20cbdd5a3d1904d325ff` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.prj` | 145 | `a02a27b1d1982c8516d83398e85a3c8b1aef1713c13ef4d84d7bde17430c07c4` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.sbn` | 12,055,780 | `7335a4e6d72abe4ce2572cd1099fdb9798582ca39d51508d55fdc31e765cf2ec` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.sbx` | 182,788 | `489f64c2adf5eb8c5981e8125fb69cfa4ca65f0b96cf457f31b6ea9f6742f0d6` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp` | 207,445,068 | `827e03a8e419b9578d5f246bcce1c93de1a0bd561a9f572fe84606c5d36d31fa` |
| `data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shx` | 11,431,772 | `c2627246c48acddb2a9b748964d3e7cbe39b5fdd0c94cbd480f6644a707a6654` |
| `data/reference/official_thresholds.json` | 3,995 | `917afa066f96e373abcef18a3967df25c0e16dcf5fe4553a6f6a063ad20958ae` |

## 4. Historical Disaster Records — Dataset A (`desinventar-lka-ratnapura-kalutara`)
- **Report:** [`desinventar-data-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/desinventar-data-validation-report.md)
- **Summary:** Official UNDRR Sendai (`countrycode=lka`) extracted 2,300 events (`1974-10-01` to `2019-12-31`: `1,650` Ratnapura, `650` Kalutara) using `report_excel.jsp` (preserving empty cells rather than `report_spreadsheet.jsp` which silently converts missing SQL values to `0`). All chunks matched `results.jsp` total hits 1:1. Post-2020 coverage on national DMC `desinventar.lk:8081` is blocked by an upstream server Tomcat/MySQL `CommunicationsException`.

## 5. Historical Rainfall — Dataset B (`chirps-v3-0-daily-final-and-monthly`) & Dataset C (`nasa-gpm-imerg-v07-daily-final`)
- **CHIRPS v3.0 Report:** [`chirps-v3-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/chirps-v3-validation-report.md)
- **IMERG V07 Report (`ACCESS_REQUIRES_AUTHENTICATION`):** [`imerg-v07-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/imerg-v07-validation-report.md)
- **Key Provenance Separation:** CHIRPS v3.0 daily `rnl` (ERA5-disaggregated) and `sat` (IMERG-Late-V07-disaggregated) share identical pentadal/monthly gauge-blended totals (`README-CHIRPSv3.0.txt` / `daily/final/readme.txt`) and are maintained in separate columns/layers, never merged or substituted for NASA IMERG V07 or Department of Meteorology rain gauges.

## 6. Land Cover — Dataset D (`esa-worldcover-2021-v200-n06e078`)
- **Report:** [`worldcover-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/worldcover-validation-report.md)
- **Summary:** Raw `ESA_WorldCover_10m_2021_v200_N06E078_Map.tif` (`36000 × 36000`) clipped to Kalu Ganga AOI (`6600 × 9600`, `63.36M` pixels, `0` NoData, `0` unexpected classes): `86.83%` Tree cover (including rubber/agroforestry), `4.96%` Permanent water bodies (including coastal margin inside bbox), `3.49%` Grassland, `2.64%` Built-up, `1.79%` Cropland.

## 7. Soil Properties & Uncertainty — Dataset E (`isric-soilgrids-250m-v2-kalu-ganga`)
- **Report:** [`soilgrids-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/soilgrids-validation-report.md)
- **Summary:** Acquired multi-depth SoilGrids 250m v2.0 GeoTIFFs (`clay`, `sand`, `silt`, `soc`, `bdod`, `phh2o` across `0–100 cm`) via ISRIC WCS 1.0.0 with `Q0.05`, `Q0.95`, `Q0.5`, `mean`, and `uncertainty` bands preserved. Explicitly flagged as global ML predictions unsuitable as local laboratory geotechnical borehole data.

## 8. Geology & Lithology — Dataset F (`sri-lanka-geology-gsmb-and-glim`)
- **Report:** [`geology-data-acquisition-report.md`](file:///d:/ClimateGuard%20AI/docs/research/geology-data-acquisition-report.md)
- **Summary:** GSMB Sri Lanka (`gsmb.gov.lk`) lists 21 printed 1:100,000 provisional geology sheets without public GIS downloads. Coarse global GLiM 0.5° (`PANGAEA 788537`) spans only ~9 grid cells around Kalu Ganga (`NOT_SCIENTIFICALLY_SUITABLE` for local slope lithology); `1.06 GiB` FileGDB was intentionally not downloaded.

## 9. Official Administrative Boundaries — Dataset G (`hdx-cod-ab-lka-admin-boundaries`)
- **Report:** [`administrative-boundaries-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/administrative-boundaries-validation-report.md)
- **Summary:** Survey Department-sourced HDX `cod-ab-lka` (2026-01-26) downloaded and validated (`lka_admin0..4`), extracting **53** Kalu-Ganga/Ratnapura/Kalutara ADM3 DSDs (`EPSG:4326` and `EPSG:32644` UTM Zone 44N) and **1,337** ADM4 GNDs.

## 10. Hydrological Reanalysis — Dataset H (`cems-glofas-historical-v4-v5`)
- **Report:** [`glofas-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/glofas-validation-report.md)
- **Summary:** EWDS STAC metadata (`1979–2026-11-25`, `v4.0`/`v5.0` LISFLOOD `0.05°`) verified; execution paused cleanly at `HTTP 401` (`ACCESS_REQUIRES_AUTHENTICATION`). Explicit requirement documented to verify `upArea` routing alignment and never equate GloFAS reanalysis with Irrigation Department gauge flow.

## 11. Official Station & Institutional Archives — Datasets I & J
- **Gauges Report:** [`official-gauge-data-acquisition-report.md`](file:///d:/ClimateGuard%20AI/docs/research/official-gauge-data-acquisition-report.md)
- **Disaster/Landslide Report:** [`official-disaster-reference-acquisition-report.md`](file:///d:/ClimateGuard%20AI/docs/research/official-disaster-reference-acquisition-report.md)
- **Summary:** `meteo.gov.lk`, `irrigation.gov.lk`, `hmis.gov.lk`, `dmc.gov.lk`, and `nbro.gov.lk` verified live; no open bulk historical machine-readable datasets exist. Structured acquisition checklists provided for formal RTI / research requests (Ratnapura, Ellagawa, Millakanda, Putupaula gauges; NBRO 1:10k/50k hazard polygons & landslide inventory; DMC 2020–2026 situation tables).

## 12. Cross-Dataset Spatial & Event Validation Results
### 12.1 DesInventar Hydro Events (`2016–2019`) vs. CHIRPS v3 Daily `rnl` and `sat`
- **Overlapping DesInventar Event Rows Verified:** `460`
- **Events with 3-day Antecedent AOI Max >= 20 mm:** `rnl = 418`, `sat = 441`

| Event Date | District / DSD | Hazard | Families Affected | `rnl` 1d Max (mm) | `sat` 1d Max (mm) | `rnl` 3d Max Sum (mm) | `sat` 3d Max Sum (mm) |
|---|---|---|---:|---:|---:|---:|---:|
| 2017-05-26 | Kalutara / Bulathsinhala | FLOOD | 15098 | 39.1016 | 183.6194 | 180.25 | 425.87 |
| 2003-05-19 | Ratnapura / Elapatha | LANDSLIDE | 2218 | 24.6834 | 0.4984 | 109.63 | 174.91 |
| 2003-05-17 | Ratnapura / Ratnapura | FLOOD | 3061 | 49.5595 | 168.2252 | 193.41 | 319.51 |
| 2017-05-24 | Ratnapura / Kuruvita | LANDSLIDE | 5778 | 49.3274 | 55.5528 | 141.54 | 101.76 |
| 2018-05-20 | Ratnapura / Elapatha | FLOOD | 2305 | 76.4228 | 145.0466 | 144.15 | 213.31 |
| 2003-05-20 | Ratnapura / Ratnapura | LANDSLIDE | 350 | 18.4613 | 3.5841 | 78.54 | 10.27 |
| 2018-10-06 | Kalutara / Mathugama | FLOOD | 1470 | 50.9358 | 160.4377 | 122.96 | 305.89 |
| 2016-05-15 | Kalutara / Bulathsinhala | FLOOD | 1415 | 170.5343 | 181.1205 | 361.07 | 371.68 |
| 2003-05-06 | Kalutara / Mathugama | FLOOD | 195 | 54.0767 | 71.4201 | 101.44 | 123.04 |
| 2016-05-16 | Ratnapura / Kiriella | FLOOD | 997 | 140.8765 | 63.3422 | 414.13 | 334.84 |
| 2003-05-31 | Ratnapura / Kalawana | LANDSLIDE | 111 | 3.3552 | 15.4305 | 11.77 | 29.14 |
| 2003-05-18 | Ratnapura / Ratnapura | LANDSLIDE | None | 35.3912 | 6.1839 | 169.94 | 260.17 |

### 12.2 Official ADM3 DSDs vs. Candidate HydroBASINS `4080049010` & Approximate AOI
Notice why administrative district filtering alone cannot proxy watershed hydrology: out of **32** official Ratnapura/Kalutara DSDs, **21** have centroids inside the candidate HydroBASINS basin/approximate AOI (`1610` DesInventar events), whereas **11** peripheral Ratnapura/coastal DSDs sit primarily outside the basin boundary (`662` events, e.g., Walawe-draining Embilipitiya/Kolonna):

| District | Peripheral DSD (P-Code) | Area (km^2) | DesInventar Events |
|---|---|---:|---:|
| Kalutara | Panadura (`LK1303`) | 45.379 | 45 |
| Kalutara | Beruwala (`LK1324`) | 73.48 | 28 |
| Kalutara | Matugama (`LK1330`) | 138.805 | 46 |
| Kalutara | Walallawita (`LK1339`) | 211.521 | 45 |
| Ratnapura | Imbulpe (`LK9115`) | 254.812 | 144 |
| Ratnapura | Balangoda (`LK9118`) | 183.309 | 204 |
| Ratnapura | Godakawela (`LK9142`) | 152.005 | 41 |
| Ratnapura | Weligepola (`LK9145`) | 197.861 | 34 |
| Ratnapura | Embilipitiya (`LK9148`) | 388.51 | 42 |
| Ratnapura | Kolonna (`LK9151`) | 177.709 | 33 |
| Ratnapura | Kalthota (`LK9154`) | 97.558 | 0 |

## 13. Python Geospatial Environment & Reader Findings
- During local inspection, `.venv-gis` C-extension wheels (`numpy`/`pyogrio`/GDAL) failed or hung under Windows Smart App Control policy. All validation, GeoTIFF predictor-2/3 decoding, HTTP Range COG extraction, UTM Zone 44N projection, and Excel/GeoJSON verification therefore ran reliably via `C:\Python314\python.exe` with pure-Python packages (`tifffile`, `pyshp`, `openpyxl`, `xlrd`, `numpy 2.5.3`) implemented in [`gis_pure_utils.py`](file:///d:/ClimateGuard%20AI/backend/scripts/gis_pure_utils.py) and tested under `pytest`.

## 14. Dataset Limitations & Non-Equivalence Matrix
1. **DesInventar != Complete Empirical Truth:** Ends at 2019-12-31 (`desinventar.net`); reporting bias across decades; coordinates mostly missing.
2. **CHIRPS v3 != Rain Gauges:** 0.05° (~5.5 km) daily values are ERA5 (`rnl`) or IMERG (`sat`) pentadal disaggregations.
3. **SoilGrids != Local Boreholes:** Global 250 m ML quantile predictions with non-trivial uncertainty; omits deep saprolite/soil-water mechanics.
4. **GLiM 0.5° != Local Lithology:** ~55 km cells unsuitable for Kalu Ganga landslide susceptibility (`NOT_SCIENTIFICALLY_SUITABLE`).
5. **GloFAS != Measured River Discharge:** LISFLOOD reanalysis (`ACCESS_REQUIRES_AUTHENTICATION`); cannot replace Irrigation Department rating curves.

## 15. Readiness Assessment for ClimateGuard AI Prototype
| Research Function | Current Data Readiness | Blocking Gap |
|---|---|---|
| Hydro-basin & admin DSD/GND spatial overlay | **Ready** (`cod-ab-lka` + `HydroBASINS`/`HydroRIVERS` candidate) | Survey Dept / Irrigation official basin shapefile verification |
| Multi-decade rainfall climatology & event screening | **Ready** (`CHIRPS v3` monthly 1981–2026 + daily `rnl`/`sat` 2003, 2016–2026) | Dept of Meteorology daily gauge calibration & IMERG Earthdata token |
| Historical flood/landslide incidence benchmarking | **Partial** (`DesInventar` 1974–2019 in Ratnapura/Kalutara) | `desinventar.lk` 2020–2026 fix & NBRO spatial landslide polygons |
| Land cover & surface soil contrasts | **Ready** (`WorldCover 2021 10 m` + `SoilGrids 250 m` with uncertainty) | GSMB 1:100,000 geology + NBRO soil depth/geotechnical parameters |
| Hydrological stage-discharge modeling | **Not Yet Ready** | Irrigation Dept gauges (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`) + GloFAS EWDS access |

## 16. Next Recommended Scientific & User Actions
1. **User Authentication Unblocks (Immediate):** Configure NASA Earthdata `_netrc`/`EARTHDATA_TOKEN` for **IMERG V07** (Dataset C) and EWDS `~/.cdsapirc` + CEMS-FLOODS licence acceptance for **GloFAS Historical** (Dataset H).
2. **Institutional Requests (High Priority):** Submit official academic/research requests to **Department of Meteorology**, **Department of Irrigation**, **NBRO**, **DMC**, and **GSMB** using the checklists in the I, J, and F reports.
3. **Targeted Expansion (Optional Later):** Fetch earlier CHIRPS v3 daily COGs (`1981–2015` excluding already-cached `2003`) using `backend/scripts/acquire_chirps_v3.py --daily-years ...` cleanly per year.
