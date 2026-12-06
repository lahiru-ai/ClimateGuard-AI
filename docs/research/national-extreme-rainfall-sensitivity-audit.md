# Scientific Sensitivity and Integrity Audit: National Extreme Rainfall Research

**Audit Date:** 2026-12-06  
**Audit Script:** [`national_extreme_rainfall_sensitivity_audit.py`](../../backend/src/features/national_extreme_rainfall_sensitivity_audit.py)  
**Audit Manifest:** [`national-extreme-rainfall-sensitivity-manifest.json`](../../data/manifests/national-extreme-rainfall-sensitivity-manifest.json)  
**Audited Baseline:** [`national-extreme-rainfall-research-report.md`](./national-extreme-rainfall-research-report.md) & [`national-extreme-rainfall-manifest.json`](../../data/manifests/national-extreme-rainfall-manifest.json)

---

## 1. Implementation & Integrity Verification

All `8` original CSV outputs and `20` GeoTIFF maps in `national-extreme-rainfall-manifest.json` were independently re-hashed and verified (`0` modifications, exact SHA-256 and row-count match). Re-running the episode builder at the baseline parameter tuple (`50 mm/day`, `1.0%` spatial coverage = `24` pixels, `1-day` max merge gap) reproduces the exact baseline counts: **`885` RNL** and **`802` SAT** candidate episodes.

---

## 2. Episode Threshold Sensitivity (`48` Combinations per Product)

Full `4 × 4 × 3` sensitivity sweeps across daily thresholds (`25, 50, 75, 100 mm/day`), spatial coverage (`0.5%, 1.0%, 2.0%, 5.0%` = `12, 24, 48, 118` pixels), and temporal merging gaps (`0, 1, 2` days) are recorded in [`episode_threshold_sensitivity.csv`](../../data/processed/national/rainfall/extremes/sensitivity/episode_threshold_sensitivity.csv).

| Sensitivity Axis (Holding Others at `50 mm`, `1.0%`, `1d gap`) | Parameter Value | RNL Episodes | RNL Median / Max Dur (d) | SAT Episodes | SAT Median / Max Dur (d) |
| --- | --- | ---: | ---: | ---: | ---: |
| Daily Threshold (`mm/day`) | `25 mm` | 1,383 | 3.0 / 42 | 910 | 3.0 / 71 |
| Daily Threshold (`mm/day`) | `50 mm` | 885 | 1.0 / 13 | 802 | 2.0 / 25 |
| Daily Threshold (`mm/day`) | `75 mm` | 401 | 1.0 / 9 | 461 | 1.0 / 14 |
| Daily Threshold (`mm/day`) | `100 mm` | 168 | 1.0 / 6 | 216 | 1.0 / 7 |
| Spatial Coverage (`%` of `2,357` px) | `0.5%` (`12 px`) | 996 | 1.0 / 15 | 882 | 2.0 / 27 |
| Spatial Coverage (`%` of `2,357` px) | `1.0%` (`24 px`) | 885 | 1.0 / 13 | 802 | 2.0 / 25 |
| Spatial Coverage (`%` of `2,357` px) | `2.0%` (`48 px`) | 741 | 1.0 / 13 | 730 | 2.0 / 23 |
| Spatial Coverage (`%` of `2,357` px) | `5.0%` (`118 px`) | 497 | 1.0 / 12 | 496 | 1.0 / 16 |
| Temporal Merging Gap | `0 days` | 1,027 | 1.0 / 11 | 1,058 | 1.0 / 12 |
| Temporal Merging Gap | `1 day` | 885 | 1.0 / 13 | 802 | 2.0 / 25 |
| Temporal Merging Gap | `2 days` | 774 | 1.0 / 23 | 663 | 2.0 / 26 |

**Audit Finding:** Episode counts and maximum durations are **strongly sensitive** to all three parameters. At `25 mm`, RNL produces more episodes than SAT (`1,383` vs `910`) because ERA5-disaggregated rainfall is spread across more days (merging SAT into fewer, longer runs up to `71` days), whereas at `75–100 mm`, SAT produces more episodes (`461` vs `401` at `75 mm`; `216` vs `168` at `100 mm`) due to sharper daily peaks. Median `8`-connected spatial components remain `3.0` (RNL) and `4.0` (SAT) across `0.5%–5.0%` coverage at `50 mm, 1-day gap`.

---

## 3. Historical Comparison Integrity & Seasonally Matched Background

### 3.1 Clustering, Seasonality, and Pseudo-Replication Audit
From [`desinventar_seasonality_and_clustering_audit.csv`](../../data/processed/national/rainfall/extremes/sensitivity/desinventar_seasonality_and_clustering_audit.csv):
- **Ratnapura (`808` eligible DataCards -> `217` `(event_date, district)` episodes, `52` unique serials):** `60` episodes (`27.6%`) occur within `<=3` days of a prior episode and `93` (`42.9%`) within `<=7` days; `38.25%` occur in `May/Oct/Nov` and `85.71%` in the `2000s` decade.
- **Kalutara (`206` eligible DataCards -> `60` `(event_date, district)` episodes, `33` unique serials):** `15` episodes (`25.0%`) occur within `<=3` days and `17` (`28.3%`) within `<=7` days; `51.67%` occur in `May/Oct/Nov` and `50.00%` in the `2000s` decade.
- **All `2,300` DesInventar records remain preserved** across all spatial confidence classes (`1,014` eligible vs `1,286` ineligible/ambiguous/unresolved/outside-basin).

