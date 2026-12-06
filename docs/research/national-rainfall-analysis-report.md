# Sri Lanka National CHIRPS v3.0 Historical Rainfall Research Analysis

**Date:** 2026-12-06  
**Scope:** Descriptive exploratory climatology & inter-product comparison (`RNL` vs `SAT`) across Sri Lanka (`ADM0` & `ADM2`)  
**Analysis Script:** [`national_rainfall_research.py`](../../backend/src/features/national_rainfall_research.py)  
**Output Manifest:** [`national-rainfall-analysis-manifest.json`](../../data/manifests/national-rainfall-analysis-manifest.json)

---

## 1. Executive Summary

This report presents a reproducible, strictly descriptive exploratory analysis of the processed national Sri Lanka CHIRPS v3.0 daily rainfall datasets:
- **CHIRPS v3.0 RNL** (`1981-01-01` to `2026-10-31`, `16,740` days; `45` complete calendar years `1981–2025`, plus incomplete `2026` Jan–Oct `304` days).
- **CHIRPS v3.0 SAT** (`1998-01-01` to `2026-10-31`, `10,531` days; `28` complete calendar years `1998–2025`, plus incomplete `2026` Jan–Oct `304` days).

Key findings from verified outputs:
1. **National Mean & Interannual Variability (Complete Years):**
   - **RNL (`1981–2025`, 45 yrs):** `1,935.90 mm/yr` (`SD = 262.10 mm`, `CV = 13.54%`); wettest complete year `1984` (`2,508.15 mm`), driest `2016` (`1,378.50 mm`).
   - **SAT (`1998–2025`, 28 yrs):** `1,993.90 mm/yr` (`SD = 263.07 mm`, `CV = 13.19%`); wettest complete year `2023` (`2,439.45 mm`), driest `2016` (`1,378.50 mm`).
   - **2026 Partial Year (`Jan–Oct`, `304` days):** `1,604.28 mm` accumulated in both products (`is_complete_year = False`; excluded from full-year climatologies and CV).
2. **Bimodal Monsoon Seasonality:** Both products capture Sri Lanka's classic bimodal rainfall regime, peaking during the **Second Inter-Monsoon (`Oct–Nov`)** (`Nov` mean `331.43 mm` in RNL, `342.52 mm` in SAT; `Oct` `270.05 mm` RNL, `278.52 mm` SAT) with a secondary peak in **First Inter-Monsoon (`Apr–May`)** and minima in **Feb–Mar** and **Jun–Aug**.
3. **Strong SW-to-Dry-Zone Spatial Gradient (25 ADM2 Districts):** Wet-zone districts (`Kalutara` `3,841.12 mm` RNL / `3,940.78 mm` SAT, `Kegalle` `3,474.64 / 3,508.70 mm`, `Galle` `3,340.48 / 3,446.21 mm`, `Ratnapura` `3,213.86 / 3,279.81 mm`) receive nearly three times the annual rainfall of northern/southern dry-zone districts (`Mannar` `1,180.01 / 1,232.62 mm`, `Kilinochchi` `1,226.94 / 1,272.38 mm`, `Hambantota` `1,319.09 / 1,356.29 mm`).
4. **RNL vs SAT Common-Period Comparison (`1998–2026`, `10,531` days):**
   - Long-term, seasonal, and annual **mean rainfall is identical** (`5.454 mm/day`, mean bias `0.000 mm/day`; pixel-wise 29-year mean difference `[-4.8e-8, +7.7e-8] mm/day`) because both products share the underlying CHIRPS pentadal/monthly totals.
   - However, **daily temporal disaggregation differs meaningfully** (`MAE = 1.970 mm/day`, `RMSE = 3.604 mm/day`, `Pearson r = 0.8927` on national daily mean): **SAT concentrates rainfall into fewer, sharper extreme events** (`>=50 mm` pixel-day frequency `1.561%` vs `0.929%` in RNL; `>=100 mm` `0.1802%` vs `0.0831%`; max single-pixel 1-day `398.01 mm` vs `366.79 mm`), whereas **RNL spreads rainfall across more wet days** (`>=1 mm/day` national-mean frequency `70.61%` vs `65.42%`).

