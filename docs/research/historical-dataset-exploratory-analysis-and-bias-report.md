# Historical Dataset Exploratory Analysis and Bias Assessment Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Research AOI (`79.90°E–80.70°E, 6.40°N–6.95°N`, `HydroBASINS L08 MAIN_BAS=4080049010`)  
**Analysis Pipeline:** [`historical_dataset_analysis.py`](file:///d:/ClimateGuard%20AI/backend/src/features/historical_dataset_analysis.py)  
**Machine-Readable Summary:** [`historical_dataset_analysis_summary.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/historical_dataset_analysis_summary.json)  
**QA Suite:** [`test_historical_dataset_analysis.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_historical_dataset_analysis.py)

---

## 1. Executive Summary

Deterministic exploratory analysis of the integrated DesInventar + CHIRPS v3.0 spatial evidence dataset (`2,300` DesInventar records, `16,740` CHIRPS `rnl` days, `10,531` CHIRPS `sat` days) confirms strong seasonal alignment with Sri Lanka's Southwest Monsoon onset (`May`: `382` eligible rows; `April`: `199` eligible rows) and elevated event-day/antecedent rainfall compared to background climatology. However, **severe structural, spatial, and reporting biases** prevent treating these records as an unbiased, independent ground-truth validation set:
1. **`86.19%` (`874/1,014`)** of eligible records cluster in the **`2000s`**, with **`0` records in `2020–2026`** (missing archive, not confirmed zero events).
2. **`1,014` eligible DataCard rows collapse to only `293` unique `(event_date, event_type)` storm-day episodes** and `63` `serial` codes (multi-GN pseudo-replication).
3. Only **`6` records (`0.26%` of `2,300`)** have verified point coordinates inside the candidate basin (all from `2007–2008`).
4. CHIRPS `rnl` and `sat` diverge substantially on storm days (`rnl` median `22.41 mm/day` vs. `sat` median `30.88 mm/day`, `p90`: `48.98` vs. `118.37 mm/day`).

No risk-engine weights, thresholds, or prediction models were trained or modified.

---

## 2. Dataset Inventory

| Dataset / Subset | Record Count | Date Range | Missingness / Exclusions |
|---|---:|---|---|
| **DesInventar Total** | `2,300` | `1974-10-01` to `2019-12-31` | `2,287` missing coords (`99.43%`), `492` missing `location`, `28` missing `division`, `2` invalid dates (`2005-02-30`, `2001-04-31`), `6` duplicate-flagged rows |
| **DesInventar Valid-Date** | `2,298` | `1974-10-01` to `2019-12-31` | `2` invalid dates excluded |
| **DesInventar Spatially Eligible** | `1,014` | `1974-10-01` to `2019-12-31` | `6` `VERIFIED_COORDINATES` + `1,008` non-dup `VERIFIED_ADMINISTRATIVE_LOCALITY` (`808` Ratnapura, `206` Kalutara) |
| **CHIRPS `rnl` Background** | `16,740` | `1981-01-01` to `2026-10-31` | `0` missing days (`100.0%` complete) |
| **CHIRPS `sat` Background** | `10,531` | `1998-01-01` to `2026-10-31` | `0` missing days (`100.0%` of `sat` period) |

---

## 3. Temporal Analysis & Event Independence

### 3.1 Decade & Seasonal Distribution
- **Decade Concentration (All `2,298` Valid-Date vs. `1,014` Eligible):**
  - `1970s`: `29` all / `8` eligible (`0.79%`)
  - `1980s`: `111` all / `17` eligible (`1.68%`)
  - `1990s`: `248` all / `77` eligible (`7.59%`)
  - **`2000s`: `1,606` all (`69.89%`) / `874` eligible (`86.19%`)**
  - `2010s`: `304` all / `38` eligible (`3.75%`)
  - **`2020–2026`:** **`0` records** — `MISSING_ARCHIVE` (`desinventar.lk` HTTP 500), **not** a confirmed zero-event period.
- **Monthly Seasonality (`1,014` Eligible):** Sharp peak in **May (`382`, `37.67%`)** and **April (`199`, `19.63%`)**, followed by **August (`75`)**, **November (`69`)**, **June (`57`)**, and **July/October (`51` each)** — matching Southwest Monsoon onset and inter-monsoonal convection.

### 3.2 Event Independence Audit
| Metric | All Valid-Date (`2,298` Rows) | Spatially Eligible (`1,014` Rows) | Implication |
|---|---:|---:|---|
| **DataCard Rows** | `2,298` | `1,014` | Sub-DSD GN/village reporting unit |
| **Unique `(event_date, event_type)` Episodes** | **`677`** | **`293`** | Multiple GN DataCards share a single storm day |
| **Unique `serial` Campaign Codes** | **`306`** | **`63`** | Single disasters (e.g. `FL2008`) span dozens of rows |

**Critical Finding:** Treating `1,014` rows as `1,014` independent events would inflate effective sample size by **`3.46×`** (`1,014 / 293`).

---

## 4. Spatial Analysis (`2,300` Records)

- **Confidence Classes:** `VERIFIED_COORDINATES` (`6`), `VERIFIED_ADMINISTRATIVE_LOCALITY` (`1,014` total: `6` duplicate-flagged), `VERIFIED_OUTSIDE_CANDIDATE_BASIN` (`290`), `AMBIGUOUS_LOCALITY` (`373`), `UNRESOLVED_LOCALITY` (`134`), `ADMINISTRATIVE_ONLY` (`483`).
- **Eligible Hazard Mix (`1,014`):** `FLOOD` (`749`, `73.87%`), `HEAVY RAINS` (`141`, `13.91%`), `LANDSLIDE` (`116`, `11.44%`), `URBAN FLOOD` (`5`), `LAND SUBSIDENCE` (`3`).
- **Boundary Uncertainty:** `123` eligible GN polygons intersect the candidate HydroBASINS L08 divide (`BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE`); it cannot be assumed all events in those GNs occurred inside Kalu Ganga.

---

## 5. Rainfall Analysis (`rnl` and `sat` Strictly Separate)

### 5.1 Eligible Records (`n = 1,014`) vs. Background Climatology

| Metric | `rnl` Valid / Missing | `rnl` Mean | `rnl` Median (`p50`) | `rnl` `p90` | `rnl` Max | `sat` Valid / Missing | `sat` Mean | `sat` Median (`p50`) | `sat` `p90` | `sat` Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Background Daily** | `16,740 / 0` | `10.19` | `6.00` | `25.19` | `218.42` | `10,531 / 0` | `10.41` | `4.80` | `28.00` | `149.98` |
| **`event_date_rain_mm` (`t` incl.)** | `1,006 / 8` | `25.74` | `22.41` | `48.98` | `119.51` | `950 / 64` | `48.17` | `30.88` | `118.37` | `137.47` |
| **`prev_1d_rain_mm` (`t-1`)** | `1,006 / 8` | `26.47` | `24.19` | `58.50` | `119.51` | `950 / 64` | `29.28` | `27.16` | `54.83` | `124.37` |
| **`prev_3d_rain_mm` (`t-3..t-1`)** | `1,006 / 8` | `76.50` | `60.20` | `158.86` | `266.17` | `950 / 64` | `60.88` | `51.92` | `127.63` | `214.43` |
| **`prev_7d_rain_mm` (`t-7..t-1`)** | `1,006 / 8` | `137.44` | `120.69` | `299.18` | `340.86` | `950 / 64` | `127.89` | `101.68` | `267.18` | `346.71` |
| **`prev_14d_rain_mm` (`t-14..t-1`)** | `1,006 / 8` | `230.16` | `214.21` | `402.08` | `523.72` | `950 / 64` | `217.66` | `212.61` | `365.67` | `516.53` |
| **`api_7d_mm` (`t-7..t-1`)** | `1,006 / 8` | `82.33` | `71.20` | `177.40` | `231.37` | `950 / 64` | `74.38` | `68.64` | `131.16` | `210.57` |

- **By Hazard (`rnl`):** `FLOOD` (`n=742`) event-day median `25.92 mm/day`, `prev_14d` median `244.05 mm`; `LANDSLIDE` (`n=116`) event-day median `25.95 mm/day`, `prev_14d` median `202.95 mm`; `HEAVY RAINS` (`n=140`) event-day median `9.45 mm/day`, `prev_14d` median `159.95 mm`.

---

## 6. Evidence-Quality Comparisons

| Evidence Class | Count | `rnl` Event-Day Median (`Mean`) | `rnl` `prev_14d` Median | `sat` Event-Day Median |
|---|---:|---:|---:|---:|
| `COORDINATE_VERIFIED_RAINFALL_AVAILABLE` | `6` | `22.79` (`22.89`) | `212.11` | `29.34` |
| `ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE` | `877` | `24.52` (`26.39`) | `233.69` | `30.88` |
| `BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE` | `123` | `17.20` (`21.27`) | `191.15` | `15.34` |

**Statistical Interpretability:** Differences across evidence classes are **not** statistically interpretable for causal or physical inference: `COORDINATE_VERIFIED` (`n=6`, all `2007–2008`) is too small for parametric testing, and `BOUNDARY_INTERSECTION_UNCERTAINTY` (`n=123`) has lower medians likely because divide-straddling GNs include events outside Kalu Ganga's core rainfall footprint.

---

## 7. Bias, Limitations & QA Results

- **Key Biases & Confounders:** `2000s` digitization surge (`86.19%` of eligible rows), `2020–2026` missing portal data, `99.43%` ungeocoded events, `3.46×` DataCard pseudo-replication, `0.05°` (~5.5 km) CHIRPS grid smoothing, `rnl` (ERA5) vs. `sat` (IMERG-Late) storm-day divergence, and non-climatic confounders (cut-slope failures, drainage encroachment, land-cover change).
- **QA Test Results (`test_historical_dataset_analysis.py`):** **`4/4` passed in `0.40s`**, verifying independent hand-calculated statistics with `None` preservation, inventory/independence counts, `rnl`/`sat` separation, evidence-class counts, and deterministic JSON reproducibility.
