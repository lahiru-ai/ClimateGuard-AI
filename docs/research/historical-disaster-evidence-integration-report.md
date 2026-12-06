# Historical Disaster Evidence Integration and Spatial Research Dataset Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Basin Candidate Boundary (`HydroBASINS L08 MAIN_BAS=4080049010`)  
**Integration Module:** [`historical_evidence_integration.py`](file:///d:/ClimateGuard%20AI/backend/src/features/historical_evidence_integration.py)  
**Output Dataset:** [`desinventar_chirps_spatial_evidence.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_chirps_spatial_evidence.json)  
**QA Suite:** [`test_historical_evidence_integration.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_historical_evidence_integration.py)

---

## 1. Executive Summary

Completed CHIRPS v3.0 daily/rolling rainfall features (`rnl`: `1981–2026-10`; `sat`: `1998–2026-10`, kept strictly separate) were integrated with the `2,300` spatially classified DesInventar hydro-meteorological records (`1974–2019`).

- **`1,014` records (`44.09%`)** are spatially eligible, non-duplicate, valid-date records inside or intersecting the candidate Kalu Ganga basin (`6` with `VERIFIED_COORDINATES` + `1,008` non-duplicate `VERIFIED_ADMINISTRATIVE_LOCALITY` GN polygon matches).
- Of those `1,014` eligible records, **`1,006`** have complete `14`-day antecedent CHIRPS `rnl` windows (`8` pre-1981 records are incomplete), and **`950`** have complete `14`-day antecedent CHIRPS `sat` windows (`64` pre-1998 records are incomplete).
- **`1,286` records (`55.91%`)** are excluded from basin rainfall evidence due to unresolved/ambiguous/admin-only spatial status (`989`), verified outside-basin location (`289`), duplicate flags (`6`), or invalid calendar dates (`2`).

No Flood or Landslide risk-engine weights or thresholds were modified, and no model calibration was performed.

---

## 2. Spatial Eligibility & Window Definitions

### 2.1 Spatial Eligibility Separation
- **Eligible (`1,014`):** `VERIFIED_COORDINATES` (`6`) and non-duplicate, valid-date `VERIFIED_ADMINISTRATIVE_LOCALITY` (`1,008`, explicitly flagged as GN polygon attribution rather than exact event point coordinates).
- **Boundary-Intersection Uncertainty Preserved:** `123` eligible `VERIFIED_ADMINISTRATIVE_LOCALITY` records fall in GN polygons with `candidate_basin_intersection_status = "INTERSECTS_CANDIDATE_BASIN_BOUNDARY"`.
- **Excluded (`1,286`):** `VERIFIED_OUTSIDE_CANDIDATE_BASIN` (`289` non-duplicate), `AMBIGUOUS_LOCALITY` / `UNRESOLVED_LOCALITY` / `ADMINISTRATIVE_ONLY` (`989`), `DUPLICATE_EXCLUDED` (`6`), and `INVALID_DATE_EXCLUDED` (`2`).

### 2.2 Rainfall Window Definitions (`rnl` and `sat` Kept Separate)
| Field | Definition | Event Date `t` Included? |
|---|---|---|
| `event_date_rain_mm` | `R(t)` on event date `t` | **Included** |
| `prev_1d_rain_mm` | `R(t - 1 day)` | **Excluded** |
| `prev_3d_rain_mm` | `sum_{d=1..3} R(t - d)` | **Excluded** |
| `prev_7d_rain_mm` | `sum_{d=1..7} R(t - d)` | **Excluded** |
| `prev_14d_rain_mm` | `sum_{d=1..14} R(t - d)` | **Excluded** |
| `api_7d_mm` | `sum_{d=1..7} (0.85^d * R(t - d))` | **Excluded** |

All antecedent windows enforce `100%` calendar-day completeness; missing days remain `null` (never `0.0`).

---

## 3. Event Evidence Classification Counts (`2,300` Total Records)

| Evidence Classification | Record Count | % of Total | Disposition |
|---|---:|---:|---|
| `ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE` | **`877`** | `38.13%` | Contained in candidate basin; `rnl` 14d window complete (GN polygon only) |
| `BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE` | **`123`** | `5.35%` | Intersects candidate basin boundary; `rnl` 14d window complete |
| `ADMIN_LOCALITY_VERIFIED_RAINFALL_INCOMPLETE` | **`8`** | `0.35%` | Pre-1981 (`1970s`) eligible records; `rnl` & `sat` windows `null` |
| `COORDINATE_VERIFIED_RAINFALL_AVAILABLE` | **`6`** | `0.26%` | Verified point coordinates inside candidate basin; `rnl` & `sat` complete |
| `SPATIALLY_UNRESOLVED` | **`989`** | `43.00%` | `AMBIGUOUS_LOCALITY`, `UNRESOLVED_LOCALITY`, or `ADMINISTRATIVE_ONLY` (excluded) |
| `OUTSIDE_CANDIDATE_BASIN` | **`289`** | `12.57%` | `VERIFIED_OUTSIDE_CANDIDATE_BASIN` (excluded; rainfall `null`) |
| `DUPLICATE_EXCLUDED` | **`6`** | `0.26%` | `duplicate_review_flag=True` (excluded; rainfall `null`) |
| `INVALID_DATE_EXCLUDED` | **`2`** | `0.09%` | `2005-02-30`, `2001-04-31` (excluded) |
| **Total** | **`2,300`** | **`100.00%`** | `100%` accounted for |

---

## 4. Bias, Duplicate, and Spatial Uncertainty Audit

1. **Severe 2000s Reporting / Digitization Bias:**
   - All `2,300` records by decade: `1970s` (`29`), `1980s` (`111`), `1990s` (`248`), **`2000s` (`1,606`, `69.8%`)**, `2010s` (`304`), `invalid_date` (`2`).
   - Eligible `1,014` records by decade: `1970s` (`8`), `1980s` (`17`), `1990s` (`77`), **`2000s` (`874`, `86.19%`)**, `2010s` (`38`).
   - Post-2019 gap: `0` records for `2020–2026` (`desinventar.lk` HTTP 500).
2. **Selection Bias by Hazard & Geometry:**
   - Eligible `1,014` records by hazard: `FLOOD` (`749`), `HEAVY RAINS` (`141`), `LANDSLIDE` (`116`), `URBAN FLOOD` (`5`), `LAND SUBSIDENCE` (`3`).
   - Only `6` records (`0.59%` of eligible) have exact point coordinates, all from `2007–2008`.
3. **Spatial Support Mismatch:**
   - GN polygons (`~1–15 km²`) are matched to `0.05°` (`~5.5 km`) CHIRPS AOI-averaged rainfall; `123` eligible GN polygons intersect the unverified candidate HydroBASINS boundary.
   - Temporal overlap with CHIRPS rainfall reflects data availability only and **never** establishes physical causation.

---

## 5. Quality Assurance Results

Executed `python -m pytest tests/test_historical_evidence_integration.py -v`: **`4 passed in 0.39s`**:
- `test_total_counts_and_reproducibility` — **PASSED** (`2,300` total, `1,014` eligible, `1,006` `rnl` 14d, `950` `sat` 14d, bit-identical to exported JSON)
- `test_window_definitions_exclude_event_date_from_antecedent` — **PASSED** (`event_date_rain_mm` includes `t`; `prev_1d..14d` exclude `t`)
- `test_rnl_sat_separation_and_missing_data_preserved` — **PASSED** (`8` pre-1981 records have `null` rainfall, never `0.0`)
- `test_boundary_intersection_duplicates_and_exclusions` — **PASSED** (`123` boundary-intersection uncertainty, `6` duplicates, `2` invalid dates, `289` outside-basin excluded)