### 3.2 Seasonally Matched & Buffered Background with Episode-Level Bootstrap CIs
The baseline comparison (`desinventar_vs_background_summary.csv`) used an **unmatched all-year background** and excluded only `day0`. Because DesInventar events are strongly seasonal (`38%–52%` in `May/Oct/Nov`), a **month-matched background excluding `±3` days around events** is more defensible. From [`desinventar_matched_background_audit.csv`](../../data/processed/national/rainfall/extremes/sensitivity/desinventar_matched_background_audit.csv) (`1,000` episode-level bootstrap resamples):

| Product & District | Metric | Unmatched Mean Diff (`mm`) | Seasonally Matched Mean Diff (`mm`) | Episode Bootstrap 95% CI (Mean Diff) | Matched Median Diff & 95% CI (`mm`) |
| --- | --- | ---: | ---: | --- | --- |
| RNL Ratnapura (`n=212`) | `day0_mm` | +4.95 | +3.77 | `[+1.86, +5.68]` | `+3.56 [+1.56, +5.64]` |
| RNL Ratnapura (`n=212`) | `prev_14d_mm` | +36.42 | +19.33 | `[+7.86, +31.70]` | `+22.11 [+5.19, +43.09]` |
| RNL Kalutara (`n=58`) | `day0_mm` | +26.97 | +22.82 | `[+15.58, +30.33]` | `+19.08 [+13.81, +29.87]` |
| RNL Kalutara (`n=58`) | `prev_14d_mm` | +111.02 | +63.50 | `[+34.35, +92.19]` | `+62.27 [+34.76, +130.67]` |
| SAT Ratnapura (`n=198`) | `day0_mm` | +5.71 | +4.56 | `[+2.00, +7.29]` | `+2.00 [-0.27, +5.13]` |
| SAT Ratnapura (`n=198`) | `prev_7d_mm` | +19.71 | +12.06 | `[+3.80, +21.12]` | `+11.11 [-1.10, +20.54]` |
| SAT Kalutara (`n=36`) | `day0_mm` | +28.57 | +27.20 | `[+16.16, +38.28]` | `+25.81 [+8.35, +41.62]` |
| SAT Kalutara (`n=36`) | `prev_7d_mm` | +65.94 | +44.36 | `[+12.39, +79.04]` | `+35.44 [-7.19, +74.08]` |

**Audit Finding:** Seasonal matching reduces the apparent antecedent rainfall contrast by ~`43%–48%` (`prev_14d`: `111.02` -> `63.50 mm` in Kalutara RNL; `36.42` -> `19.33 mm` in Ratnapura RNL), confirming that part of the unmatched baseline contrast was seasonal confounding. Mean differences remain positive under episode-level bootstrapping, but several SAT median-difference CIs cross zero, underscoring that coarse `0.05°` CHIRPS district means do not cleanly separate every event from seasonal background.

---

## 4. RNL vs. SAT Disagreement (`1998–2025` Common Complete Years, `10,227` Days)

Comparing both products over the **exact same `10,227` days** (removing `1981–1997` period mismatch; neither product is treated as ground truth):
1. **By Threshold ([`rnl_sat_disagreement_by_period_threshold.csv`](../../data/processed/national/rainfall/extremes/sensitivity/rnl_sat_disagreement_by_period_threshold.csv)):** `SAT/RNL` exceedance ratio grows monotonically with intensity (`1.245×` at `25 mm`, `1.610×` at `50 mm`, `1.776×` at `75 mm`, `1.973×` at `100 mm`), while pixel-day Jaccard/CSI agreement falls from `0.3627` (`25 mm`) to `0.2603` (`50 mm`), `0.2199` (`75 mm`), and `0.1734` (`100 mm`).
2. **By Season & Month:** At `50 mm/day`, relative `SAT/RNL` disagreement is highest in `SW_Monsoon_JJAS` (`2.297×`, `0.7276%` vs `0.3167%`) and `First_InterMonsoon_MAM` (`1.779×`), whereas `NE_Monsoon_DJF` has the highest pixel-day CSI (`0.3202`).
3. **By District ([`rnl_sat_disagreement_by_district.csv`](../../data/processed/national/rainfall/extremes/sensitivity/rnl_sat_disagreement_by_district.csv)):** Absolute `SAT - RNL` frequency gaps at `50 mm` are concentrated in wet-zone SW districts: `Kalutara` (`+1.7765%`), `Galle` (`+1.6914%`), `Matara` (`+1.3523%`), `Ratnapura` (`+1.3507%`), and `Kegalle` (`+1.3173%`).
4. **By Rolling Accumulation ([`rnl_sat_rolling_agreement.csv`](../../data/processed/national/rainfall/extremes/sensitivity/rnl_sat_rolling_agreement.csv)):** National-mean Pearson `r` increases from `0.8920` (1-day) to `0.9638` (3-day), `0.9901` (7-day), and `0.9965` (14-day), confirming that product disagreement stems from **daily disaggregation timing/peakedness**, not multi-day rainfall volume.

---

## 5. Statistical Interpretation & Restrictions

- All reported comparisons are **descriptive**; episode-level bootstrap CIs quantify sampling uncertainty across consolidated historical episodes without treating correlated pixel-days as independent.
- No causality, flood/landslide model accuracy, or predictive skill is claimed or implied. All original outputs, Kalu Ganga baselines, and risk-engine weights/thresholds remain completely unmodified.
