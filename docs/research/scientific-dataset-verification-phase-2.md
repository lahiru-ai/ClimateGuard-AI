# ClimateGuard AI — Comprehensive Scientific Dataset Verification Audit (Phase 2)

> **Audit Date:** 2026-11-29 (17:45 SLST / UTC+05:30)  
> **Study Area:** Kalu Ganga Basin, Sri Lanka (`79.90°E–80.70°E, 6.40°N–6.95°N`)  
> **Mode:** Strictly Read-Only Scientific Verification (zero dataset downloads, zero file/DB/model/API/frontend modifications, zero Git commits)

---

## 1. Executive Summary

Independent programmatic verification of **DesInventar (`2,300` rows)**, **ISRIC SoilGrids 250m v2.0 (`94` acquired + `35` failed layers)**, **Geological data (`GSMB` + `GLiM PANGAEA 788537`)**, **CHIRPS v3.0 daily coverage (`16,739` `rnl` / `10,531` `sat` days)**, and **pure-Python GIS transformations (`EPSG:4326 <-> EPSG:32644`)** establishes:

1. **DesInventar Event Geography Is Strictly Unverified at Point Scale (`0.04%` inside candidate basin):** While `13` of `2,300` rows (`0.57%`) carry coordinates, independent checks against HDX `lka_admin3.geojson` and `lka_adminpoints.geojson` show that **`11` of the `13` are `COORDINATE_PRESENT_LOCATION_UNVERIFIED`** (mostly `FL2008` DSD town centroids, including `2` `Palindanuwara` rows pinned ~25–30 km away at `Kalutara` town `(6.585395, 79.960740)`). Only **`1` record (`Row 1262`, `LA2007`, `Kolombugama(GN)`, `Nivithigala`)** is consistent with an interior candidate-basin locality (`EVENT_POINT_VERIFIED_INSIDE_CANDIDATE_BASIN`), and **`1` (`Row 1263`, `LA1997`, `Weligepola`)** is outside (`EVENT_POINT_VERIFIED_OUTSIDE_CANDIDATE_BASIN`).
2. **DesInventar Record Identity & Dates:** `2,300` rows reflect `443` `POSSIBLY_INDEPENDENT_EVENT`, `1,823` `RELATED_SUBDISTRICT_RECORD`, `5` `EXACT_DUPLICATE`, `1` `POSSIBLE_DUPLICATE`, and `28` `UNRESOLVED_RECORD_IDENTITY`. `2` source dates (`2005-02-30`, `2001-04-31`) are invalid calendar dates, leaving `2,298` valid dates.
3. **CHIRPS v3.0 Temporal Compatibility:** With `rnl` at `16,739/16,740` days (`99.994%`, missing only `1990-01-01` HTTP 404 on WFP S3) and `sat` at `10,531/10,531` available days (`1998–2026`), **`2,267` (`98.65%`)** valid DesInventar dates match `rnl` and **`1,998` (`86.95%`)** match `sat` across event-day and `1d`/`3d`/`7d`/`14d` antecedent windows.
4. **SoilGrids Completeness & Uncertainty Integrity:** All `94` acquired GeoTIFFs share exact `(244, 356)` `EPSG:4326` alignment and `78,057` land pixels; `clay+sand+silt` closes at `1000.0 g/kg` (`999–1001`); `32767 -> -32768` normalized **exact** `8,807` masked ocean/urban pixels across `16` non-SOC uncertainty layers (`140,912` pixels total, `0` valid land pixels lost). All `35` failed combinations trace to upstream ISRIC MapServer tile-read errors (`IReadBlock failed at X=225, Y=59`).
5. **Geology Gap:** `gsmb.gov.lk` publishes `21` `1:100,000` provisional sheets and `1:50,000` Quaternary Sheet 73 (Kalutara) with **zero public GIS downloads**, requiring formal request to GSMB (`info@gsmb.gov.lk`, Pitakotte). `GLiM 0.5°` is `NOT_SCIENTIFICALLY_SUITABLE`.
6. **Independent GIS Math Verified:** `gis_pure_utils.wgs84_to_utm44n` matches an independent **Karney (2011) Krüger n-series** implementation to **`0.000000 m`** (`< 1 µm`), with inverse round-trip error `<= 6.84e-11 deg`.

---

## 2. Scope and Methodology

