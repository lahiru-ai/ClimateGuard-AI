# CHIRPS v3.0 Daily Final & Monthly Validation Report (Dataset B)

## 1. Dataset Summary & Provenance
- **Source:** Climate Hazards Center (UCSB) — CHIRPS v3.0 (`https://data.chc.ucsb.edu/products/CHIRPS/v3.0/`)
- **Acquisition Strategy:** Official Cloud-Optimized GeoTIFFs (`.cog`) subsetted reproducibly via HTTP `Range` requests over Kalu Ganga AOI (`(79.8, 6.3, 80.8, 7.05)` padded, evaluated over strict `(79.9, 6.4, 80.7, 6.95)` = **176** pixels at `0.05° × 0.05°`), avoiding ~360 GB global storage overhead while preserving exact native `float32` pixel values.
- **Products Maintained Separately:**
  1. **CHIRPS v3.0 Monthly (`1981-01` to `2026-10`, 550 months)** — full 46-year climatological baseline.
  2. **CHIRPS v3.0 Daily Final `rnl` (4322 days across target years `2003, 2016–2026`)** — ECMWF **ERA5** pentadal-to-daily disaggregation.
  3. **CHIRPS v3.0 Daily Final `sat` (4322 days across target years `2003, 2016–2026`)** — NASA **IMERG Late V07** pentadal-to-daily disaggregation.

## 2. Critical Scientific Methodology Finding (`daily/final/readme.txt`)
CHIRPS v3.0 is blended with rain gauge stations at the **pentadal and monthly** scale, NOT daily. Daily CHIRPS (`rnl` and `sat`) share the exact same CHIRPS pentadal/monthly total and differ purely in within-pentad daily disaggregation ratios (ERA5 vs IMERG Late V07). Whenever ERA5/IMERG equals zero across a wet CHIRPS pentad, rainfall is distributed uniformly across days in that pentad.

## 3. Spatial & Temporal Integrity Validation
- **Negative Non-NoData Pixels:** `rnl = 0`, `sat = 0` (valid: zero spurious negative values)
- **AOI NoData Land Mask Gaps:** `rnl = 0`, `sat = 0` across all extracted grids
- **Observed Peak Pixel Daily Rainfall (AOI):** `rnl = 253.645 mm/day`, `sat = 264.588 mm/day`
- **Monthly Conservation Check (142 complete overlapping months):**
  - Max `|sum(daily rnl) - monthly CHIRPS v3|` = **`0.0005 mm`**
  - Max `|sum(daily rnl) - sum(daily sat)|` = **`0.0006 mm`**
- **Daily `rnl` vs `sat` Agreement (4322 overlapping days):**
  - Basin-AOI mean daily Pearson `r` = **`0.7841`**
  - Basin-AOI mean daily MAE = **`5.515 mm/day`**

## 4. Scientific Suitability
- **Approved for:** Multi-decade (1981–2026) monthly wet/dry climatology, Kalu Ganga sub-basin antecedent wetness indices, and sensitivity cross-checking against Ratnapura/Kalutara historical flood peaks (`rnl` vs `sat` timing envelope).
- **Not a replacement for:** Observed Sri Lanka Department of Meteorology daily gauge records (due to 0.05° spatial smoothing of steep orographic rainfall and pentadal disaggregation origin).
