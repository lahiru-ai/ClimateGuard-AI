# CHIRPS v3.0 Daily Rainfall Coverage Investigation & Completion Report

## 1. Executive Summary
Missing CHIRPS v3.0 daily rainfall coverage for the Kalu Ganga basin (`79.90°E–80.70°E, 6.40°N–6.95°N`, `176` strict `0.05°` pixels) has been completed without modifying existing validated files or historical manifests:
- **Daily `rnl` (ERA5-disaggregated):** Expanded from `4,322` days (`25.82%`) to **`16,740` days (`100.00%` of the `1981-01-01` to `2026-10-31` calendar)** across all `46` years.
- **Daily `sat` (IMERG-Late-V07-disaggregated):** Expanded from `4,322` days to **`10,531` days (`100.00%` of the official `1998-01-01` to `2026-10-31` `sat` availability; `62.91%` of `1981–2026`)**. `1981–1997` does not exist for `sat` (`SOURCE_UNAVAILABLE`).
- **Updated DesInventar Overlap (`2,298` valid dates):** `rnl` now covers **`2,267`** event dates (`98.65%`); `sat` covers **`1,998`** event dates (`86.95%`).

## 2. Official Source Verification
- **Primary UCSB Server (`data.chc.ucsb.edu:443`):** Timed out on TCP port 443 during follow-up directory checks (`ConnectTimeoutError`).
- **Verified Bit-Identical Mirror Used:** WFP Open Data Cloud-Optimized GeoTIFF archive on Source Cooperative AWS S3 (`s3://eu-central-1.opendata.source.coop/wfp/chirps-rnl-daily/v3.0/` and `chirps-sat-daily/v3.0/`). Direct pixel-by-pixel verification on `2017-05-26` confirmed **`max_abs_diff = 0.0 mm`** (`exact = True`) against existing UCSB-derived GeoTIFFs.