- Verified all reported numbers directly from raw `.xls`, `.tif`, `.npz`, `.geojson`, `.zip`, and `.json` files using `C:\Python314\python.exe` (`numpy`, `xlrd`, `tifffile`).
- Conducted only read-only metadata HTTP probes (`maps.isric.org` WCS `GetCapabilities`/`GetCoverage` exception inspection, `gsmb.gov.lk` contact/map pages).
- Preserved all existing datasets, manifests, database records, scripts, risk engines, APIs, frontend components, and Git state untouched.

---

## 3. Source Documents Inspected

- [`docs/research/scientific-dataset-quality-audit.md`](file:///d:/ClimateGuard%20AI/docs/research/scientific-dataset-quality-audit.md)
- [`docs/research/desinventar-data-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/desinventar-data-validation-report.md)
- [`docs/research/desinventar-feasibility-investigation.md`](file:///d:/ClimateGuard%20AI/docs/research/desinventar-feasibility-investigation.md)
- [`docs/research/soilgrids-validation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/soilgrids-validation-report.md)
- [`docs/research/geology-data-acquisition-report.md`](file:///d:/ClimateGuard%20AI/docs/research/geology-data-acquisition-report.md)
- [`docs/research/candidate-river-watershed-report.md`](file:///d:/ClimateGuard%20AI/docs/research/candidate-river-watershed-report.md)
- [`docs/research/scientific-integrity-remediation.md`](file:///d:/ClimateGuard%20AI/docs/research/scientific-integrity-remediation.md)
- [`docs/research/chirps-daily-coverage-completion-report.md`](file:///d:/ClimateGuard%20AI/docs/research/chirps-daily-coverage-completion-report.md)
- [`docs/research/dataset-acquisition-master-report.md`](file:///d:/ClimateGuard%20AI/docs/research/dataset-acquisition-master-report.md)

---

## 4. DesInventar Inventory Verification

Direct read of the `10` raw district×hazard `.xls` (BIFF8) files in `data/raw/desinventar/` (acquired from `https://www.desinventar.net/DesInventar/report_excel.jsp`, `countrycode=lka`) and [`desinventar_ratnapura_kalutara_hydro_events.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_ratnapura_kalutara_hydro_events.json) confirms:
- **Exact Record Count:** **`2,300`** rows in both raw `.xls` sum and processed JSON (`Ratnapura = 1,650`, `Kalutara = 650`).
- **Event Categories:** `FLOOD` (`1,570`), `HEAVY RAINS` (`377`), `LANDSLIDE` (`326`), `URBAN FLOOD` (`16`), `LAND SUBSIDENCE` (`11`).
- **Date Span & Validity:** `1974-10-01` to `2019-12-31`; **`2,298`** valid calendar dates and **`2`** invalid source dates (`2005-02-30` in `RA2005` Balangoda HEAVY RAINS; `2001-04-31` in `RA2001` Imbulpe HEAVY RAINS).
- **Coordinates:** **`13`** non-null coordinate pairs (`2,287` missing / `99.43%`).
- **Missing vs Zero:** `report_excel.jsp` preserved `XL_CELL_EMPTY` as `null` (`0` explicit zero coercions in `deaths`, `latitude`, `longitude`, `houses_damaged`, `houses_destroyed`).

---

## 5. Duplicate and Event Identity Analysis

`serial` is a non-unique campaign/disaster-batch identifier (`306` unique values across `2,300` rows; `67` repeated serials span `2,061` rows, led by `FL2008` on `457` rows across `17` dates and `28` DSDs). Mutual-exclusive record-level identity classification across all `2,300` rows:

| Identity Class | Count | % | Representative Verified Examples (Processed Row #, `serial`, `date`, `division`, `location`, `families`) |
|---|---:|---:|---|
| **`RELATED_SUBDISTRICT_RECORD`** | `1,823` | `79.26%` | Row `3` (`142787`, `2019-08-13`, `Kiriella`, `79`); Row `4` (`142784`, `2019-08-13`, `Elapatha`, `101`); Row `5` (`142777`, `2019-08-13`, `Ratnapura`, `442`) |
| **`POSSIBLY_INDEPENDENT_EVENT`** | `443` | `19.26%` | Row `1` (`143803`, `2019-12-05`, `Pelmadulla`, `11`); Row `2` (`142894`, `2019-08-30`, `Ratnapura`, `26`); Row `17` (`139330`, `2017-10-15`, `Elapatha`, `26`) |
| **`UNRESOLVED_RECORD_IDENTITY`** | `28` | `1.22%` | Row `542` (`FL2008`, `2008-05-31`, `Ratnapura`, `division=None`); Row `543` (`FL2010`, `2010-05-02`, `Erattana(GN)`, `deaths=2`); Row `844` (`FL2005`, `2005-11-21`, `division=None`) |
| **`EXACT_DUPLICATE`** | `5` | `0.22%` | Row `288` (`FL2003`, `2003-05-17`, `Godakawela`, `Madampe North(GN)`, `6`); Row `1835` (`FL2008`, `2008-05-31`, `Bulathsinhala`, `Ihala Naragala South(GN)`, `10`) |
| **`POSSIBLE_DUPLICATE`** | `1` | `0.04%` | Row `299` (`FL2003`, `2003-05-17`, `Godakawela`, `Madampe North(GN)`, `6` — shares impact signature with Row `288`, differs on non-core metadata) |

*(No records were deleted or merged; `203` `(date, district, division, event)` groups span `1,221` rows and `149` date-event pairs span multiple DSDs.)*

---

## 6. Event Coordinate Verification

All `13` coordinate-bearing records were tested individually in `EPSG:4326` against Sri Lanka bounds (`5.8–9.9°N, 79.5–82.0°E`), HDX `lka_admin3.geojson` (named DSD polygon), `lka_adminpoints.geojson` (nearest town/GN point), `kalu_ganga_basin.geojson` (AOI), and `kalu_ganga_hydrobasins_l08_candidate.geojson` (`MAIN_BAS=4080049010`):

| Row | `serial` / `date` | District / DSD (`location`) | Lat, Lon | In Named DSD? | In Cand. Basin? | Nearest HDX Admin Pt (Dist) | Strict Audit Classification |
|---:|---|---|---|---|---|---|---|
| `1262` | `LA2007` / `2007-12-25` | Ratnapura / Nivithigala (`Kolombugama(GN)`) | `6.601432, 80.457684` | **Yes** | **Yes** | `Nivithigala` (576 m) | **`EVENT_POINT_VERIFIED_INSIDE_CANDIDATE_BASIN`** |
| `1263` | `LA1997` / `1997-11-06` | Ratnapura / Weligepola (`Weligepola(GN)`) | `6.571806, 80.704808` | **Yes** | No | `Weligepola` (554 m) | **`EVENT_POINT_VERIFIED_OUTSIDE_CANDIDATE_BASIN`** |
| `2202` | `FL2008` / `2008-06-02` | Kalutara / Ingiriya (`None`) | `6.740377, 80.162454` | Yes | Yes | `Ingiriya West` (985 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2203` | `FL2008` / `2008-06-02` | Kalutara / Mathugama (`None`) | `6.521943, 80.113685` | Yes | No | `Mathugama East` (970 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2204` | `FL2008` / `2008-06-02` | Kalutara / Kalutara (`None`) | `6.585395, 79.960740` | Yes | No | `Kalutara South` (402 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` (rep=3) |
| `2205` | `FL2008` / `2008-06-02` | Kalutara / Madurawala (`None`) | `6.626069, 80.102070` | Yes | Yes | `Warakagoda North` (410 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2206` | `FL2008` / `2008-06-01` | Kalutara / Bulathsinhala (`None`) | `6.648747, 80.179137` | Yes | Yes | `Bulathsinhala` (75 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2207` | `FL2008` / `2008-06-01` | Kalutara / Walallavita (`None`) | `6.380555, 80.195876` | Yes | No | `Magurumasvila` (904 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2208` | `FL2008` / `2008-06-01` | Kalutara / Millaniya (`None`) | `6.680515, 80.020655` | Yes | Yes | `Millaniya` (577 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2209` | `FL2008` / `2008-05-31` | Kalutara / Palindanuwara (`None`) | `6.516087, 80.230476` | Yes | Yes | `Kamburawala` (807 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |
| `2210` | `FL2008` / `2008-05-31` | Kalutara / Palindanuwara (`Diggoda(GN)`) | `6.585395, 79.960740` | **No** | No | `Kalutara South` (402 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` (wrong DSD!) |
| `2211` | `FL2008` / `2008-05-31` | Kalutara / Palindanuwara (`Kamburawala(GN)`) | `6.585395, 79.960740` | **No** | No | `Kalutara South` (402 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` (wrong DSD!) |
| `2212` | `FL2004` / `2004-09-25` | Kalutara / Panadura (`None`) | `6.720229, 79.930463` | Yes | No | `Malamulla West` (587 m) | `COORDINATE_PRESENT_LOCATION_UNVERIFIED` |

Remaining `2,287` rows without coordinates: **`1,804` (`78.43%`)** `LOCALITY_REQUIRES_GEOCODING`, **`483` (`21.00%`)** `ADMINISTRATIVE_LOCATION_ONLY`, **`0`** `GEOGRAPHIC_LOCATION_UNKNOWN`.

---

## 7. Administrative Boundary Reconciliation

Verified against HDX `cod-ab-lka` (`2026-01-26`, Survey Department source, validity `2022-08-16` to `2025-10-30`):
- `53` Kalu-region ADM3 DSDs (`32` inside Ratnapura `18` + Kalutara `14`; `21` bordering districts intersecting AOI), `1,337` Ratnapura/Kalutara ADM4 GNDs.
- **Spelling Reconciliation:** DesInventar `Kahawatta` -> `Kahawattha` (`LK9139`); `Opanayaka` -> `Opanayake` (`LK9121`); `Walallavita` -> `Walallawita` (`LK1339`); `Mathugama` -> `Matugama` (`LK1330`). `Kalthota` (`LK9154`, Ratnapura) is present in 2026 COD-AB (`0` DesInventar rows).
- **Why `21/11` Centroid Classification Is Misleading:** Boundary-vertex sampling against candidate HydroBASINS `4080049010` shows **`9`** DSDs wholly inside, **`5`** wholly outside (`Imbulpe`, `Embilipitiya`, `Kolonna`, `Kalthota`, `Beruwala`), and **`18` (`56.3%`) STRADDLING** the watershed divide (e.g., `Godakawela` has `52.8%` of boundary vertices inside yet centroid `False`; `Kalutara` has `36.1%` inside yet centroid `True`).

---

## 8. DesInventar and CHIRPS Temporal Compatibility

Reproduced independently against `data/raw/chirps_v3/` (`rnl = 16,739/16,740` days; `sat = 10,531/16,740` days) across `2,298` valid DesInventar calendar dates (`2` invalid dates excluded):

| Product | Valid Dates | Event-Day | `>=1d` Antecedent | `>=3d` Antecedent | `>=7d` Antecedent | `>=14d` Antecedent | Outside Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| **CHIRPS `rnl`** | `2,298` | **`2,267`** (`98.65%`) | `2,267` | `2,267` | `2,267` | `2,267` | `31` (`1974–1980`) |
| **CHIRPS `sat`** | `2,298` | **`1,998`** (`86.95%`) | `1,998` | `1,998` | `1,998` | `1,998` | `300` (`1974–1997`) |

*Caveat:* DesInventar does not specify whether `Date (YMD)` is disaster onset, peak impact, or reporting date; temporal overlap does not establish rainfall causation or event-site rainfall.

---

## 9. SoilGrids Coverage Matrix

Out of `150` theoretical (`6 properties × 5 depths × 5 statistics`), **`129`** are exposed in ISRIC WCS `GetCapabilities` (`21` unexposed upstream), **`94`** were acquired and validated (`shape=(244, 356)`, `EPSG:4326`, `~0.00225°`, `int16`, `78,057` valid land pixels), and **`35`** failed upstream reads.

*(Cell: `mean | Q0.5 | Q0.05 | Q0.95 | uncertainty`; `A`=Acquired/Validated, `F`=Failed upstream WCS, `-`=Not exposed in `GetCapabilities`)*

| Property (Unit) | `0-5cm` | `5-15cm` | `15-30cm` | `30-60cm` | `60-100cm` |
|---|---|---|---|---|---|
| **`clay`** (`g/kg`) | `- A A A F` | `A F F A A` | `F F A A -` | `A - A A A` | `- F - A A` |
| **`sand`** (`g/kg`) | `A F A A F` | `A - F - A` | `A A F A A` | `A A - A -` | `A A A - F` |
| **`silt`** (`g/kg`) | `F - A A F` | `A A F A A` | `A - F A A` | `A A A A A` | `A - A A A` |
| **`soc`** (`dg/kg`) | `- A A - A` | `F A F A A` | `A A F F A` | `A A A F A` | `F A F A A` |
| **`bdod`** (`cg/cm³`) | `A F - F A` | `A F A A A` | `A A A F A` | `A A - A A` | `F A F A F` |
| **`phh2o`** (`pHx10`) | `A A A A F` | `F A A A A` | `F - A F F` | `A A - A A` | `- A A F A` |

---

## 10. SoilGrids Failed-Combination Investigation

All **`35`** failed requests (`clay`: 6, `sand`: 5, `silt`: 4, `soc`: 7, `bdod`: 7, `phh2o`: 6) were non-destructively re-checked on `maps.isric.org` (`clay_5-15cm_Q0.5`, `sand_0-5cm_Q0.5`, `phh2o_5-15cm_mean`), every single one returning:
`msDrawRasterLayerGDAL_RawMode(): Unable to access file. GDALRasterIO() failed: <layer>.tif, band 1: IReadBlock failed at X offset 225, Y offset 59: TIFFReadEncodedTile() failed.`
This confirms an **upstream ISRIC MapServer/VRT tile-block read failure** (`X=225, Y=59`), not invalid layer IDs, CRS, BBOX, or client timeouts. Note that all `5` `0-5cm` non-SOC `_uncertainty` layers failed upstream, though `Q0.05`/`Q0.95`/`Q0.5` remain available on several depths.

---

## 11. SoilGrids NoData and Uncertainty Validation

Direct pixel-by-pixel comparison of raw vs processed `_uncertainty` TIFFs against the `clay_5-15cm_mean != -32768` land mask (`78,057` land, `8,807` ocean/urban NoData):
- **16 Non-SOC Uncertainty Layers (`bdod`, `clay`, `phh2o`, `sand`, `silt`):** Raw `GEOTIFF_INT16` contained **`8,807`** clamped `32767` pixels each (`140,912` pixels total), matching the `8,807` reference mask pixels **100% (`mask_matches_ref=True`)**; all `78,057` land pixels (`3..61`) remained **bit-for-bit identical (`valid_vals_identical=True`)**.
- **5 `soc` Uncertainty Layers:** Native `-32768` already masked all `8,807` NoData pixels (`raw_32767=0`); valid land pixels (`23..860`) matched `78,057` identically. Zero valid pixels were lost.

---

## 12. Soil Texture and Raster Integrity

All `94` processed GeoTIFFs share exact shape `(244, 356)`, `EPSG:4326`, origin `(79.900001, 6.950002)`, pixel size `~0.00225°`, `int16`, `NoData = -32768`, and `78,057` valid land pixels. At `5-15cm_mean` and `30-60cm_mean`, `clay + sand + silt` closes to `1000.0 g/kg` (`999–1001 g/kg`) across all `78,057` land pixels (excluding the `8,807` ocean/urban mask). ~`59.6%` of AOI land pixels lie inside candidate HydroBASINS `4080049010`.

---

## 13. Geological Data Availability & 14. GSMB Access Requirements

- **GSMB (`gsmb.gov.lk`):** Lists `21` `1:100,000` Geology (Provisional Series) sheets (BGS 1994, AusAID 1999, in-house), `1:50,000` Quaternary sheets (**Kalutara Sheet 73 – 2012**), `1:250,000` South-West Quadrant (2016), and Geochemical Atlas Soil Vol. Env. 1 Sheet 20 (Rakwana–Tangalla 2016). **Zero public GIS downloads exist.**
- **Verified Official Contact:** Geological Survey and Mines Bureau, `569, Epitamulla Road, Pitakotte, Sri Lanka`; Tel `+94-11-2886289 / +94-112 886290`; Fax `+94 (0)11 288 6273`; Hotline `1921`; Email `info@gsmb.gov.lk`; Cartography Unit & Sale Services. Digital GIS availability, academic pricing, and licence terms remain `UNCONFIRMED` pending formal written inquiry enclosing the Kalu Ganga AOI/candidate polygon.
- **GLiM (`PANGAEA 788537`):** `0.5°` grid (`9` cells around AOI) is `NOT_SCIENTIFICALLY_SUITABLE` locally; `1.06 GiB` FileGDB was rightly not downloaded.

---

## 15. Alternative Geological Sources

- **Local/National (Preferred if accessible):** GSMB 1:100,000 Quadrangle maps & 1:50,000 Kalutara Sheet 73; NBRO Landslide Hazard Zonation (1:10,000 / 1:50,000) and geotechnical borehole reports; Cooray (1984/1994) *Geology of Sri Lanka* & peer-reviewed Highland/Vijayan/Wanni structural studies.
- **Global Alternatives (`GLiM v1.0`):** Coarse `0.5°` / `1:3.75M` global background only — **cannot** substitute GSMB local mapping.

---

## 16. Independent GIS Verification (`EPSG:4326 <-> EPSG:32644`)

Because `.venv-gis` `pyproj` C-extensions are blocked by Windows Smart App Control, `gis_pure_utils.wgs84_to_utm44n` (Snyder `e^2`-expansion) was tested against an **independent Karney (2011) Krüger conformal `n`-series + Newton inverse**:

| Test Point (Lon, Lat) | `gis_pure_utils` (E, N m) | Independent Karney (E, N m) | Diff (m) | Inverse Error (deg) |
|---|---|---|---:|---:|
| Central Meridian Equator `(81.0, 0.0)` | `(500000.000, 0.000)` | `(500000.000, 0.000)` | `0.000000` | `0.00e+00` |
| Ratnapura `KG-RAT` `(80.3992, 6.6828)` | `(433596.031, 738724.255)` | `(433596.031, 738724.255)` | `0.000000` | `6.60e-11` |
| Kalutara `KG-KAL` `(79.9607, 6.5854)` | `(385103.740, 728036.186)` | `(385103.740, 728036.186)` | `0.000000` | `6.58e-11` |
| Kalu Ganga AOI SW `(79.90, 6.40)` | `(378347.967, 707551.949)` | `(378347.967, 707551.949)` | `0.000000` | `6.42e-11` |
| Kalu Ganga AOI NE `(80.70, 6.95)` | `(466861.029, 768232.043)` | `(466861.029, 768232.043)` | `0.000000` | `6.84e-11` |

---

## 17. Raster/Vector Compatibility

All raster layers share **`EPSG:4326`**, yet differ sharply in resolution and grid alignment:
- **Copernicus DEM:** `(1980, 2880)`, `~30 m` (`0.000278°`), exact `[79.9, 6.4, 80.7, 6.95]`
- **ESA WorldCover 2021:** `(6600, 9600)`, `~10 m` (`0.0000833°`), exact `[79.9, 6.4, 80.7, 6.95]` (3×3 aligned with DEM)
- **SoilGrids v2.0:** `(244, 356)`, `~250 m` (`~0.00225°`), `[79.900001, 6.399998, 80.699999, 6.950002]`
- **CHIRPS v3.0:** `(16, 21)`, `~5.5 km` (`0.05°`), padded `[79.75, 6.30, 80.80, 7.10]` (`176` strict AOI pixels)
- **Vectors:** HydroRIVERS (`403` lines) and HydroBASINS (`9` polygons) are candidate WGS84 layers; HDX ADM3/ADM4 subsets exist in both `EPSG:4326` and `EPSG:32644` (`0` null geometries).

---

## 18. Flood Research Readiness

| Capability | Status | Evidence |
|---|---|---|
| Historical flood occurrence screening | `READY_WITH_LIMITATIONS` | `1,570` FLOOD + `16` URBAN FLOOD rows (`1974–2019`), DSD-level, `2020–2026` missing |
| Historical rainfall association / Antecedent analysis | `READY_WITH_LIMITATIONS` | CHIRPS `rnl` (`16,739` d) + `sat` (`10,531` d); pentadal disaggregation, not gauge measurements |
| Monthly rainfall climatology | `READY_FOR_EXPLORATORY_RESEARCH` | `550/550` months (`1981–2026-10`) |
| Event-level rainfall reconstruction | `INSUFFICIENT_EVIDENCE` | No Dept. of Meteorology daily rain gauges; `99.43%` DesInventar un-geocoded |
| Hydrological modeling / River-stage validation / Model calibration | `INSUFFICIENT_EVIDENCE` | No Irrigation Dept stage/discharge (`Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula`); GloFAS auth-paused |
| Flood extent validation | `NOT_SCIENTIFICALLY_SUITABLE` | No SAR/optical flood extent polygons; DesInventar lacks inundation boundaries |

---

## 19. Landslide Research Readiness

| Capability | Status | Evidence |
|---|---|---|
| Terrain & Land-cover characterization | `READY_FOR_EXPLORATORY_RESEARCH` | Copernicus `30 m` DEM + WorldCover `10 m` (conflates rainforest/rubber) |
| Soil texture & property characterization | `READY_WITH_LIMITATIONS` | `94` SoilGrids `250 m` ML layers (`0–100 cm`) + uncertainty; `35` WCS failures |
| Historical landslide screening | `READY_WITH_LIMITATIONS` | `326` LANDSLIDE + `11` SUBSIDENCE rows (`1974–2019`), only `2` consistent GN coords |
| Geological characterization | `NOT_SCIENTIFICALLY_SUITABLE` | No GSMB `1:100,000` GIS; `GLiM 0.5°` wholly inadequate |
| Rainfall-trigger analysis / Slope susceptibility / Geotechnical validation / Calibration | `INSUFFICIENT_EVIDENCE` | No NBRO GPS/polygon landslide inventory, no saprolite depth/cohesion/`phi'`, no `1:10k/50k` NBRO zonation |

---

## 20. Research Gap and Priority Matrix

| Research Gap | Missing Evidence | Gap Category | Scientific Impact | Recommended Action | Priority |
|---|---|---|---|---|---|
| River stage & discharge | Irrigation Dept `Ratnapura`, `Ellagawa`, `Millakanda`, `Putupaula` series | Institutional access | Blocks hydrological calibration & flood-stage validation | Formal request / MoU with Dept. of Irrigation Hydrology Division | **P0 (Critical)** |
| Observed daily rain gauges | Dept. of Meteorology station rainfall (`1981–present`) | Institutional access | Blocks CHIRPS/IMERG bias correction & local IDF thresholds | Formal request to Dept. of Meteorology Research Division | **P0 (Critical)** |
| Geotechnical landslide inventory & zonation | NBRO GPS/polygon landslide inventory & `1:10k/50k` hazard maps | Institutional access | Blocks landslide validation & slope-trigger thresholds | Formal research request to NBRO | **P0 (Critical)** |
| Local bedrock & Quaternary geology | GSMB `1:100,000` sheets & Kalutara `1:50,000` Sheet 73 GIS | Institutional access | Blocks lithological susceptibility | Formal inquiry to GSMB (`info@gsmb.gov.lk`, Pitakotte) | **P1 (High)** |
| Satellite & Reanalysis gated archives | NASA IMERG V07 & Copernicus GloFAS v4.0/v5.0 | Available, auth-gated | Blocks independent cross-checks | User configures Earthdata `_netrc` & EWDS `.cdsapirc` | **P1 (High)** |
| Post-2019 disasters & GN geocoding | DMC `2020–2026` DataCards + verified GN/locality geocoding | Institutional + QA | Leaves `2020–2026` unbenchmarked & `99.4%` un-geocoded | Request DMC post-2019 dump; geocode against COD-AB ADM4 | **P2 (Medium)** |

---

## 21. Limitations and Unresolved Questions

- `desinventar.lk:8081` (`144,175` DataCards through `2026`) remains inaccessible via HTTP 500 JDBC error.
- `35` SoilGrids WCS layers fail on `maps.isric.org` (`IReadBlock` `X=225, Y=59`); direct WebDAV tile extraction was not attempted in this read-only audit.
- `1990-01-01` CHIRPS `rnl` is missing on WFP S3 (`404`); `data.chc.ucsb.edu` timed out during follow-up.
- GSMB digital GIS vector pricing/licensing and whether Survey Dept has an official Kalu Ganga watershed shapefile remain `UNCONFIRMED`.

---

## 22. Reproducibility Information

All numbers in this report were computed read-only using `C:\Python314\python.exe` against [`data/raw/`](file:///d:/ClimateGuard%20AI/data/raw/), [`data/processed/`](file:///d:/ClimateGuard%20AI/data/processed/), [`data/manifests/`](file:///d:/ClimateGuard%20AI/data/manifests/), and [`gis_pure_utils.py`](file:///d:/ClimateGuard%20AI/backend/scripts/gis_pure_utils.py).

---

## 23. Final Scientific Conclusions

ClimateGuard AI now possesses a well-documented, integrity-verified **exploratory research foundation** (`550` months + `16,739` `rnl` / `10,531` `sat` days CHIRPS v3, `2,300` DesInventar records, `94` SoilGrids layers, `10 m` WorldCover, `30 m` DEM, and `cod-ab-lka` ADM0–ADM4). However, **calibrated flood-stage forecasting and slope-scale landslide prediction remain scientifically unsupported** until institutional Sri Lankan gauge, geotechnical, NBRO inventory, and GSMB geological datasets are acquired.