---

## 2. Input Data & Methodology

### 2.1 Verified Inputs (Unmodified)
- `data/processed/national/rainfall/chirps_v3_rnl_daily/chirps_v3_rnl_daily_lka_adm0.npz`: `(16740, 82, 51)`, `EPSG:4326`, `0.05° × 0.05°`, `2,357` valid ADM0 pixels (`99.788%` of `2,362` ADM0 pixels; `5` outer coastal/island cells have native `-9999.0` NoData), `0` missing dates, `0` duplicates.
- `data/processed/national/rainfall/chirps_v3_sat_daily/chirps_v3_sat_daily_lka_adm0.npz`: `(10531, 82, 51)`, identical grid & `2,357` valid ADM0 pixels, `0` missing dates, `0` duplicates.
- `data/raw/administrative_boundaries/geojson_extracted/lka_admin2.geojson`: `25` ADM2 districts.

### 2.2 Formulas, Thresholds, and Rules
- **Complete-Year Separation:** Only full calendar years (`365` days, or `366` in leap years) are included in climatological annual means, interannual SD/CV, monthly climatologies, district summaries, and extreme frequency tables (`1981–2025` for RNL = `45` years; `1998–2025` for SAT = `28` years). `2026` (`304` days, Jan–Oct) is retained in `annual_rainfall_summary.csv` with `is_complete_year = False` and excluded from full-year statistics.
- **No Zero-Filling:** Missing/NoData cells (`-9999.0`) are masked as `NaN`; rolling multi-day sums (`Rx3day`, `Rx7day`, `Rx14day`) require all days in the window to be finite.
- **ADM2 Pixel Assignment:** Each valid `0.05°` pixel centre `(lon_c, lat_c)` is assigned to at most one ADM2 district polygon via exact ray-casting point-in-polygon (`lka_admin2.geojson`), preventing border double-counting. Exactly `2,156` of `2,357` valid ADM0 pixels fall inside the `25` ADM2 polygons (`44`–`235` pixels per district; the remaining `201` pixels lie in coastal/lagoon margins between ADM2 polygons and the ADM0 outer envelope).
- **Daily Thresholds:** Wet day `>= 1.0 mm/day`, moderate day `>= 10.0 mm/day`, heavy pixel-day `>= 50.0 mm/day`, very heavy pixel-day `>= 100.0 mm/day`.
- **Seasons:** `NE_Monsoon_DJF` (Dec–Feb), `First_InterMonsoon_MAM` (Mar–May), `SW_Monsoon_JJAS` (Jun–Sep), `Second_InterMonsoon_ON` (Oct–Nov).

---

## 3. Summary Results

### 3.1 National Climatology & Extremes (Complete Years)

| Metric | CHIRPS v3.0 RNL (`1981–2025`, 45 yrs) | CHIRPS v3.0 SAT (`1998–2025`, 28 yrs) |
| --- | ---: | ---: |
| Mean annual rainfall (`mm/yr`) | 1,935.90 | 1,993.90 |
| Interannual SD (`mm/yr`) | 262.10 | 263.07 |
| Interannual CV (`%`) | 13.54% | 13.19% |
| Wet-day frequency (`>=1 mm/day`, national mean) | 70.61% | 65.42% |
| Moderate-day frequency (`>=10 mm/day`, national mean) | 16.72% | 17.72% |
| Heavy pixel-day frequency (`>=50 mm/day`) | 0.929% | 1.561% |
| Very heavy pixel-day frequency (`>=100 mm/day`) | 0.0831% | 0.1802% |
| `Rx1day` national mean (`mm`) | 97.780 | 94.986 |
| `Rx3day` national mean (`mm`) | 210.338 | 209.157 |
| `Rx7day` national mean (`mm`) | 322.797 | 347.673 |
| `Rx14day` national mean (`mm`) | 492.980 | 502.135 |
| Max single-pixel 1-day (`mm`) | 366.79 | 398.01 |

