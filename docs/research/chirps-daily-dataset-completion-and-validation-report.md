# CHIRPS v3.0 Daily Rainfall Dataset Completion and Scientific Validation Report

**Verification & Completion Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Basin AOI (`79.90°E–80.70°E, 6.40°N–6.95°N`; `176` strict `0.05°` pixels inside `16 × 21` padded extraction grid)  
**Scope:** Independent inspection of existing CHIRPS v3.0 daily/monthly archives, targeted acquisition of missing upstream daily records, scientific validation, and integration readiness evaluation.

---

## 1. Existing Coverage (Pre-Check Baseline on `2026-12-05`)

Direct programmatic inspection of `data/raw/chirps_v3/` and `data/processed/chirps_v3/` prior to acquisition established:

- **Daily `rnl` (`data/raw/chirps_v3/daily_rnl_aoi/`):** `46` yearly `.npz` files (`1981–2026`), containing **`16,739`** unique dates (`1981-01-01` to `2026-10-31`), `0` duplicate dates, `0` AOI NoData pixels, and `0` negative valid pixels.
  - **Incomplete year found:** `1990` contained **`364/365` days** (`1990-01-01` was missing because it returned HTTP `404` on the WFP Source Cooperative S3 mirror).
  - **2026 cutoff:** `2026` contained `304` days (`2026-01-01` to `2026-10-31`).
- **Daily `sat` (`data/raw/chirps_v3/daily_sat_aoi/`):** `29` yearly `.npz` files (`1998–2026`), containing **`10,531`** unique dates (`1998-01-01` to `2026-10-31`), `0` duplicate dates, `0` AOI NoData pixels, and `0` negative valid pixels. (`1981–1997` does not exist for `sat`).
- **Monthly AOI (`data/raw/chirps_v3/monthly_aoi/chirps_v3_monthly_1981_2026_aoi.npz`):** `550` monthly grids (`1981-01` to `2026-10`), shape `(550, 16, 21)`.
- **Processed CSVs (`data/processed/chirps_v3/`):**
  - `chirps_v3_daily_1981_2026_rnl_vs_sat_aoi.csv` (`16,739` rows prior to `1990-01-01` acquisition; updated to `16,740` rows afterward).
  - `chirps_v3_daily_rnl_vs_sat_aoi.csv` (`4,322` rows; preserved untouched as the pre-completion `2003` + `2016–2026-10-31` baseline).

---

## 2. Missing Dates & Upstream Availability Investigation (`2026-12-05`)

Probing both the **WFP Source Cooperative S3 mirror** (`s3.eu-central-1.amazonaws.com/eu-central-1.opendata.source.coop/wfp/chirps-{rnl,sat}-daily/v3.0/`) and the **official UCSB CHC server** (`https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/{rnl,sat}/cogs/`) on `2026-12-05` revealed:

| Missing Window / Date | Product | WFP S3 Mirror Status | UCSB Official Server Status | Outcome |
|---|---|---|---|---|
| `1990-01-01` | `rnl` | HTTP `404` | **HTTP `200` (`chirps-v3.0.rnl.1990.01.01.cog`, `365/365` in `1990/`)** | **Acquired via HTTP Range COG extraction** |
| `2026-11-01` to `2026-12-05` | `rnl` | HTTP `404` | Not released (latest in `2026/` is `2026-10-31`, `304` files) | Upstream Final release pending |
| `2026-11-01` to `2026-12-05` | `sat` | HTTP `404` | Not released (latest in `2026/` is `2026-10-31`, `304` files) | Upstream Final release pending |
| `1981-01-01` to `1997-12-31` | `sat` | Not applicable | Does not exist (pre-TRMM/IMERG; `sat` starts `1998-01-01`) | `SOURCE_UNAVAILABLE` |

---

## 3. Acquired Dates & Source Information

- **Newly Acquired Date:** **`1990-01-01`** (`rnl`) from `https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/rnl/cogs/1990/chirps-v3.0.rnl.1990.01.01.cog` using HTTP `Range` requests targeting only the Kalu Ganga padded AOI tile (`16 × 21` `float32`, avoiding full-global downloads).
- **Cross-Source Bit-Identity Check:** Extracting `1990-01-02` from UCSB CHC and comparing pixel-for-pixel against the existing WFP S3-derived `1990-01-02` array in `chirps_v3_daily_rnl_1990_aoi.npz` yielded **`max_abs_diff = 0.0 mm`** (bit-identical).
- **Atomic Merge:** `1990-01-01` was prepended to `chirps_v3_daily_rnl_1990_aoi.npz` via atomic `.npz.part` replacement, bringing `1990` to **`365/365` days** (`1981-01-01..2026-10-31` `rnl` total = **`16,740` days**, `100.00%`).
- **Updated Consolidated Outputs:**
  - [`chirps_v3_daily_1981_2026_rnl_vs_sat_aoi.csv`](file:///d:/ClimateGuard%20AI/data/processed/chirps_v3/chirps_v3_daily_1981_2026_rnl_vs_sat_aoi.csv): **`16,740`** rows (`rnl_nonnull = 16,740`, `sat_nonnull = 10,531`).
  - [`chirps-v3-coverage-completion-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-coverage-completion-manifest.json): Updated SHA-256 checksums for all `46` `rnl` + `29` `sat` year `.npz` archives (baseline [`chirps-v3-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-manifest.json) preserved untouched).

---

## 4. Scientific Validation Results

All validation checks were executed on the completed `1981-01-01` to `2026-10-31` dataset:

