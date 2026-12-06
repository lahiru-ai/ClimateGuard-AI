# Baseline Provenance Completion Report

**Completion Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**V2 Manifest:** [`baseline_evaluation_manifest_v2.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_evaluation_manifest_v2.json)  
**Preserved V1 Manifest:** [`baseline_evaluation_manifest.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_evaluation_manifest.json) (untouched)  
**Evaluation Module:** [`baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/src/models/baseline_evaluation.py)  
**QA Suite:** [`test_baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_baseline_evaluation.py) (`7/7 passed in 0.50s`)

---

## 1. Metadata Added to Close Baseline Integrity Gaps

All five metadata gaps identified in [`baseline-integrity-review.md`](file:///d:/ClimateGuard%20AI/docs/research/baseline-integrity-review.md) have been resolved in the versioned **`2.0`** manifest without altering risk-engine logic, weights, thresholds, or the original v1 baseline file:

1. **Source File SHA-256 Hashes (Actually Consumed Files Only):**
   - `data/weather.db`: `98b537e2bc6635a07110479ae89e87746a78c66f3a4ea64b28b206855bb88d29`
   - `data/geo/dem/kalu_ganga_terrain_summary.json`: `c15cd5dec73563b102381b31d25f3cac1c47b1996ada52667c78b8d13e85a010`
   - `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc`: `17afdcbf5618a717b1377b3c21c4551bf6dd873987d13a97f2d1c269dd5ba44f`
   - `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json`: `11d838c741266730402295194c3853cce002ab4e2f20600607be3222db32abce`
2. **Execution Provenance:**
   - `generation_timestamp`: `2026-12-05T19:12:52.214658+05:30` (timezone-aware wall-clock generation time, separate from `reference_assessment_timestamp`: `2026-11-26T22:30:00+05:30`).
   - `evaluation_script_sha256`: SHA-256 of `backend/src/models/baseline_evaluation.py` computed dynamically at runtime.
   - `application_name` / `application_version`: `ClimateGuard AI Research API` / `0.7.0-prototype`.
   - `python_version` (`3.14.7`) and `dependency_versions` (`numpy 2.5.3`, `pydantic 2.14.4`, `fastapi 0.165.0`, `sqlite3 3.50.4`).
3. **Weather Database Coverage Metadata:**
   - `earliest_observation_timestamp`: `2026-11-23T00:00:00+05:30`
   - `latest_observation_timestamp`: `2026-11-26T22:00:00+05:30`
   - `past_observations_count`: `855` (`is_forecast = 0`)
   - `forecast_observations_count`: `225` (`is_forecast = 1`)
   - `timezone_and_timestamp_interpretation`: `ISO-8601 Asia/Colombo (+05:30); past hours have is_forecast=0, future hours have is_forecast=1.`
4. **V1 Baseline Preservation & Equivalence:**
   - `baseline_v1_link.reproduces_v1_baseline_outputs = true` (station assessments, edge cases, and model configuration match v1 bit-for-bit).

---

## 2. Unavailable Metadata & Scientific Status

- **Unavailable Ground-Truth Metadata:** No local physical rain-gauge, river-stage, or NBRO landslide inventory files exist to hash or evaluate.
- **Scientific Validation Status:** Remains **`UNVALIDATED_NO_LOCAL_GROUND_TRUTH`**. Completing reproducibility provenance does **not** constitute scientific or predictive validation.
