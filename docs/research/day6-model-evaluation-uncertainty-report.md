# ClimateGuard AI — Day 6 Model Evaluation & Uncertainty Reporting

**Date**: 2026-11-25  
**Base Commit**: `bac6b3e`  
**Status**: Complete (66/66 tests passing; awaiting approval for Day 7)  

---

## 1. What Was Implemented

1. **Evaluation Framework & Anti-Leakage Splitters** ([backend/src/models/evaluation.py](file:///d:/ClimateGuard%20AI/backend/src/models/evaluation.py)):
   - `ModelEvaluator`: Computes binary classification and event-detection metrics (`confusion_matrix`, `precision`, `recall`, `f1_score`, `specificity`, `balanced_accuracy`, `false_alarm_rate`, `missed_event_rate`, `detection_lead_time_hours`). Refuses empty datasets, missing labels, or synthetic evaluation unless explicitly flagged `allow_synthetic_unit_test=True`. Gates probabilistic metrics (`Brier score`, `log loss`, `calibration`) as `NOT_APPLICABLE` until calibrated probability models exist.
   - `ValidationSplitter`: Implements `chronological_split`, `rolling_origin_splits`, `event_grouped_split`, and `spatial_holdout_split` to prevent temporal, event, and spatial leakage.
   - `EvaluationReadinessSummary`: Separates 7 evaluation dimensions (`input_data_quality`, `evidence_quality`, `risk_classification`, `predictive_performance`, `model_uncertainty`, `geographic_coverage`, `temporal_coverage`).
2. **Structured Uncertainty Reporting & Cross-Engine Consistency** ([backend/src/models/uncertainty.py](file:///d:/ClimateGuard%20AI/backend/src/models/uncertainty.py)):
   - `UncertaintyReporter`: Builds `UncertaintyReport` from `FloodRiskAssessment` or `LandslideRiskAssessment` with missing inputs, provenance, data age, resolutions, coverage, unverified terrain/historical flags, model limitations, unreliability reasons, and explicit 4-way conceptual separation (`evidence_quality`, `model_uncertainty_level`, `prediction_probability_status`, `operational_warning_status`).
   - `check_cross_engine_consistency`: Verifies consistent station ID, timestamps, freshness, disclaimers, `is_official_warning == False`, AOI containment, and missing-data behavior across flood and landslide engines.
3. **NBRO Strict `>` Boundary Correction**:
   - Updated `backend/config.py`, `data/reference/official_thresholds.json`, `open_meteo_collector.py`, and `landslide_risk_engine.py` to use strict greater-than (`>`) comparisons (`>75 mm/24h`, `>100 mm/24h`, `>150 mm/24h`, `>75 mm/1h`), exact wording, `unit="mm"`, and `source_url="https://www.nbro.gov.lk/"`.

---

## 2. What Can Be Evaluated Now vs. What Requires Real Data

| Dimension | Current Status |
|---|---|
| **Input Data Quality, Freshness, Provenance, Uncertainty, Cross-Engine Consistency** | **Computable Now** (via `UncertaintyReporter` & `DataQualityValidator`). |
| **Real-World Predictive Performance (Precision, Recall, F1, FAR, Lead Time)** | **UNVALIDATED — Requires Real Historical Archives** (no local DMC/NBRO/Irrigation Dept event logs or historical rainfall exist yet). |
| **Probabilistic Calibration (Brier Score, Log Loss, Reliability)** | **NOT APPLICABLE** (prototype outputs uncalibrated heuristic indices, not probabilities). |

---

## 3. Automated Test Results

Added 6 Day 6 tests in [test_evaluation_and_uncertainty.py](file:///d:/ClimateGuard%20AI/backend/tests/test_evaluation_and_uncertainty.py):

- `python -m pytest backend/tests`: **66 passed in 0.39s**
- `python -m unittest discover -s backend/tests -v`: **Ran 66 tests in 0.091s — OK**
