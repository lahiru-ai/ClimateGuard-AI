"""
ClimateGuard AI - Model Evaluation & Validation Architecture (Day 6)
Provides classification and event-detection metrics, strict separation of
evaluation dimensions, and temporal/spatial/event-grouped validation splitters.

IMPORTANT:
- The current project has NO verified local historical rainfall/disaster archives.
- Therefore, predictive performance on real Sri Lankan disasters is UNVALIDATED.
- Synthetic data must NEVER be reported as real-world predictive accuracy.
- Probabilistic metrics (Brier score, log loss, reliability) are gated until
  calibrated probability models exist.
"""

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import math

from backend.src.features.data_quality import DataQualityValidator


class InsufficientEvaluationDataError(ValueError):
    """Raised when evaluation datasets are empty, missing labels, or invalid."""


class SpatialTemporalLeakageError(ValueError):
    """Raised when train/test splits leak across time, events, or held-out locations."""


@dataclass
class ClassificationMetricsReport:
    """Binary classification & event-detection metrics (computable once real labels exist)."""
    sample_count: int
    positive_count: int
    negative_count: int
    confusion_matrix: Dict[str, int]  # tp, fp, tn, fn
    precision: Optional[float]
    recall: Optional[float]
    f1_score: Optional[float]
    specificity: Optional[float]
    balanced_accuracy: Optional[float]
    false_alarm_rate: Optional[float]
    missed_event_rate: Optional[float]
    is_synthetic_test_only: bool
    validation_status: str
    probabilistic_metrics_status: str = (
        "NOT_APPLICABLE: Current prototype outputs uncalibrated heuristic indices, not calibrated probabilities."
    )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EvaluationReadinessSummary:
    """
    Separates the 7 evaluation dimensions without collapsing them into one score.
    """
    input_data_quality: str
    evidence_quality: str
    risk_classification: str
    predictive_performance: str
    model_uncertainty: str
    geographic_coverage: str
    temporal_coverage: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ModelEvaluator:
    """Computes classification and event-detection metrics with strict provenance guards."""

    def _safe_div(self, num: float, den: float) -> Optional[float]:
        return round(num / den, 4) if den > 0 else None

    def compute_classification_metrics(
        self,
        y_true: Sequence[Optional[int]],
        y_pred: Sequence[Optional[int]],
        is_synthetic_data: bool = False,
        allow_synthetic_unit_test: bool = False,
    ) -> ClassificationMetricsReport:
        """
        Compute confusion matrix, precision, recall, F1, specificity, balanced accuracy,
        false alarm rate, and missed event rate.
        """
        if is_synthetic_data and not allow_synthetic_unit_test:
            raise InsufficientEvaluationDataError(
                "Refusing to compute predictive performance metrics from synthetic data."
            )
        if not y_true or not y_pred:
            raise InsufficientEvaluationDataError("Evaluation dataset is empty.")
        if len(y_true) != len(y_pred):
            raise InsufficientEvaluationDataError(
                f"Length mismatch: y_true ({len(y_true)}) != y_pred ({len(y_pred)})."
            )

        tp = fp = tn = fn = 0
        for idx, (yt, yp) in enumerate(zip(y_true, y_pred)):
            if yt is None or yp is None:
                raise InsufficientEvaluationDataError(f"Missing label or prediction at index {idx}.")
            if yt not in (0, 1) or yp not in (0, 1):
                raise InsufficientEvaluationDataError(f"Labels must be binary (0 or 1), got ({yt}, {yp}) at index {idx}.")
            if yt == 1 and yp == 1:
                tp += 1
            elif yt == 0 and yp == 1:
                fp += 1
            elif yt == 0 and yp == 0:
                tn += 1
            else:
                fn += 1

        precision = self._safe_div(tp, tp + fp)
        recall = self._safe_div(tp, tp + fn)
        specificity = self._safe_div(tn, tn + fp)
        f1 = (
            round(2.0 * precision * recall / (precision + recall), 4)
            if precision is not None and recall is not None and (precision + recall) > 0
            else (0.0 if precision is not None and recall is not None else None)
        )
        bal_acc = (
            round((recall + specificity) / 2.0, 4)
            if recall is not None and specificity is not None
            else None
        )
        far = self._safe_div(fp, fp + tn)
        mer = self._safe_div(fn, tp + fn)

        status = (
            "UNVALIDATED_SYNTHETIC_UNIT_TEST_ONLY"
            if is_synthetic_data
            else "COMPUTED_FROM_REAL_LABELS"
        )

        return ClassificationMetricsReport(
            sample_count=len(y_true),
            positive_count=tp + fn,
            negative_count=tn + fp,
            confusion_matrix={"tp": tp, "fp": fp, "tn": tn, "fn": fn},
            precision=precision,
            recall=recall,
            f1_score=f1,
            specificity=specificity,
            balanced_accuracy=bal_acc,
            false_alarm_rate=far,
            missed_event_rate=mer,
            is_synthetic_test_only=is_synthetic_data,
            validation_status=status,
        )

    def compute_detection_lead_time_hours(
        self,
        alert_times_iso: Sequence[str],
        event_times_iso: Sequence[str],
    ) -> Dict[str, Optional[float]]:
        """Compute lead time (event_time - alert_time) in hours for paired detections."""
        if not alert_times_iso or len(alert_times_iso) != len(event_times_iso):
            raise InsufficientEvaluationDataError("Alert and event timestamp sequences must be non-empty and equal length.")

        validator = DataQualityValidator()
        leads: List[float] = []
        late_count = 0
        for a_str, e_str in zip(alert_times_iso, event_times_iso):
            a_dt = validator.parse_and_normalize_timestamp(a_str)
            e_dt = validator.parse_and_normalize_timestamp(e_str)
            diff_h = (e_dt - a_dt).total_seconds() / 3600.0
            if diff_h < 0:
                late_count += 1
            leads.append(round(diff_h, 2))

        return {
            "paired_events": len(leads),
            "late_detections": late_count,
            "mean_lead_time_hours": round(sum(leads) / len(leads), 2),
            "min_lead_time_hours": min(leads),
            "max_lead_time_hours": max(leads),
        }