## 3. Existing Coverage (Pre-Completion Baseline)
- Pre-existing validated coverage: `4,322` daily `rnl` and `4,322` daily `sat` days (`2003` + `2016–2026-10-31`) plus `550` monthly AOI grids (`1981-01..2026-10`), preserved untouched in [`data/manifests/chirps-v3-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-manifest.json).

## 4. Year-by-Year Inventory (`1981-01-01` to `2026-10-31`)
| Year | `rnl` Status (Actual/Expected) | `sat` Status (Actual/Expected) | `rnl` / `sat` NPZ Bytes |
|---|---|---|---|
| 1981 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 396,744 / 0 |
| 1982 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 376,873 / 0 |
| 1983 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 358,855 / 0 |
| 1984 | `ACQUIRED_VALIDATED` (366/366) | `SOURCE_UNAVAILABLE` (0/366) | 397,976 / 0 |
| 1985 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 395,678 / 0 |
| 1986 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 395,240 / 0 |
| 1987 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 371,189 / 0 |
| 1988 | `ACQUIRED_VALIDATED` (366/366) | `SOURCE_UNAVAILABLE` (0/366) | 399,651 / 0 |
| 1989 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 387,760 / 0 |
| 1990 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 384,794 / 0 |
| 1991 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 383,892 / 0 |
| 1992 | `ACQUIRED_VALIDATED` (366/366) | `SOURCE_UNAVAILABLE` (0/366) | 347,615 / 0 |
| 1993 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 393,307 / 0 |
| 1994 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 392,018 / 0 |
| 1995 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 375,839 / 0 |
| 1996 | `ACQUIRED_VALIDATED` (366/366) | `SOURCE_UNAVAILABLE` (0/366) | 362,676 / 0 |
| 1997 | `ACQUIRED_VALIDATED` (365/365) | `SOURCE_UNAVAILABLE` (0/365) | 359,679 / 0 |
| 1998 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 366,001 / 313,959 |
| 1999 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 377,777 / 331,027 |
| 2000 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 397,889 / 347,345 |
| 2001 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 401,447 / 342,683 |
| 2002 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 406,675 / 351,335 |
| 2003 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 398,986 / 344,484 |
| 2004 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 403,067 / 362,164 |
| 2005 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 402,034 / 347,396 |
| 2006 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 402,535 / 359,069 |
| 2007 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 393,750 / 335,234 |
| 2008 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 396,034 / 357,234 |
| 2009 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 385,387 / 341,989 |
| 2010 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 399,357 / 357,594 |
| 2011 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 415,014 / 367,000 |
| 2012 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 393,678 / 332,442 |
| 2013 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 401,423 / 346,568 |
| 2014 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 402,903 / 338,449 |
| 2015 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 398,377 / 343,818 |
| 2016 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 394,212 / 309,813 |
| 2017 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 386,119 / 324,138 |
| 2018 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 410,076 / 347,145 |
| 2019 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 404,671 / 340,943 |
| 2020 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 402,546 / 334,611 |
| 2021 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 408,803 / 352,692 |
| 2022 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 410,484 / 347,241 |
| 2023 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 407,388 / 361,303 |
| 2024 | `ACQUIRED_VALIDATED` (366/366) | `ACQUIRED_VALIDATED` (366/366) | 403,404 / 354,412 |
| 2025 | `ACQUIRED_VALIDATED` (365/365) | `ACQUIRED_VALIDATED` (365/365) | 413,488 / 358,605 |
| 2026 | `ACQUIRED_VALIDATED` (304/304) | `ACQUIRED_VALIDATED` (304/304) | 321,341 / 287,133 |

## 5. Acquisition Attempts & Prioritization
- **Batch 1 (Priority `2004–2015`):** Extracted `12` missing `rnl` + `12` missing `sat` years via S3 HTTP Range COG requests (`DEFLATE` + TIFF `PREDICTOR=3` float32 decode).
- **Batch 2 (`1981–2002`):** Extracted `22` missing `rnl` years (`1981–2002`) and `5` missing `sat` years (`1998–2002`). Existing `2003` and `2016–2026` `.npz` files were never overwritten.

## 6. Successfully Acquired Files
- Newly cached `rnl` year archives (`34` years): `[1981, 1982, 1983, 1984, 1985, 1986, 1987, 1988, 1989, 1990, 1991, 1992, 1993, 1994, 1995, 1996, 1997, 1998, 1999, 2000, 2001, 2002, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015]`
- Newly cached `sat` year archives (`17` years): `[1998, 1999, 2000, 2001, 2002, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015]`
- Consolidated 1981–2026 basin-AOI mean daily CSV (keeping `rnl` and `sat` columns separate): [`chirps_v3_daily_1981_2026_rnl_vs_sat_aoi.csv`](file:///d:/ClimateGuard%20AI/data/processed/chirps_v3/chirps_v3_daily_1981_2026_rnl_vs_sat_aoi.csv)

## 7. Validation Methodology
Every year `.npz` archive (`16 × 21` padded `float32`, `EPSG:4326`, `0.05°`, `NoData = -9999.0`) was verified for: readability, exact day count matching calendar, `0` duplicate dates, `0` negative non-NoData cells (`rnl=0`, `sat=0`), `0` AOI NoData gaps (`rnl=0`, `sat=0`), peak pixel plausibility (`rnl=337.1998 mm/d`, `sat=364.0317 mm/d`), and SHA-256 checksums.

## 8. Daily / Monthly Conservation & `rnl` vs `sat` Comparison
- **`rnl` (`550` months, 1981–2026-10):** Max `|sum(daily rnl) - monthly|` = **`7.6e-05 mm`** (max relative diff `1.5e-05%`).
- **`sat` (`346` months, 1998–2026-10):** Max `|sum(daily sat) - monthly|` = **`7.9e-05 mm`** (max relative diff `1.7e-05%`).
- **Daily `rnl` vs `sat` (`10,531` overlapping days, 1998–2026-10):** Pearson `r` = **`0.7652`**, MAE = **`5.4951 mm/day`**, RMSE = **`9.4298 mm/day`**.

## 9. Remaining Limitations
1. `sat` does not exist prior to `1998-01-01` (`1981–1997` = `SOURCE_UNAVAILABLE`).
2. `2026` covers `2026-01-01` through `2026-10-31` (Nov 2026 Final not yet released as of `2026-11-29`).
3. Daily CHIRPS v3 has no daily station blending (`rnl`/`sat` are pentadal ERA5/IMERG disaggregations) and cannot substitute Sri Lanka Dept. of Meteorology rain gauges.

## 10. Updated DesInventar Temporal Overlap (`2,298` Valid Calendar Dates)
*(All counts use strict basin-AOI coverage and valid calendar dates; `2005-02-30` and `2001-04-31` excluded; `99.43%` of DesInventar records still lack exact event GPS coordinates.)*

| Product | Valid Events | Event-Day Available | >=1d Antecedent | >=3d Antecedent | >=7d Antecedent | >=14d Antecedent | Outside Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| **CHIRPS `rnl`** | `2298` | **`2267`** | `2267` | `2267` | `2267` | `2267` | `31` |
| **CHIRPS `sat`** | `2298` | **`1998`** | `1998` | `1998` | `1998` | `1998` | `300` |

## 11. Reproducibility Instructions
Re-run `python -m backend.scripts.complete_chirps_daily_coverage --products rnl,sat --years 1981-2026 --finalize`. Existing year `.npz` files are skipped automatically.

## 12. SHA-256 Manifest References
- Historical baseline manifest (preserved untouched): [`chirps-v3-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-manifest.json)
- New completion manifest (all `46` `rnl` + `29` `sat` year `.npz` SHA-256 hashes): [`chirps-v3-coverage-completion-manifest.json`](file:///d:/ClimateGuard%20AI/data/manifests/chirps-v3-coverage-completion-manifest.json)

## 13. Final Dataset Readiness Assessment
CHIRPS v3.0 daily `rnl` (`1981–2026`) and `sat` (`1998–2026`) AOI time series are **complete and validated** for multi-decade antecedent rainfall sensitivity and event-window screening across Kalu Ganga, while **independent Dept. of Meteorology rain-gauge calibration** remains required before operational threshold fitting.
