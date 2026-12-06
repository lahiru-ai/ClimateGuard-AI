# Historical Rainfall Feature Pipeline & DesInventar Event Dataset Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Research AOI (`79.90°E–80.70°E, 6.40°N–6.95°N`, `176` strict `0.05°` pixels)  
**Pipeline Module:** [`historical_chirps_features.py`](file:///d:/ClimateGuard%20AI/backend/src/features/historical_chirps_features.py)  
**QA Test Suite:** [`test_historical_chirps_features.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_historical_chirps_features.py)

---

## 1. Existing Integration Audit (Phase 1)

Inspection of [`feature_engineer.py`](file:///d:/ClimateGuard%20AI/backend/src/features/feature_engineer.py), `backend/src/models/`, and `data/` confirmed:
- `CausalFeatureEngineer` in `feature_engineer.py` is strictly an **hourly** operational feature engineer (`1h`, `3h`, `6h`, `24h`, `72h`, `api_7d`) built for Open-Meteo / station `RainfallObservation` streams.
- Prior to this work, CHIRPS v3.0 daily archives (`data/raw/chirps_v3/`) were **only acquired and stored** and were **not** integrated into any historical feature pipeline or DesInventar alignment dataset.
- Existing `FloodRiskEngine` and `LandslideRiskEngine` weights and thresholds were left completely unmodified.

---

## 2. Source Data & Provenance

| Dataset | Role | Coverage | Provenance & Tier | Local Artifact |
|---|---|---|---|---|
| **CHIRPS v3.0 Daily `rnl`** | Historical daily & antecedent rainfall | `1981-01-01` to `2026-10-31` (`16,740` days) | `remote_estimate` (`is_physical_observation=false`), ERA5-disaggregated, `0.05°` (`~5.5 km`), `mm/day` | `data/raw/chirps_v3/daily_rnl_aoi/*.npz` (`46` files) |
| **CHIRPS v3.0 Daily `sat`** | Historical daily & antecedent rainfall | `1998-01-01` to `2026-10-31` (`10,531` days) | `remote_estimate` (`is_physical_observation=false`), IMERG-Late-V07-disaggregated, `0.05°`, `mm/day` | `data/raw/chirps_v3/daily_sat_aoi/*.npz` (`29` files) |
| **CHIRPS v3.0 Monthly AOI** | Monthly mass-conservation reference | `1981-01` to `2026-10` (`550` months) | `remote_estimate`, Final COGs | `data/raw/chirps_v3/monthly_aoi/chirps_v3_monthly_1981_2026_aoi.npz` |
| **UNDRR DesInventar (`lka`)** | Historical disaster records (Ratnapura & Kalutara) | `1974-10-01` to `2019-12-31` (`2,300` rows) | Official portal export (`report_excel.jsp`), District/DSD | [`desinventar_ratnapura_kalutara_hydro_events.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_ratnapura_kalutara_hydro_events.json) |
| **HydroBASINS L08 Candidate** | Candidate basin spatial filter | `MAIN_BAS=4080049010` (`9` sub-basins) | `candidate_unverified` (`is_official_government_data=false`) | [`kalu_ganga_hydrobasins_l08_candidate.geojson`](file:///d:/ClimateGuard%20AI/data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson) |

---

## 3. Historical Rainfall Feature Definitions (Phase 2)

Features are computed **separately** for `rnl` ([`chirps_v3_historical_features_rnl.csv`](file:///d:/ClimateGuard%20AI/data/processed/chirps_v3/chirps_v3_historical_features_rnl.csv)) and `sat` ([`chirps_v3_historical_features_sat.csv`](file:///d:/ClimateGuard%20AI/data/processed/chirps_v3/chirps_v3_historical_features_sat.csv)) under a **strict `100%` calendar-day completeness rule** (if any day in a window is missing or `None`, the window returns `None`, never `0.0`):

| Feature Column | Definition | Window / Formula | Units |
|---|---|---|---|
| `daily_rain_mm` | Strict `176`-pixel AOI mean on calendar date `t` | `R(t)` | `mm/day` (NOT hourly) |
| `aoi_max_mm` | Max single `0.05°` pixel inside AOI on date `t` | `max(R_px(t))` | `mm/day` |
| `roll_1d_mm` | Rolling 1-day accumulation | `R(t)` | `mm/day` |
| `roll_3d_mm` | Rolling 3-day accumulation | `sum_{i=0..2} R(t - i)` | `mm` |
| `roll_7d_mm` | Rolling 7-day accumulation | `sum_{i=0..6} R(t - i)` | `mm` |
| `ant_3d_mm` | Strictly prior 3-day antecedent sum | `sum_{i=1..3} R(t - i)` | `mm` |
| `ant_7d_mm` | Strictly prior 7-day antecedent sum | `sum_{i=1..7} R(t - i)` | `mm` |
| `ant_14d_mm` | Strictly prior 14-day antecedent sum | `sum_{i=1..14} R(t - i)` | `mm` |
| `api_7d_mm` | 7-day Antecedent Precipitation Index (`k = 0.85`) | `sum_{d=1..7} 0.85^d * R(t - d)` | `mm` (weighted) |
| `daily_percentile` | Empirical rank percentile within product's valid days | `100 * rank / N_valid` (`rnl`: `N=16,740`; `sat`: `N=10,531`) | `%` (`0–100`) |

---

## 4. Coverage & Missingness

| Product | Total Rows | `daily_rain_mm` / `roll_1d_mm` | `roll_3d_mm` | `roll_7d_mm` | `ant_3d_mm` | `ant_7d_mm` / `api_7d_mm` | `ant_14d_mm` | Boundary `None` Cause |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`rnl` (`1981-01-01..2026-10-31`)** | `16,740` | `16,740` | `16,738` | `16,734` | `16,737` | `16,733` | `16,726` | Strict start-of-series boundary (`1981-01-01..14`) |
| **`sat` (`1998-01-01..2026-10-31`)** | `10,531` | `10,531` | `10,529` | `10,525` | `10,528` | `10,524` | `10,517` | Strict start-of-series boundary (`1998-01-01..14`) |

- **Monthly Aggregation Consistency:** `rnl` **`550 / 550`** complete months (`max_abs_diff = 1.5e-05 mm`, `0` partial months); `sat` **`346 / 346`** complete months (`max_abs_diff = 9e-06 mm`, `0` partial months).

---

## 5. DesInventar Event Alignment & Spatial Limitations (Phases 3 & 4)

Output dataset: [`desinventar_chirps_research_dataset.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_chirps_research_dataset.json).

### 5.1 Temporal & Spatial Breakdown (`2,300` Total Records)

| Metric / Category | Count | % of Total | Notes / Disposition |
|---|---:|---:|---|
| **Total DesInventar Records** | **`2,300`** | `100.00%` | Ratnapura (`1,650`) + Kalutara (`650`), `1974-10-01` to `2019-12-31` |
| **Valid Calendar Dates** | **`2,298`** | `99.91%` | Excludes `2` invalid dates (`2005-02-30`, `2001-04-31`) |
| **Temporal Overlap — CHIRPS `rnl`** | **`2,267`** | `98.57%` | All `2,267` have full `14`-day antecedent windows (`31` pre-1981 outside) |
| **Temporal Overlap — CHIRPS `sat`** | **`1,998`** | `86.87%` | All `1,998` have full `14`-day antecedent windows (`300` pre-1998 outside) |
| **`VERIFIED_COORDINATES_INSIDE_CANDIDATE_BASIN`** | **`6`** | `0.26%` | **`validation_eligible_count = 6`** (valid date, non-duplicate, inside `4080049010`) |
| **`VERIFIED_COORDINATES_OUTSIDE_CANDIDATE_BASIN`** | **`7`** | `0.30%` | Excluded; `rnl_features` and `sat_features` set to `null` |
| **`LOCALITY_GN_OR_DSD_ONLY`** | **`1,804`** | `78.43%` | Excluded from point-verified validation (`1,796` after invalid-date/dup exclusions) |
| **`ADMINISTRATIVE_ONLY`** | **`483`** | `21.00%` | Excluded from point-verified validation (`no_verified_event_coordinates`) |
| **Duplicate-Flagged (`duplicate_review_flag=True`)** | **`6`** | `0.26%` | `3` impact-signature duplicate groups excluded from validation eligibility |

### 5.2 Critical Spatial Limitations
1. **Only `6` of `2,300` records (`0.26%`)** have verified coordinates inside the candidate Kalu Ganga basin; **`99.43%` (`2,287`)** lack coordinates entirely.
2. **District/DSD records cannot be treated as basin-verified:** `11` of `32` Ratnapura/Kalutara DSDs have centroids outside the candidate Kalu Ganga watershed.
3. **Temporal overlap does not establish causation:** Matching an event date to CHIRPS AOI rainfall provides screening context only and does not prove physical causation or validate predictive flood/landslide models.

---

## 6. Quality Assurance Test Results (Phase 5)

Executed `python -m pytest tests/test_historical_chirps_features.py -v`: **`5 passed in 2.87s`**:
- `test_missing_date_handling_preserves_none_never_zero` — **PASSED**
- `test_rolling_windows_and_api_7d_exact_values` — **PASSED**
- `test_leap_years_and_boundary_dates` — **PASSED**
- `test_rnl_and_sat_separation_enforced` — **PASSED**
- `test_duplicate_events_and_spatial_exclusions_on_real_desinventar` — **PASSED**

---

## 7. Integration Readiness

- **Ready for Exploratory & Screening Research:** Continuous `1981–2026-10` (`rnl`) and `1998–2026-10` (`sat`) daily and rolling-window features are reproducible, gap-safe, and cleanly separated by product.
- **Blocked for Independent Model Validation:** With only **`6`** basin-verified geocoded DesInventar events and zero local Meteo rain gauges / Irrigation river gauges / NBRO landslide inventories, empirical model calibration or ROC/PR validation remains **blocked** until GN/locality geocoding and institutional ground-truth datasets are obtained.
