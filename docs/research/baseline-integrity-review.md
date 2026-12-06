# Baseline Integrity and Reproducibility Review

**Review Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Reviewed Artifacts:** [`baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/src/models/baseline_evaluation.py), [`baseline_evaluation_manifest.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_evaluation_manifest.json), [`test_baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_baseline_evaluation.py), [`baseline-evaluation-report.md`](file:///d:/ClimateGuard%20AI/docs/research/baseline-evaluation-report.md), [`baseline-dataset-coverage-report.md`](file:///d:/ClimateGuard%20AI/docs/research/baseline-dataset-coverage-report.md)  
**Machine-Readable Review:** [`baseline_integrity_review.json`](file:///d:/ClimateGuard%20AI/data/processed/evaluation/baseline_integrity_review.json)

---

## 1. Executive Verdict: `REPRODUCIBLE_WITH_METADATA_GAPS`

Independent double-execution of `run_baseline_evaluation()` confirmed **bit-exact determinism** (`repeated_run_exact_match = true`, `matches_saved_manifest = true`, `0` differences across all `9` stations and `2` edge cases). Every evaluated input is transparently labeled as non-ground-truth, missing values remain `None`, unvalidated D8/TWI indicators remain excluded, and no output claims predictive accuracy, probabilities, or official warnings.

However, **five provenance metadata fields** are currently absent from `baseline_evaluation_manifest.json` itself (though verified externally during this review) and should be embedded in future evaluation runs.

---

## 2. Reproducibility & Metadata Audit

| Metadata Item | Present in Manifest? | Verified External Value / Gap Note |
|---|---|---|
| Reference assessment timestamp & timezone | **Yes** | `2026-11-26T22:30:00+05:30` |
| Model weights, thresholds, cutoffs | **Yes** | `ProvisionalFloodWeights`, `ProvisionalLandslideWeights`, `NBRO_THRESHOLDS` |
| Python version | **Yes** | `3.14.7` |
| Input availability, `None` values, excluded indicators | **Yes** | `api_7d_mm=null`, `flow_accumulation_cells` & `twi` excluded |
| Uncertainty & evidence quality | **Yes** | `ELEVATED_UNCERTAINTY`, `Moderate` evidence quality, `is_official_warning=False` |
| **Source dataset SHA-256 hashes** | **Missing in manifest** | Verified externally: `weather.db` SHA-256 = `98b537e2...` |
| **Evaluation script SHA-256 & app version** | **Missing in manifest** | Verified externally: `baseline_evaluation.py` SHA-256 = `9ba20fee...` |
| **Dependency versions** | **Missing in manifest** | Verified externally: `numpy 2.5.3`, `pydantic 2.14.4`, `fastapi 0.165.0`, `sqlite3 3.50.4` |
| **Wall-clock generation timestamp** | **Missing in manifest** | Only fixed `reference_assessment_time` is stored |
| **Exact `weather.db` min/max ISO timestamps** | **Missing in manifest** | Verified externally: `2026-11-23T00:00:00+05:30` to `2026-11-26T22:00:00+05:30` (`855` past rows) |

---

## 3. Data Provenance & Scientific Communication Review

- **Provenance Separation:** All local datasets are explicitly tagged `is_ground_truth: false` across `satellite_and_reanalysis_estimate` (`CHIRPS rnl`), `satellite_estimate` (`CHIRPS sat`, `WorldCover`), `model_estimated` (`Open-Meteo NWP`), `satellite_estimated_dsm` (`Copernicus DEM`), `derived_candidate_model_data` (`HydroSHEDS`), `model_predicted_soil_properties` (`SoilGrids`), and `historical_administrative_event_record` (`DesInventar`). Zero synthetic test data is mixed into the 9-station baseline.
- **Communication Safeguards:** Confirmed zero claims of validated predictive accuracy, official DMC/NBRO/Irrigation warnings, calibrated probabilities, or confirmed safety from `Low` classifications.

---

## 4. QA Test Results & Remaining Blockers

- **Expanded QA Suite ([`test_baseline_evaluation.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_baseline_evaluation.py)):** **`6/6` passed in `0.33s`**, adding tests for missing SQLite DB handling, unknown/invalid timestamp rejection (`DataQualityError`/`ValueError`), manifest completeness, unavailable indicators (`verified_soil_properties`, `verified_geological_unit`, `verified_land_cover_class`, `verified_historical_landslide_records`), repeated execution consistency, and non-ground-truth labeling.
- **Remaining Blockers for Scientific Validation:** `0` local physical rain gauges (`REQ-MET-2026-01`), `0` river stage/discharge gauges (`REQ-IRR-2026-01`), `0` NBRO landslide inventories (`REQ-NBRO-2026-01`), `0` GSMB `1:100k` geology, and `0` `2020–2026` DesInventar records.
