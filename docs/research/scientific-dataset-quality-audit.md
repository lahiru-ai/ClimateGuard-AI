# ClimateGuard AI — Comprehensive Scientific Dataset Quality Audit (Kalu Ganga Basin)

> **Audit Date:** 2026-11-29 (14:40 SLST / UTC+05:30)  
> **Study Area:** Kalu Ganga Basin, Sri Lanka (`79.90°E–80.70°E, 6.40°N–6.95°N`)  
> **Classification:** Strictly Read-Only Scientific Audit (no datasets downloaded, no files altered, no models/weights/APIs modified)

---

## 1. Executive Summary

Independent programmatic verification of the **CHIRPS v3.0**, **DesInventar**, **ISRIC SoilGrids 250m v2.0**, and **Geology (GSMB / GLiM)** dataset groups confirms that the core numeric claims in the acquisition manifests are reproducible, while surfacing **four critical scientific caveats** that constrain immediate downstream modeling:

1. **CHIRPS v3.0 Daily Completeness (`25.82%` of 1981–2026 Calendar):** **[Verified]** Monthly AOI coverage is complete (`550` months, `1981-01` to `2026-10`), and daily `rnl` and `sat` files contain `4,322` error-free daily grids each (`2003` + `2016-01-01..2026-10-31`) with ultra-tight native `float32` monthly conservation (`<= 0.000063 mm`, vs `<= 0.0006 mm` reported after CSV 4-decimal rounding). However, **34 historical years (`1981–2002` and `2004–2015`, 12,418 days)** are missing locally; all 34 are available as `rnl` on UCSB, whereas `sat` only starts in `1998` (`1981–1997` permanently unavailable as `sat`). Daily `rnl` vs `sat` correlation is `r = 0.7841` (`MAE = 5.5145 mm/day`), confirming that monthly agreement does **not** prove daily storm-timing accuracy.
2. **DesInventar Quality & Geographic Limits:** **[Verified]** `2,300` hydro-meteorological records (`1,650` Ratnapura, `650` Kalutara) are present via UNDRR `report_excel.jsp` (preserving empty cells apart from zeros), spanning `1974-10-01` to `2019-12-31`. However: **(a)** `2` source dates are impossible calendar dates (`2005-02-30`, `2001-04-31`), leaving `2,298` valid calendar dates; **(b)** `serial` is a non-unique campaign/year code (`FL2008` appears on `457` rows across `28` DSDs), while conservative impact+location duplicate pairs total `3` groups (`6` rows); **(c)** **only `13` of `2,300` records (`0.57%`) carry coordinates** (`6` inside, `7` outside candidate HydroBASINS `4080049010`), and at least `2` `Palindanuwara` rows reuse Kalutara town coordinates; **(d)** `1,838` (`79.98%`) of valid-date records fall outside local CHIRPS daily coverage (`460` match with full `>=14`-day antecedent windows).
3. **SoilGrids Completeness & Upstream Read Failures:** **[Verified]** All `94` acquired GeoTIFFs align identically (`(244, 356)`, `EPSG:4326`, `78,057` valid land pixels = `89.86%`, `10.14%` ocean/urban mask), `clay+sand+silt` closes at `1000.0 g/kg` (`999–1001 g/kg`), and `_uncertainty` normalization (`32767 -> -32768`) dropped zero valid pixels (observed uncertainty range `6–860`). However, **`35` WCS layers failed upstream ISRIC MapServer GDAL reads**, leaving gaps in `Q0.05`/`Q0.5`/`Q0.95`/`mean`/`uncertainty` coverage, and SoilGrids represents global ML topsoil predictions rather than local boreholes or soil moisture.
4. **Geology Unsuitability:** **[Verified]** GSMB Sri Lanka (`gsmb.gov.lk`) lists 21 1:100,000 provisional sheets, 1:50,000 Quaternary sheets (including Kalutara Sheet 73), and 1:250,000 maps with **zero public GIS downloads**. The `PANGAEA 788537` GLiM `0.5°` grid (`9` cells around Kalu Ganga) is **`NOT_SCIENTIFICALLY_SUITABLE`** for local landslide lithology.