class ValidationSplitter:
    """
    Leakage-free temporal, rolling-origin, event-grouped, and spatial splitters.
    """

    def __init__(self, validator: Optional[DataQualityValidator] = None):
        self.validator = validator or DataQualityValidator()

    def chronological_split(
        self,
        records: Sequence[Dict[str, Any]],
        cutoff_time_iso: str,
        time_key: str = "observation_time",
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Split records strictly by timestamp: train <= cutoff < test."""
        if not records:
            raise InsufficientEvaluationDataError("Cannot split an empty dataset.")
        cutoff_dt = self.validator.parse_and_normalize_timestamp(cutoff_time_iso)

        train, test = [], []
        for rec in records:
            dt = self.validator.parse_and_normalize_timestamp(rec[time_key])
            if dt <= cutoff_dt:
                train.append(rec)
            else:
                test.append(rec)
        return train, test

    def rolling_origin_splits(
        self,
        records: Sequence[Dict[str, Any]],
        initial_train_hours: int,
        step_hours: int,
        horizon_hours: int,
        time_key: str = "observation_time",
    ) -> List[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]]:
        """Generate expanding-window chronological folds with strict causal separation."""
        if not records:
            raise InsufficientEvaluationDataError("Cannot generate rolling-origin splits from empty dataset.")
        if initial_train_hours <= 0 or step_hours <= 0 or horizon_hours <= 0:
            raise ValueError("Window and step durations must be > 0.")

        timed = sorted(
            [(self.validator.parse_and_normalize_timestamp(r[time_key]), r) for r in records],
            key=lambda x: x[0],
        )
        t_start = timed[0][0]
        t_end = timed[-1][0]

        folds: List[Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]] = []
        origin = t_start + timedelta(hours=initial_train_hours)
        while origin < t_end:
            horizon_end = origin + timedelta(hours=horizon_hours)
            train = [r for dt, r in timed if dt <= origin]
            test = [r for dt, r in timed if origin < dt <= horizon_end]
            if train and test:
                folds.append((train, test))
            origin += timedelta(hours=step_hours)
        return folds

    def event_grouped_split(
        self,
        records: Sequence[Dict[str, Any]],
        test_event_ids: Set[str],
        event_key: str = "event_id",
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Split by event_id so repeated observations of the same disaster never span train and test."""
        if not records:
            raise InsufficientEvaluationDataError("Cannot split an empty dataset.")
        train, test = [], []
        for rec in records:
            eid = rec.get(event_key)
            if eid is None:
                raise InsufficientEvaluationDataError(f"Record missing '{event_key}' for event-grouped split.")
            if eid in test_event_ids:
                test.append(rec)
            else:
                train.append(rec)

        train_events = {r[event_key] for r in train}
        test_events = {r[event_key] for r in test}
        overlap = train_events.intersection(test_events)
        if overlap:
            raise SpatialTemporalLeakageError(f"Event leakage across splits: {sorted(overlap)}")
        return train, test

    def spatial_holdout_split(
        self,
        records: Sequence[Dict[str, Any]],
        test_stations: Set[str],
        station_key: str = "station_id",
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Hold out entire stations/locations to test spatial generalization without leakage."""
        if not records:
            raise InsufficientEvaluationDataError("Cannot split an empty dataset.")
        train, test = [], []
        for rec in records:
            sid = rec.get(station_key)
            if not sid:
                raise InsufficientEvaluationDataError(f"Record missing '{station_key}' for spatial split.")
            if sid in test_stations:
                test.append(rec)
            else:
                train.append(rec)

        train_st = {r[station_key] for r in train}
        test_st = {r[station_key] for r in test}
        if train_st.intersection(test_st):
            raise SpatialTemporalLeakageError("Spatial leakage: station appears in both train and test.")
        return train, test
