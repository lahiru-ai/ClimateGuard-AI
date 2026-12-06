# Sri Lanka National Extreme Rainfall Event Research Report

**Report Date:** 2026-12-06  
**Research Module:** [`national_extreme_rainfall_research.py`](../../backend/src/features/national_extreme_rainfall_research.py)  
**Output Manifest:** [`national-extreme-rainfall-manifest.json`](../../data/manifests/national-extreme-rainfall-manifest.json)  
**Scope:** Descriptive national extreme rainfall climatology, episode construction, and consolidated historical DesInventar comparison (non-predictive, non-causal)

---

## 1. Executive Summary

This study builds a reproducible national extreme rainfall event research dataset for Sri Lanka using **CHIRPS v3.0 Daily Final** **RNL** (`1981-01-01` to `2026-10-31`, `16,740` days; `45` complete years `1981–2025`) and **SAT** (`1998-01-01` to `2026-10-31`, `10,531` days; `28` complete years `1998–2025`), kept strictly separate throughout.

Key verified findings:
1. **Threshold Exceedances & Seasonal Extremes:** Extreme pixel-day frequencies (`>=25, 50, 75, 100 mm/day`) peak during **Second Inter-Monsoon (`Oct–Nov`)** and **Northeast Monsoon (`Dec–Feb`)**. In complete years, SAT records ~`1.68×` to `2.17×` higher extreme pixel-day frequency than RNL at `>=50 mm` (`1.561%` vs `0.929%`) and `>=100 mm` (`0.1802%` vs `0.0831%`) despite identical long-term mean rainfall (`5.454 mm/day`), reflecting IMERG vs ERA5 daily disaggregation differences.
2. **Candidate Rainfall Episodes (2-Day Dry Separation Rule):** Triggering on `>=24` valid ADM0 pixels (`>=1.0%` of `2,357` land pixels) exceeding `50 mm/day` and merging gaps `<=1` day yields **`885` candidate episodes** in RNL (`1981–2026`) and **`802` candidate episodes** in SAT (`1998–2026`), peaking up to `89.14%` of Sri Lanka (`1992-11-11` RNL) and `90.07%` (`2025-11-16` SAT).
3. **Consolidated Historical DesInventar Comparison:** Preserving all `2,300` DesInventar records across their exact spatial verification classes, only `1,014` records (`1,008` `VERIFIED_ADMINISTRATIVE_LOCALITY` + `6` `VERIFIED_COORDINATES`) are spatially eligible. Consolidating to unique `(event_date, district)` episodes yields **`212` Ratnapura + `58` Kalutara** episodes in RNL (`1981–2019`) and **`198` Ratnapura + `36` Kalutara** episodes in SAT (`1998–2019`). Eligible event days exhibit higher district-mean and antecedent `3/7/14-day` rainfall than non-event background days (especially in Kalutara: `day0` mean `36.93` vs `10.21 mm` in RNL; `38.78` vs `10.39 mm` in SAT), though this is strictly descriptive association.

---

## 2. Conceptual Separation & Episode Construction Rules

To prevent conflating meteorological thresholds with confirmed physical disasters, five concepts are kept strictly separate:
1. **Rainfall Threshold Exceedance:** Daily pixel precipitation `>= 25, 50, 75, 100 mm/day` (purely meteorological).
2. **Spatially Connected Rainfall Area:** `8`-connected pixel clusters on the union `>=50 mm/day` exceedance mask per episode (`spatially_connected_components` in `candidate_rainfall_episodes.csv`).
3. **Candidate Rainfall Episode:** Consecutive qualifying days (`>=24` valid ADM0 pixels `>=50 mm/day`) merged across `<=1` non-qualifying gap day (`>=2` non-qualifying days required to separate episodes).
4. **Historical Disaster Record:** Individual DesInventar DataCards (`2,300` rows), which exhibit `3.46×` administrative pseudo-replication and `2000s` reporting bias (`86.19%`).
5. **Confirmed Physical Disaster Event:** Requires independent institutional/field verification (Department of Meteorology gauges, Irrigation Department river stage, NBRO landslide inventories) not available in DesInventar alone.

---

## 3. Seasonal Extreme Rainfall Frequency (Complete Years)

