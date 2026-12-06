# ClimateGuard AI: National CHIRPS v3.0 Daily Rainfall Acquisition & Integrity Report

**Generated at:** 2026-12-06T17:16+05:30  
**Acquisition Script:** [`backend/scripts/acquire_national_chirps.py`](../../backend/scripts/acquire_national_chirps.py)  
**Processing & QA Script:** [`backend/scripts/process_national_chirps.py`](../../backend/scripts/process_national_chirps.py)  
**Acquisition Manifest:** [`data/manifests/national-chirps-acquisition-manifest.json`](../../data/manifests/national-chirps-acquisition-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

---

## 1. Executive Summary

Acquired, clipped to Sri Lanka ADM0 (`lka_admin0.geojson`), and independently audited the complete national Sri Lanka coverage of **CHIRPS v3.0 Daily Final** rainfall from UCSB Climate Hazards Center (`https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/`), keeping **RNL** (ERA5-disaggregated) and **SAT** (IMERG-Late-V07-disaggregated) strictly separate.

- **RNL (`1981-01-01` to `2026-10-31`):** `46` annual `.npz` files (`121.54 MB` raw), **`16,740` days**, `0` missing days, `0` duplicate dates, `0` invalid negative values, **`99.788%`** ADM0 spatial coverage (`2,357 / 2,362` 0.05° pixels).
- **SAT (`1998-01-01` to `2026-10-31`):** `29` annual `.npz` files (`61.88 MB` raw), **`10,531` days**, `0` missing days, `0` duplicate dates, `0` invalid negative values, **`99.788%`** ADM0 spatial coverage.
- **Kalu Ganga Baseline Preserved:** Existing Kalu Ganga CHIRPS files in `data/raw/chirps_v3/` and `data/processed/chirps_v3/` remain completely untouched.

---

## 2. Processed Outputs (Strictly Separate RNL & SAT)

- **RNL Processed (`data/processed/national/rainfall/chirps_v3_rnl_daily/`):**
  - `chirps_v3_rnl_daily_lka_adm0.npz` (`(16740, 82, 51)` `float32`, `EPSG:4326`, `0.05°`, `NoData = -9999.0`)
  - `chirps_v3_rnl_daily_lka.csv` (national daily mean/max/min/valid_pixels)
  - `chirps_v3_rnl_mean_daily_lka.tif` (long-term mean daily rainfall GeoTIFF, `mm/day`)
- **SAT Processed (`data/processed/national/rainfall/chirps_v3_sat_daily/`):**
  - `chirps_v3_sat_daily_lka_adm0.npz` (`(10531, 82, 51)` `float32`, `EPSG:4326`, `0.05°`, `NoData = -9999.0`)
  - `chirps_v3_sat_daily_lka.csv`
  - `chirps_v3_sat_mean_daily_lka.tif`

*(All processed file SHA-256 checksums and sizes are recorded in [`national-chirps-acquisition-manifest.json`](../../data/manifests/national-chirps-acquisition-manifest.json).)*

---

## 3. Independent QA Results

1. **Temporal Completeness:** `0` missing days in RNL (`1981-01-01..2026-10-31`, `16,740` days) and `0` missing days in SAT (`1998-01-01..2026-10-31`, `10,531` days). `2026-11-01..present` is not yet published in CHIRPS v3.0 Final.
2. **Duplicate & Value Checks:** `0` duplicate dates; `0` invalid negative rainfall values (`< 0` excluding `-9999.0`).
3. **Spatial Coverage (`99.788%`):** `2,357` of `2,362` ADM0 pixel-centre cells contain valid rainfall; `5` tiny outer coastal/island cells are native CHIRPS `0.05°` ocean NoData (`-9999.0`) and are preserved as NoData (never coerced to `0`).
4. **Live Source Verification:** Sampled `2020-01-01` RNL and `2020-01-01` SAT matched the live UCSB source COGs on all `2,357` ADM0 land pixels (`atol=1e-5`).

---

## 4. Descriptive Research Summaries

### A. Seasonal National Mean Daily Rainfall (`mm/day`)

| Sri Lanka Monsoon Season | Months | RNL Mean (`mm/day`, `1981–2026`) | SAT Mean (`mm/day`, `1998–2026`) |
| :--- | :--- | ---: | ---: |
| Northeast Monsoon | `Dec–Feb` | `5.459` | `5.806` |
| First Inter-Monsoon | `Mar–May` | `4.670` | `4.860` |
| Southwest Monsoon | `Jun–Sep` | `3.382` | `3.291` |
| Second Inter-Monsoon | `Oct–Nov` | `9.902` | `10.242` |

*(Monthly climatology and annual totals for all 46 RNL years and 29 SAT years are stored in `national-chirps-acquisition-manifest.json`.)*

### B. RNL vs. SAT Overlap-Period Comparison (`1998-01-01` to `2026-10-31`, `10,531` days)

- **RNL Mean:** `5.454 mm/day` | **SAT Mean:** `5.454 mm/day`
- **Mean Bias (RNL − SAT):** `-0.000 mm/day`
- **Daily MAE:** `1.970 mm/day` | **Daily RMSE:** `3.604 mm/day` | **Pearson $r$:** `0.8927`

---

## 5. Limitations & Registry Status

- CHIRPS v3.0 is a `0.05°` (`~5.5 km`) satellite/reanalysis rainfall estimate using pentadal disaggregation, **not** physical rain-gauge station observations.
- Registry status (`chirps-v3-0-national-sri-lanka`): `PROCESSED_RESEARCH_DATASET` (`source_acquired = true`, `source_integrity_validated = true`, `spatial_coverage_validated = true`, `national_chirps_processed = true`, `scientifically_validated = false`).