### 3.2 RNL vs SAT Common-Period Comparison (`1998-01-01` to `2026-10-31`, `10,531` days)

| Scope | Days | RNL Mean (`mm/d`) | SAT Mean (`mm/d`) | Bias (`RNL - SAT`) | MAE (`mm/d`) | RMSE (`mm/d`) | Pearson `r` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Overall (`1998–2026`) | 10,531 | 5.454 | 5.454 | 0.000 | 1.970 | 3.604 | 0.8927 |
| `NE_Monsoon_DJF` | 2,586 | 5.806 | 5.806 | 0.000 | 2.317 | 4.609 | 0.8854 |
| `First_InterMonsoon_MAM` | 2,668 | 4.860 | 4.860 | 0.000 | 1.753 | 3.061 | 0.8800 |
| `SW_Monsoon_JJAS` | 3,538 | 3.291 | 3.291 | 0.000 | 1.327 | 2.295 | 0.8627 |
| `Second_InterMonsoon_ON` | 1,739 | 10.242 | 10.242 | 0.000 | 3.096 | 4.690 | 0.8870 |

---

## 4. Deliverables & Independent QA Verification

All generated CSVs, GeoTIFFs, and manifest hashes passed independent QA verification:
- **CSVs (`data/processed/national/rainfall/analysis/`):**
  - `annual_rainfall_summary.csv` (`75` rows: `46` RNL + `29` SAT; `2026` marked `is_complete_year=False`)
  - `monthly_climatology.csv` (`24` rows: `12` RNL + `12` SAT)
  - `district_rainfall_summary.csv` (`50` rows: `25` RNL + `25` SAT; `2,156` mutually exclusive pixels)
  - `extreme_rainfall_summary.csv` (`2` rows)
  - `rnl_sat_comparison.csv` (`34` rows: overall + 4 seasons + 29 annual)
- **GeoTIFF Maps (`data/processed/national/rainfall/analysis/maps/`, `82×51`, `EPSG:4326`, `NoData=-9999.0`, `2,357` valid pixels each):**
  - `rnl_mean_annual_mm_1981_2025.tif`
  - `rnl_heavy_rain_freq_50mm_pct_1981_2025.tif`
  - `sat_mean_annual_mm_1998_2025.tif`
  - `sat_heavy_rain_freq_50mm_pct_1998_2025.tif`
  - `rnl_minus_sat_mean_bias_mm_day_1998_2026.tif`

---

## 5. Scientific Limitations & Scope Boundaries

1. **Gridded Satellite/Reanalysis Estimates, Not Physical Gauges:** CHIRPS v3.0 is a `0.05°` (~`5.5 km`) blended gauge-satellite-reanalysis product. Daily values are disaggregated from pentadal/monthly totals using ERA5 (`RNL`) or IMERG (`SAT`), which smooths or alters sub-grid convective peaks relative to point rain gauges.
2. **No In-Situ Gauge Validation Performed Here:** Ground-station comparison against Sri Lanka Department of Meteorology gauges was outside this exploratory phase.
3. **Coastal Coverage & ADM2 Margin:** `5` outer coastal/island cells within ADM0 carry native CHIRPS `-9999.0` NoData (`99.788%` ADM0 coverage), and `201` coastal/lagoon edge pixels within ADM0 fall outside the `25` ADM2 district polygons.
4. **Incomplete 2026 Record:** Both datasets end on `2026-10-31` (`304` days in 2026), excluding November–December (`Second Inter-Monsoon` / `NE Monsoon` peak months); hence `2026` is excluded from full-year climatologies.
5. **Descriptive Research Only:** This analysis does not model flood or landslide hazard, establish causal attribution, or make climate-change trend claims.