| Product | Season | Days | Max Pixel (`mm/d`) | `>=25 mm` (%) | `>=50 mm` (%) | `>=75 mm` (%) | `>=100 mm` (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RNL (`1981–2025`) | `NE_Monsoon_DJF` | 4,061 | 366.79 | 5.8726% | 1.5187% | 0.4896% | 0.1839% |
| RNL (`1981–2025`) | `First_InterMonsoon_MAM` | 4,140 | 337.20 | 3.5571% | 0.5540% | 0.1350% | 0.0463% |
| RNL (`1981–2025`) | `SW_Monsoon_JJAS` | 5,490 | 315.88 | 2.1912% | 0.3460% | 0.0877% | 0.0247% |
| RNL (`1981–2025`) | `Second_InterMonsoon_ON` | 2,745 | 306.34 | 10.1369% | 1.7892% | 0.4387% | 0.1064% |
| SAT (`1998–2025`) | `NE_Monsoon_DJF` | 2,527 | 338.19 | 7.1157% | 2.3213% | 0.8734% | 0.3629% |
| SAT (`1998–2025`) | `First_InterMonsoon_MAM` | 2,576 | 398.01 | 5.0276% | 1.0398% | 0.3080% | 0.1222% |
| SAT (`1998–2025`) | `SW_Monsoon_JJAS` | 3,416 | 350.98 | 2.9724% | 0.7276% | 0.2186% | 0.0724% |
| SAT (`1998–2025`) | `Second_InterMonsoon_ON` | 1,708 | 211.96 | 13.0604% | 2.8866% | 0.7171% | 0.2127% |

*(2026 `Jan–Oct`, `304` days, is recorded in `annual_extreme_rainfall_frequency.csv` with `is_complete_year = False` and excluded from climatologies.)*

---

## 4. Historical DesInventar Evidence Comparison

### 4.1 Record Eligibility & Preservation (`2,300` Total Records)
- `VERIFIED_ADMINISTRATIVE_LOCALITY` (eligible): **`1,008`** (`43.83%`)
- `VERIFIED_COORDINATES` (eligible): **`6`** (`0.26%`)
- `VERIFIED_ADMINISTRATIVE_LOCALITY` (ineligible): **`6`** (`0.26%`)
- `VERIFIED_OUTSIDE_CANDIDATE_BASIN`: **`290`** (`12.61%`)
- `AMBIGUOUS_LOCALITY`: **`373`** (`16.22%`)
- `UNRESOLVED_LOCALITY`: **`134`** (`5.83%`)
- `ADMINISTRATIVE_ONLY`: **`483`** (`21.00%`)

### 4.2 Consolidated Eligible Episodes vs. Non-Event Background (`1981/1998–2019`)

| Product | District | Window | Event Episodes ($n$) | BG Days ($n$) | `day0` Event / BG Mean (`mm`) | `prev_3d` Event / BG Mean (`mm`) | `prev_7d` Event / BG Mean (`mm`) | `prev_14d` Event / BG Mean (`mm`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RNL | Ratnapura | `1981–2019` | 212 | 14,018 | 13.37 / 8.58 | 37.32 / 25.77 | 79.49 / 60.25 | 155.35 / 120.55 |
| RNL | Kalutara | `1981–2019` | 58 | 14,172 | 36.93 / 10.21 | 81.08 / 30.76 | 142.60 / 71.95 | 253.06 / 144.02 |
| SAT | Ratnapura | `1998–2019` | 198 | 7,823 | 14.18 / 8.63 | 37.21 / 26.02 | 79.55 / 60.89 | 152.77 / 121.92 |
| SAT | Kalutara | `1998–2019` | 36 | 7,985 | 38.78 / 10.39 | 80.47 / 31.33 | 138.26 / 73.33 | 246.09 / 146.78 |

---

## 5. Generated Outputs & Independent QA

All `8` CSV files and `20` GeoTIFF maps (`82×51`, `EPSG:4326`, `NoData = -9999.0`, `2,357` valid ADM0 pixels each) passed independent QA verification (`EXTREME_QA_PASSED`, exact SHA-256 and row-count match against `national-extreme-rainfall-manifest.json`):
- **CSVs (`data/processed/national/rainfall/extremes/`):** `annual_extreme_rainfall_frequency.csv`, `monthly_seasonal_extreme_frequency.csv`, `district_extreme_rainfall_summary.csv`, `district_rolling_rainfall_summary.csv`, `candidate_rainfall_episodes.csv`, `desinventar_record_status_summary.csv`, `desinventar_consolidated_episode_rainfall.csv`, `desinventar_vs_background_summary.csv`.
- **GeoTIFF Maps (`data/processed/national/rainfall/extremes/maps/`):** Separate RNL (`1981_2025`) and SAT (`1998_2025`) maps for `25/50/75/100 mm` exceedance frequency (`%`), max `Rx3day/Rx7day/Rx14day` (`mm`), max consecutive wet days (`>=1 mm`), max consecutive heavy days (`>=50 mm`), and `>=2`-day `50 mm` episode counts.

---

## 6. Statistical & Scientific Limitations

1. **CHIRPS Spatial & Temporal Resolution:** `0.05°` (~`5.5 km`) pixels smooth localized convective rainfall peaks; coarse grid cells are not equivalent to local point rain gauges.
2. **RNL vs. SAT Product Differences:** Despite identical long-term mean rainfall (`5.454 mm/day`), SAT exhibits nearly double the `>=50 mm` and `>=100 mm` pixel-day frequencies of RNL due to IMERG vs. ERA5 daily disaggregation.
3. **Pentadal Disaggregation:** CHIRPS v3.0 disaggregates 5-day (pentadal) totals to daily values; multi-day rolling sums (`Rx3day`, `Rx7day`, `Rx14day`) are more physically robust than single-day threshold exceedances.
4. **Threshold Sensitivity:** Episode counts (`885` RNL, `802` SAT) depend directly on the `>=24` pixels (`1%` area) at `>=50 mm/day` trigger and `2-day` separation rule.
5. **Spatial & Temporal Sampling:** `5` outer coastal ADM0 pixels carry native `-9999.0` NoData; `201` coastal/lagoon edge pixels fall outside ADM2 polygons; `2026` ends on `2026-10-31` (`304` days).
6. **Historical Archive Gaps:** DesInventar covers only Ratnapura and Kalutara through `2019-12-31`, with `86.19%` of eligible records concentrated in the `2000s` and `0` records for `2020–2026`.
7. **Event Clustering & Pseudo-Replication:** Multiple DesInventar DataCards often represent one synoptic storm across neighboring GN divisions; consolidation to `(event_date, district)` reduces but does not eliminate multi-day storm clustering.
8. **Extremes != Hazard Occurrence:** Rainfall threshold exceedance is neither a flood/landslide warning nor proof of physical impact; antecedent soil moisture, topography, land cover, and exposure govern actual hazard occurrence. No predictive accuracy or causal inference is claimed.