| Validation Check | `rnl` (`1981-01-01..2026-10-31`) | `sat` (`1998-01-01..2026-10-31`) | Status |
|---|---|---|---|
| **Total / Unique Dates** | `16,740` / `16,740` (`0` duplicates) | `10,531` / `10,531` (`0` duplicates) | **PASS** |
| **Calendar Continuity (through `2026-10-31`)** | `100.00%` (`16,740 / 16,740` days; `0` gaps) | `100.00%` (`10,531 / 10,531` days; `0` gaps) | **PASS** |
| **Units & Data Type** | `mm/day`, `float32` | `mm/day`, `float32` | **PASS** |
| **CRS & Georeferencing** | `EPSG:4326`, `0.05° × 0.05°`, origin `(79.750004, 7.099999)` | `EPSG:4326`, `0.05° × 0.05°`, origin `(79.750004, 7.099999)` | **PASS** |
| **AOI NoData Pixels (`176` strict AOI px)** | `0` (`nodata = -9999.0` preserved) | `0` (`nodata = -9999.0` preserved) | **PASS** |
| **Negative Valid Pixels** | `0` (range `[0.0000, 337.1998]` mm/day) | `0` (range `[0.0000, 364.0317]` mm/day) | **PASS** |
| **Monthly Aggregation & Mass Conservation** | `550 / 550` complete months checked; max `\|sum(daily) - monthly\|` = **`7.6e-05 mm`** | `346 / 346` complete months checked; max `\|sum(daily) - monthly\|` = **`7.9e-05 mm`** | **PASS** |

### `rnl` vs. `sat` Cross-Comparison (`10,531` Overlapping Days, `1998-01-01` to `2026-10-31`)

- **Pearson `r`:** **`0.7652`**
- **MAE:** **`5.4951 mm/day`**
- **RMSE:** **`9.4298 mm/day`**
- **Interpretation:** Both `rnl` (ERA5-disaggregated) and `sat` (IMERG-Late-V07-disaggregated) are rescaled to sum identically to the CHIRPS v3.0 pentadal/monthly gauge-blended totals. Monthly mass conservation is therefore a by-construction mathematical identity, whereas daily storm-timing divergence (`MAE = 5.50 mm/day`) reflects disaggregation differences between ERA5 and IMERG-Late. Neither product is an independent physical rain-gauge observation.

---

## 5. Integration Evaluation

| Downstream Use Case | Safely Supported? | Technical & Scientific Assessment |
|---|---|---|
| **24-hour (1-day) Accumulation** | **Yes (Daily `mm/day` Screening)** | Continuous `0`-gap daily series supports 24h calendar-day totals (`1981–2026-10` for `rnl`, `1998–2026-10` for `sat`), subject to `~5.5 km` grid averaging and disaggregation uncertainty. **Does not** provide sub-daily (`1h`, `3h`, `6h`) flash-flood intensities. |
| **72-hour (3-day) Accumulation** | **Yes (with `rnl`/`sat` separation)** | Zero missing days means rolling 3-day sums can be computed continuously without gap-filling or zero-imputation. |
| **7-day Accumulation & Antecedent Indicators (`API-7d`, `14d`)** | **Yes (with `rnl`/`sat` separation)** | Continuous 7-day and 14-day rolling windows are supported across all `46` `rnl` years and `29` `sat` years. |
| **Historical Event Comparisons (DesInventar `2,298` valid dates)** | **Yes (Temporal Screening Only)** | `rnl` covers **`2,267 / 2,298`** (`98.65%`) valid event dates with full `>=14`-day antecedent windows (`31` pre-1981 events outside); `sat` covers **`1,998 / 2,298`** (`86.95%`, `300` pre-1998 events outside). Spatial attribution remains constrained because `99.43%` of DesInventar records lack event GPS coordinates. |
| **Flood / Landslide Model Validation** | **No** | Completing CHIRPS daily coverage **does not** validate `FloodRiskEngine` or `LandslideRiskEngine`; physical Dept. of Meteorology rain gauges, Irrigation Dept. river stages, and NBRO landslide inventories remain required. |

No flood or landslide model weights, thresholds, or existing baseline datasets were modified.

---

## 6. Remaining Gaps & Scientific Limitations

1. **November–December 2026 (`2026-11-01` to `2026-12-05`):** CHIRPS v3.0 Final monthly and daily products for November 2026 have not yet been released upstream on UCSB CHC or WFP Source Cooperative as of `2026-12-05`.
2. **Pre-1998 `sat` (`1981–1997`):** `sat` does not exist prior to `1998-01-01` (`SOURCE_UNAVAILABLE`).
3. **No Daily Gauge Blending:** Daily CHIRPS v3.0 disaggregates pentadal/monthly gauge-blended totals using ERA5 (`rnl`) or IMERG-Late (`sat`); daily peaks cannot substitute Sri Lanka Department of Meteorology rain-gauge observations.
4. **Coarse Spatial Support (`0.05°`, `~5.5 km`):** Only `176` pixels cover the Kalu Ganga AOI; localized orographic convective bursts over steep headwaters (`~2,200 m`) are smoothed.

---

## 7. Reproducibility Instructions

1. To verify/finalize manifests and consolidated CSV without overwriting existing `.npz` files:
   ```bash
   python -m backend.scripts.complete_chirps_daily_coverage --products rnl,sat --years 1981-2026 --finalize
   ```
2. To verify backend data catalog & acquisition tests:
   ```bash
   cd backend
   python -m pytest tests/test_data_catalog.py tests/test_dataset_acquisition_utils.py -q
   ```
3. Once November 2026 CHIRPS v3.0 Final COGs are published on UCSB/WFP S3 (~mid-December 2026), re-extract `2026` into `chirps_v3_daily_{rnl,sat}_2026_aoi.npz` and re-run `--finalize`.