---

## 2. Audit Scope and Restrictions

This audit adhered strictly to read-only rules:
- Zero files downloaded into `D:\ClimateGuard AI`.
- Zero edits to raw/processed datasets, manifests, SQLite `weather.db`, acquisition scripts, risk engines, weights, thresholds, API routes, frontend components, or Git history.
- Only read-only metadata HTTP requests (`data.chc.ucsb.edu` directory listings, `gsmb.gov.lk` HTML page verification) and in-memory Python/NumPy/GeoTIFF/JSON/CSV verification (`C:\Python314\python.exe`, `gis_pure_utils.py`) were executed.
- Exactly one new Markdown deliverable created: [`docs/research/scientific-dataset-quality-audit.md`](file:///d:/ClimateGuard%20AI/docs/research/scientific-dataset-quality-audit.md).

---

## 3. Existing Dataset Inventory

| Group | Raw Files | Processed Files | Manifest | Key Verified Paths |
|---|---:|---:|---|---|
| **CHIRPS v3.0** | `27` | `5` | [chirps-v3-manifest.json](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-manifest.json) | `data/raw/chirps_v3/{monthly_aoi,daily_rnl_aoi,daily_sat_aoi}/`, `data/processed/chirps_v3/chirps_v3_daily_rnl_vs_sat_aoi.csv` |
| **DesInventar** | `13` | `3` | [desinventar-manifest.json](file:///d:/ClimateGuard%20AI/data/manifests/desinventar-manifest.json) | `data/raw/desinventar/*.xls`, `data/processed/desinventar/desinventar_ratnapura_kalutara_hydro_events.{csv,json}` |
| **SoilGrids 250m v2.0** | `94` | `94` (+`2` summary) | [soilgrids-manifest.json](file:///d:/ClimateGuard%20AI/data/manifests/soilgrids-manifest.json) | `data/raw/soilgrids/*.tif`, `data/processed/soilgrids/*.tif`, `soilgrids_validation_summary.json` |
| **Geology (GSMB/GLiM)** | `3` (ZIP + 2 extracted) | `1` | [geology-manifest.json](file:///d:/ClimateGuard%20AI/data/manifests/geology-manifest.json) | `data/raw/geology/PANGAEA_788537_glim_wgs84_0point5deg.zip`, `data/processed/geology/geology_gsmb_glim_assessment.json` |
| **Supporting Context** | WorldCover, COD-AB, DEM, HydroSHEDS | Subsets & GeoJSONs | Existing manifests | `data/geo/kalu_ganga_basin.geojson`, `data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson`, `data/processed/administrative_boundaries/` |

---

## 4. CHIRPS Daily Temporal Completeness

Independent inspection of `data/raw/chirps_v3/` `.npz` archives (padded grid `(16, 21)`, `EPSG:4326`, `0.0500000007°`, `nodata = -9999.0`, strict AOI `79.90°E–80.70°E, 6.40°N–6.95°N` = **`176` pixels**) against a full 1981-01-01 through 2026-10-31 calendar (**`16,740` days**):

| Metric | CHIRPS Monthly | CHIRPS Daily `rnl` | CHIRPS Daily `sat` | Verification |
|---|---:|---:|---:|---|
| **Earliest Observation** | `1981-01` | `2003-01-01` | `2003-01-01` | **[Verified]** |
| **Latest Observation** | `2026-10` | `2026-10-31` | `2026-10-31` | **[Verified]** |
| **Actual Records / Days** | `550` months | `4,322` days | `4,322` days | **[Verified]** |
| **Unique Dates / Duplicates** | `550` / `0` dupes | `4,322` / `0` dupes | `4,322` / `0` dupes | **[Verified]** |
| **Calendar Completeness (1981–2026-10)** | `100.0%` (`550/550` mo) | `25.82%` (`4,322/16,740` d) | `25.82%` (`4,322/16,740` d) | **[Verified]** |
| **Complete Years (100% of days)** | `45` (`1981–2025`) + `2026` (`10/12` mo) | `11` (`2003`, `2016–2025`) + `2026` (`304/304` finalized d) | `11` (`2003`, `2016–2025`) + `2026` (`304/304` finalized d) | **[Verified]** |
| **Partial Years** | `2026` (Final through Oct) | `0` unintended partial years (`2026` complete to Oct 31 cutoff) | `0` unintended partial years (`2026` complete to Oct 31 cutoff) | **[Verified]** |
| **Missing Years (`0` files)** | `0` | **`34` years** (`1981–2002`, `2004–2015`) | **`34` years** (`1981–2002`, `2004–2015`) | **[Verified]** |
| **Negative / NoData Pixels in AOI** | `0` / `0` | `0` / `0` (min `0.0000`, max `253.6448 mm/d`) | `0` / `0` (min `0.0000`, max `264.5883 mm/d`) | **[Verified]** |

- **File-size & readability check:** All `12` `rnl` yearly `.npz` files (`321,341–413,488` B) and `12` `sat` yearly `.npz` files (`287,133–361,303` B) loaded cleanly with zero read errors (`2026` is smaller purely because it spans Jan–Oct = `304` days). All products verified are **Final** (`daily/final/{rnl,sat}/cogs/`), not `prelim/`.

---

## 5. CHIRPS Monthly/Daily Consistency

Recomputed independently on native `float32` `.npz` arrays over the `176` strict AOI pixels across all **`142`** overlapping months:
- **`rnl` vs Monthly Product:** Max absolute monthly difference = **`0.000054 mm`** (`2021-07`: daily sum `468.3315` vs monthly `468.3315`), median = `0.000009 mm`, max relative diff = **`0.00001%`**.
- **`sat` vs Monthly Product:** Max absolute monthly difference = **`0.000063 mm`** (`2017-09`: daily sum `415.5275` vs monthly `415.5274`), median = `0.000008 mm`, max relative diff = **`0.00002%`**.
- **Explanation of `0.0006 mm` discrepancy in prior report:** **[Verified]** Prior `chirps-v3-validation-report.md` summed `4`-decimal-rounded CSV strings (`30 days * ~0.00002 mm`), creating up to `0.0006 mm` rounding drift. On raw `float32` grids, mass conservation holds to `< 0.00007 mm`.
- **Daily `rnl` vs `sat` Comparison (`4,322` days):** Pearson `r` = **`0.7841`**, MAE = **`5.5145 mm/day`**, RMSE = **`9.3886 mm/day`**. **[Verified]**
- **Scientific Interpretation:** Daily CHIRPS v3 has **no daily station blending** (`daily_final_readme.txt`); both `rnl` (ERA5-disaggregated) and `sat` (IMERG-Late-V07-disaggregated) are rescaled to sum identically to the CHIRPS v3 pentadal/monthly gauge-blended total (`mm/day` vs `mm/month`). Thus monthly mass closure is a **by-construction mathematical identity**, NOT proof of daily rainfall timing accuracy. Independent Sri Lanka Dept. of Meteorology daily rain-gauge validation remains mandatory for flood-peak reconstruction and antecedent thresholds.

---

## 6. Missing Rainfall Years and Acquisition Feasibility

Read-only inspection of `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/{rnl,sat}/cogs/` confirms:
- **`rnl` official archive:** `46` year directories (`1981`–`2026`).
- **`sat` official archive:** `29` year directories (`1998`–`2026`).

| Year Block | `rnl` Official | `sat` Official | Monthly Official | Local `rnl` / `sat` Files | Missing Days Each | Official Evidence & Feasibility | Recommended Action |
|---|---|---|---|---:|---:|---|---|
| **1981–1997** (17 yrs) | Available (`1981..1997`) | **Not Available** (pre-TRMM/IMERG) | Available (acquired) | `0` / `0` | `6,209` | UCSB `sat/cogs/` starts `1998`; `rnl/cogs/` starts `1981` | Acquire `rnl` only if pre-1998 daily disaggregation is needed |
| **1998–2002** (5 yrs) | Available | Available | Available (acquired) | `0` / `0` | `1,826` | Both `rnl/cogs/` and `sat/cogs/` verified present | Fetch via `acquire_chirps_v3.py --daily-years 1998,1999,2000,2001,2002` |
| **2003** (1 yr) | Available | Available | Available (acquired) | `365` / `365` | `0` | Acquired & verified | Complete |
| **2004–2015** (12 yrs) | Available | Available | Available (acquired) | `0` / `0` | `4,383` | Both `rnl/cogs/` and `sat/cogs/` verified present; overlaps 1,000+ DesInventar rows | High-priority batch fetch via `acquire_chirps_v3.py --daily-years 2004..2015` |
| **2016–2025** (10 yrs) | Available | Available | Available (acquired) | `3,653` / `3,653` | `0` | Acquired & verified (includes 2016, 2017, 2018, 2021, 2024 floods) | Complete |
| **2026** (to Oct 31) | Final through Oct | Final through Oct | Final through Oct | `304` / `304` | `0` (finalized) | Nov 2026 not finalized until ~3rd week of Dec 2026 | Re-run 2026 later after monthly finalization |

---

## 7. DesInventar Record Inventory

Independent verification of `data/raw/desinventar/*.xls` (`10` district×hazard exports + `3` pilot files) and `data/processed/desinventar/desinventar_ratnapura_kalutara_hydro_events.json`:
- **Total Records:** **`2,300`** (`Ratnapura = 1,650`, `Kalutara = 650`) **[Verified]**.
- **Raw Date String Range:** `1974-10-01` to `2019-12-31` (`2,300` ISO strings, but **`2` invalid calendar dates** -> `2,298` valid calendar dates).
- **Identifiers:** `serial` (`0` missing, **`306` unique values** — NOT a unique row ID!), `clave` (`973` populated, `267` unique values — only captured from HTML page 1 of `report.jsp`, overwritten in dict where `serial` repeated).
- **Primary Sources:** `Ds Office` (`1,054`), `EOC` (`381`), `ASD` (`118`), `EOC/ Ds Office` (`57`), `DDMCU-Ratnapura` (`35`), `DDMCU-Kalutara` (`30`), `DMC EOC` (`21`), missing (`38`).
- **Causes:** Missing (`1,709`, `74.3%`), `Rain` (`559`), `Cutting Failure` (`15`), `Rock Fall` (`10`), `Flood` (`3`), `Cyclone`/`Failure`/`Human Behavior` (`1` each).
- **National Portal Status:** `desinventar.lk:8081` (`144,175` DataCards listed through 2026) failed query requests with HTTP 500 Tomcat/MySQL `CommunicationsException`, so `2020–2026` remains missing.

---

## 8. DesInventar Duplicate and Event Classification Assessment

1. **Duplicate / Related-Event Classification (`2,300` records):**
   - **Exact duplicate `serial`:** `67` serials span `2,061` rows (`FL2008` = `457` rows across `17` dates & `28` DSDs; `FL2003` = `228` rows). **[Verified]** `serial` is a campaign/disaster-batch identifier, **not** a duplicate row indicator.
   - **Exact impact+location+DSD+date duplicates (`duplicate_review_flag`):** **`3` groups (`6` rows)** — conservative true duplicate candidates requiring manual review before exclusion.
   - **Same `(date, district, division, event)` with differing locations/impacts:** **`203` groups (`1,221` rows)** — predominantly sub-DSD village/GN-level DataCards within a single DSD on one storm day (must **not** be auto-merged without GN/location verification).
   - **Multi-DSD regional disasters (same date + event spanning `>=2` DSDs):** **`149` date-event pairs** — expected multi-DSD footprint of basin-wide monsoon storms.
2. **Disaster Classification Consistency (`1974–2019`):**
   - Recorded categories: `FLOOD` (`1,570`), `HEAVY RAINS` (`377`), `LANDSLIDE` (`326`), `URBAN FLOOD` (`16`), `LAND SUBSIDENCE` (`11`). Zero blank categories.
   - Sharp reporting regime shift in **2000s (`1,608` rows = `69.9%` of entire dataset)** vs `1970s` (`29`), `1980s` (`111`), `1990s` (`248`), `2010s` (`304`), reflecting DesInventar retro-digitization and DMC/EOC institutionalization rather than physical hazard stationarity.
   - `FLOOD` does not distinguish riverine overbank flooding from local pluvial/drainage flooding (`URBAN FLOOD` only appears `16` times), and `LANDSLIDE` includes `15` `Cutting Failure` and `10` `Rock Fall` records not purely rainfall-triggered.

---

## 9. DesInventar Missing-Value Assessment

Verified directly from JSON (`None` vs explicit `0`):

| Field | Missing Count | Missing % | Explicit `0` | Non-Zero Populated |
|---|---:|---:|---:|---:|
| `serial` (Event/Batch ID) | `0` | `0.00%` | `0` | `2,300` |
| `clave` (Internal DB ID) | `1,327` | `57.70%` | `0` | `973` |
| `date_ymd` (ISO string; `2` invalid cal.) | `0` | `0.00%` | `0` | `2,300` (`2,298` valid) |
| `event` (Disaster type) | `0` | `0.00%` | `0` | `2,300` |
| `district` | `0` | `0.00%` | `0` | `2,300` |
| `division` (DSD) | `28` | `1.22%` | `0` | `2,272` |
| `location` (Locality / GN text) | `492` | `21.39%` | `0` | `1,808` |
| `latitude` / `longitude` | `2,287` | **`99.43%`** | `0` | `13` |
| `deaths` | `2,160` | `93.91%` | `0` | `140` |
| `injured` | `2,230` | `96.96%` | `0` | `70` |
| `families_affected` | `444` | `19.30%` | `0` | `1,856` |
| `indirectly_affected` | `443` | `19.26%` | `0` | `1,857` |
| `directly_affected` | `2,300` | `100.00%` | `0` | `0` |
| `houses_damaged` | `1,672` | `72.70%` | `0` | `628` |
| `houses_destroyed` | `1,977` | `85.96%` | `0` | `323` |
| `losses_usd` / `losses_local` | `2,300` | `100.00%` | `0` | `0` |
| `source` | `38` | `1.65%` | `0` | `2,262` |

*(Note: `report_excel.jsp` preserved `XL_CELL_EMPTY` as `null` everywhere, with `0` explicit zeros — proving no blank-to-zero corruption occurred in the pipeline.)*

---

## 10. DesInventar Geographic Validity

Strict classification of all `2,300` records without substituting DSD centroids for missing event points:

| Strict Geographic Class | Record Count | % of Total | Audit Evidence |
|---|---:|---:|---|
| `EVENT_POINT_VERIFIED_INSIDE_CANDIDATE_BASIN` | **`6`** | `0.26%` | Valid Sri Lanka coords inside candidate HydroBASINS `4080049010` (`Nivithigala`, `Ingiriya`, `Madurawala`, `Bulathsinhala`, `Millaniya`, `Palindanuwara`) |
| `EVENT_POINT_VERIFIED_OUTSIDE_CANDIDATE_BASIN` | **`7`** | `0.30%` | Valid Sri Lanka coords outside candidate `4080049010` (`Weligepola`, `Mathugama`, `Kalutara`, `Walallavita`, `Panadura`, plus **2 `Palindanuwara` rows pinned to Kalutara town center `(6.5854, 79.9607)`**) |
| `LOCALITY_REQUIRES_GEOCODING` | **`1,804`** | `78.43%` | No coordinates; has `location` text (GN/village/road) requiring verified geocoding |
| `ADMINISTRATIVE_LOCATION_ONLY` | **`483`** | `21.00%` | No coordinates and no `location` text; only District/DSD (`28` lack DSD too, having District only) |
| `GEOGRAPHIC_LOCATION_UNKNOWN` | **`0`** | `0.00%` | Every record has at least `District` |

**Critical Basin Finding:** Only **`0.57%` (`13/2,300`)** of records are geocoded, and even among those 13, `FL2008` Kalutara coordinates largely reflect **DSD/district town centroids** rather than exact flood/landslide GPS points. Furthermore, `11` of `32` Ratnapura/Kalutara DSDs (`662` events) have centroids outside the candidate HydroBASINS watershed (e.g. Walawe-draining `Balangoda`, `Embilipitiya`, `Kolonna`). **District/DSD records cannot be treated as verified Kalu Ganga basin events without GN/locality geocoding and an authoritative Survey/Irrigation watershed boundary.**

---

## 11. Event-to-Rainfall Temporal Matching

Evaluating strictly valid calendar dates (`2,298` of `2,300`; excluding `2005-02-30` and `2001-04-31`) separately against local CHIRPS v3 daily `rnl` and `sat` (`2003`, `2016–2026`):

| Temporal Alignment Metric | CHIRPS `rnl` | CHIRPS `sat` | Notes |
|---|---:|---:|---|
| Valid Calendar Event Dates | `2,298` | `2,298` | `2` invalid dates excluded (`RA2005`, `RA2001`) |
| Exact Event Date Available | **`460`** (`20.02%`) | **`460`** (`20.02%`) | All within `2003` and `2016–2019` |
| `>= 1`-day Antecedent Available | **`460`** | **`460`** | Zero edge-of-year boundary losses |
| `>= 3`-day Antecedent Available | **`460`** | **`460`** | — |
| `>= 7`-day Antecedent Available | **`460`** | **`460`** | — |
| `>= 14`-day Antecedent Available | **`460`** | **`460`** | — |
| Outside Local Daily CHIRPS Coverage | **`1,838`** (`79.98%`) | **`1,838`** (`79.98%`) | Falls in `1974–2002` and `2004–2015` |

*(No predictive skill metrics are computed from this alignment; `rnl` and `sat` remain separate.)*

---

## 12. SoilGrids Completeness Matrix

Actual verified inventory: **`94`** raw GeoTIFFs and **`94`** normalized processed GeoTIFFs (`150` theoretical `6 props × 5 depths × 5 stats` slots; `129` listed in WCS `GetCapabilities`, `94` downloaded, **`35` failed upstream ISRIC MapServer GDAL reads**, `21` not exposed in `GetCapabilities`).

*(Cell format: `Q0.05 | Q0.5 | Q0.95 | mean | uncertainty`, where `A` = Acquired, `F` = Failed upstream WCS, `-` = Absent from GetCapabilities)*

| Property | `0-5cm` | `5-15cm` | `15-30cm` | `30-60cm` | `60-100cm` |
|---|---|---|---|---|---|
| **`clay`** | `A A A - F` | `F F A A A` | `A F A F -` | `A - A A A` | `- F A - A` |
| **`sand`** | `A F A A F` | `F - - A A` | `F A A A A` | `- A A A -` | `A A - A F` |
| **`silt`** | `A - A F F` | `F A A A A` | `F - A A A` | `A A A A A` | `- A A A A` |
| **`soc`** | `A A - - A` | `F A A F A` | `F A F A A` | `A - F A A` | `F A A F A` |
| **`bdod`** | `F - F A A` | `A F A A A` | `A A F A A` | `- A A A A` | `F A A F F` |
| **`phh2o`** | `A A A A F` | `A A A F A` | `A - F F F` | `- A A A A` | `A A F - A` |

---

## 13. SoilGrids Numerical and Uncertainty Validation

- **Spatial Alignment & Valid Pixels:** **[Verified]** All `94` processed GeoTIFFs share identical shape `(244, 356)` (`86,864` total pixels), `EPSG:4326`, origin `(79.900001, 6.950002)`, resolution `~0.00225°`, `NoData = -32768`, and **`78,057` valid land pixels** (`10.14%` ocean/urban mask) consistently across all `94` layers.
- **NoData Normalization (`32767 -> -32768`):** **[Verified]** Across all acquired `_uncertainty` layers, valid pixel values span **`6` to `860`** (`max_overall = 860 << 32767`). Zero valid uncertainty pixels were misclassified as NoData.
- **Particle-Size Closure (`clay + sand + silt`):** **[Verified]** At `5-15cm_mean` and `30-60cm_mean` (`78,057` pixels each), `sum` ranges from `999.0` to `1001.0 g/kg` with mean **`1000.0 g/kg`**.
- **Scientific Distinction:** SoilGrids 2.0 values are **static Quantile Random Forest predictions** trained on global WoSIS profiles (`0–100 cm`). They are **not** local geotechnical laboratory measurements, **not** dynamic soil moisture, **not** soil saturation, and **not** deep saprolite hydraulic conductivity or shear strength.

---

## 14. Geological Data Availability

| Attribute | GSMB Sri Lanka (`gsmb.gov.lk`) | GLiM v1.0 (`PANGAEA 788537` / `LiMW_GIS 2015`) |
|---|---|---|
| **Authoritative Status** | National Statutory Authority (GSMB Act) | Global Academic Compilation (Hartmann & Moosdorf 2012) |
| **Scale / Resolution** | `1:100,000` (21 provisional sheets: BGS 1994, AusAID 1999, in-house); `1:50,000` Quaternary (**Kalutara Sheet 73**); `1:250,000` SW Quadrant (2016) | `0.5°` ASCII grid (`~55.5 km`, `9` cells around AOI) / `1:3,750,000` global FileGDB (`1.06 GiB`, **not downloaded**) |
| **Public GIS Download** | **None (`0` GIS files on `gsmb.gov.lk`)** **[Verified]** | Open (`PANGAEA 788537` `36.6 KB` ZIP acquired) |
| **Suitability** | Required for local lithology/faults/landslide zoning | **`NOT_SCIENTIFICALLY_SUITABLE`** for local slope stability |
| **Action Required** | Formal purchase/research request to GSMB Cartography Unit for Ratnapura, Kalutara (Sheet 73), Panadura–Horana, and Rakwana–Alutgama vector/GIS sheets | Keep solely as excluded global reference |

---

## 15. Cross-Dataset Compatibility

| Dataset | Native Scale / Resolution | CRS | Temporal Span | Compatibility Constraint |
|---|---|---|---|---|
| **Copernicus GLO-30 DEM** | `~30 m` (`0.000278°`) | `EPSG:4326` | Static | Elevation/slope baseline |
| **ESA WorldCover 2021** | `~10 m` (`0.000083°`) | `EPSG:4326` | 2021 epoch | Tree cover conflates rainforest & rubber/tea agroforestry |
| **ISRIC SoilGrids v2.0** | `~250 m` (`0.00225°`) | `EPSG:4326` | Static ML | Coarse 250 m ML predictions; 35 failed WCS bands |
| **CHIRPS v3.0** | `~5.5 km` (`0.05°`) | `EPSG:4326` | Monthly `1981–2026`; Daily `2003, 2016–2026` | ~275x coarser linearly than 20 m / 500x coarser than 10 m; daily timing modelled |
| **HDX COD-AB Admin** | Cadastral polygons | `EPSG:4326` & `32644` | 2022–2025 | Admin divisions cross watershed divides |
| **DesInventar** | Admin DSD (`0.57%` geocoded) | Admin / `EPSG:4326` | `1974–2019` | Reporting bias, 2020–2026 missing, 99.4% ungeocoded |
| **GLiM `0.5°`** | `~55.5 km` (`0.5°`) | `EPSG:4326` | Static | Incompatible for basin-scale geology |

Resampling `0.05°` CHIRPS or `250 m` SoilGrids to `30 m` does **not** create sub-grid physical information; multi-scale analysis must preserve native supports or aggregate up to sub-basin/DSD units.

---

## 16. Flood Research Suitability

- **Supported Now (Exploratory / Screening):**
  - **46-year monthly rainfall climatology (`1981–2026`)** and recent **2016–2026 + 2003** daily antecedent rainfall sensitivity (`rnl` vs `sat` envelope).
  - **Watershed-level spatial screening** using Copernicus DEM, WorldCover 2021, SoilGrids, COD-AB DSDs/GNDs, and candidate HydroBASINS/HydroRIVERS.
  - **Historical flood occurrence benchmarking (`1974–2019`)** at Ratnapura/Kalutara district/DSD level (`1,570` FLOOD + `16` URBAN FLOOD records).
- **Unsupported Without Additional Data:**
  - **Independent flood-model calibration/validation** (no Irrigation Dept river stage/discharge at Ratnapura, Ellagawa, Millakanda, Putupaula; GloFAS paused on EWDS auth).
  - **Observed daily rain-gauge peak reconstruction** (no Dept. of Meteorology gauge series; `1981–2002` & `2004–2015` daily CHIRPS missing locally).
  - **Property/pixel-level flood exposure validation** (`99.43%` DesInventar lacks coordinates; `2020–2026` missing).

---

## 17. Landslide Research Suitability

- **Supported Now (Exploratory / Screening Only):**
  - **Terrain susceptibility screening** (Copernicus DEM slope/aspect/curvature + WorldCover 2021 10 m cover).
  - **Topsoil texture/carbon context** (`0–100 cm` SoilGrids with `Q0.05–Q0.95` uncertainty).
- **Unsupported Without Additional Data:**
  - **Lithology/structural susceptibility** (`GSMB 1:100,000` missing; `GLiM 0.5°` unsuitable).
  - **Calibrated rainfall-triggered landslide thresholds or model validation** (DesInventar has only `326` landslide + `11` subsidence records mostly without exact failure GPS, includes non-rain `Cutting Failure`/`Rock Fall`, lacks post-2019 events, and lacks NBRO historical landslide polygons/inventories and soil-depth geotechnical parameters).

---

## 18. Remaining Scientific Limitations

1. **Missing 34 daily CHIRPS years locally** (`1981–2002`, `2004–2015`), limiting DesInventar daily rainfall matching to `20%` of valid-date records.
2. **DesInventar `2020–2026` gap** (`desinventar.lk:8081` HTTP 500), **`99.43%` missing coordinates**, **`2` invalid calendar dates**, and **`3` duplicate-signature groups**.
3. **35 missing SoilGrids WCS layers** + absence of local soil moisture, saturation, saprolite depth, or borehole shear strength.
4. **Absence of digital GSMB 1:100,000 geology** and **NBRO landslide inventories**.
5. **Absence of official Meteo rain gauges and Irrigation river gauges**, plus auth pauses on **IMERG V07** and **GloFAS**.

---

## 19. Recommended Next Actions

1. **Complete CHIRPS v3 `2004–2015` (and `1998–2002`) Daily Acquisition** (`rnl` & `sat` separately) to unlock antecedent rainfall analysis for the peak `2000s` DesInventar decade (`1,608` events).
2. **Submit Formal Institutional Requests** to **Dept. of Meteorology** (Ratnapura/Kalutara daily rain gauges), **Dept. of Irrigation** (Ratnapura, Ellagawa, Millakanda, Putupaula stage/discharge), **NBRO** (historical landslide GPS inventory & 1:10k/50k zonation), **GSMB** (`1:100,000` geology & Sheet 73 Kalutara GIS), and **DMC** (post-2019 `desinventar.lk` records).
3. **Unblock User-Auth Datasets:** Provide Earthdata token/`_netrc` (IMERG V07) and EWDS `.cdsapirc` + licence acceptance (GloFAS).
4. **Clean DesInventar QA Rules Downstream:** Exclude `2005-02-30` & `2001-04-31` from daily date joins, adjudicate the `3` impact-duplicate groups, and geocode verified GN/locality strings before basin-level spatial claims.

---

## 20. References and Investigation Access Dates

- **UCSB CHC CHIRPS v3.0:** `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/` (checked `2026-11-29`).
- **UNDRR DesInventar Sendai (`lka`) & DMC (`sl`):** `https://www.desinventar.net/DesInventar/profiletab.jsp?countrycode=lka&continue=y` and `http://www.desinventar.lk:8081/DesInventar/` (verified `2026-11-29`).
- **ISRIC SoilGrids 250m v2.0 WCS:** `https://maps.isric.org/mapserv` (local validated manifests/files inspected `2026-11-29`).
- **GSMB Sri Lanka Geological Mapping:** `https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=141&Itemid=195&lang=en` (verified `2026-11-29`).
- **GLiM v1.0 (Hartmann & Moosdorf, 2012):** `https://doi.pangaea.de/10.1594/PANGAEA.788537` (local archive inspected `2026-11-29`).
- **HDX Sri Lanka COD-AB (`cod-ab-lka`):** `https://data.humdata.org/dataset/cod-ab-lka` (local subsets inspected `2026-11-29`).
