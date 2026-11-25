"""
Unit tests for Day 6 Model Evaluation, Uncertainty Reporting, Cross-Engine Consistency,
and strict NBRO '>' boundary comparisons.
All metric unit tests use explicitly labelled synthetic test fixtures.
"""

from datetime import datetime, timedelta
import unittest

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.models.evaluation import (
    InsufficientEvaluationDataError,
    ModelEvaluator,
    ValidationSplitter,
)
from backend.src.models.flood_risk_engine import FloodRiskEngine
from backend.src.models.landslide_risk_engine import LandslideRiskEngine
from backend.src.models.uncertainty import UncertaintyReporter


class TestEvaluationAndUncertainty(unittest.TestCase):
    """Test suite for Day 6 evaluation metrics, splitters, uncertainty, and NBRO boundaries."""

    def setUp(self):
        self.evaluator = ModelEvaluator()
        self.splitter = ValidationSplitter()
        self.reporter = UncertaintyReporter()
        self.flood_engine = FloodRiskEngine()
        self.landslide_engine = LandslideRiskEngine()
        self.obs_time = datetime(2026, 11, 25, 18, 0, tzinfo=COLOMBO_TZ)

    def test_classification_metrics_and_lead_time(self):
        """Verify confusion matrix, precision, recall, F1, specificity, balanced accuracy, FAR, MER, and lead time."""
        # TP=2, FP=1, TN=2, FN=1
        y_true = [1, 1, 1, 0, 0, 0]
        y_pred = [1, 1, 0, 1, 0, 0]
        rep = self.evaluator.compute_classification_metrics(
            y_true, y_pred, is_synthetic_data=True, allow_synthetic_unit_test=True
        )
        self.assertEqual(rep.confusion_matrix, {"tp": 2, "fp": 1, "tn": 2, "fn": 1})
        self.assertAlmostEqual(rep.precision, 2 / 3, places=3)
        self.assertAlmostEqual(rep.recall, 2 / 3, places=3)
        self.assertAlmostEqual(rep.specificity, 2 / 3, places=3)
        self.assertAlmostEqual(rep.balanced_accuracy, 2 / 3, places=3)
        self.assertAlmostEqual(rep.false_alarm_rate, 1 / 3, places=3)
        self.assertAlmostEqual(rep.missed_event_rate, 1 / 3, places=3)
        self.assertTrue(rep.is_synthetic_test_only)
        self.assertIn("NOT_APPLICABLE", rep.probabilistic_metrics_status)

        lead = self.evaluator.compute_detection_lead_time_hours(
            ["2026-11-25T12:00:00+05:30", "2026-11-25T14:00:00+05:30"],
            ["2026-11-25T16:00:00+05:30", "2026-11-25T16:00:00+05:30"],
        )
        self.assertEqual(lead["mean_lead_time_hours"], 3.0)
        self.assertEqual(lead["late_detections"], 0)

    def test_empty_missing_labels_and_synthetic_guard(self):
        """Evaluator must reject empty datasets, missing labels, and unflagged synthetic evaluation."""
        with self.assertRaises(InsufficientEvaluationDataError):
            self.evaluator.compute_classification_metrics([], [])
        with self.assertRaises(InsufficientEvaluationDataError):
            self.evaluator.compute_classification_metrics([1, None], [1, 0])
        with self.assertRaises(InsufficientEvaluationDataError):
            self.evaluator.compute_classification_metrics([1, 0], [1, 0], is_synthetic_data=True)

    def test_chronological_rolling_event_and_spatial_splits(self):
        """Verify chronological, rolling-origin, event-grouped, and spatial holdout splitters."""
        base = datetime(2026, 11, 20, 0, 0, tzinfo=COLOMBO_TZ)
        records = [
            {
                "station_id": "KG-RAT" if i < 6 else "KG-KAL",
                "event_id": f"EVT_{i // 3}",
                "observation_time": (base + timedelta(hours=i * 6)).isoformat(),
            }
            for i in range(12)
        ]

        # Chronological split
        cutoff = (base + timedelta(hours=30)).isoformat()
        tr, te = self.splitter.chronological_split(records, cutoff)
        self.assertTrue(all(r["observation_time"] <= cutoff for r in tr))
        self.assertTrue(all(r["observation_time"] > cutoff for r in te))

        # Rolling origin
        folds = self.splitter.rolling_origin_splits(records, initial_train_hours=24, step_hours=12, horizon_hours=12)
        self.assertGreaterEqual(len(folds), 2)

        # Event-grouped
        tr_e, te_e = self.splitter.event_grouped_split(records, test_event_ids={"EVT_3"})
        self.assertEqual(len(te_e), 3)
        self.assertFalse({r["event_id"] for r in tr_e}.intersection({r["event_id"] for r in te_e}))

        # Spatial holdout
        tr_s, te_s = self.splitter.spatial_holdout_split(records, test_stations={"KG-KAL"})
        self.assertEqual(len(tr_s), 6)
        self.assertEqual(len(te_s), 6)

    def test_uncertainty_report_completeness_and_stale_synthetic(self):
        """Uncertainty report must expose all required fields, 4-way separation, and unreliability reasons."""
        fv = FeatureVector(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_time=(self.obs_time - timedelta(hours=10)).isoformat(),
            rain_1h_mm=10.0,
            rain_24h_mm=50.0,
            provenance_by_feature={"rainfall_features": ProvenanceLabel.SYNTHETIC_TEST_DATA.value},
        )
        flood_res = self.flood_engine.assess(fv, assessment_time=self.obs_time)
        u_rep = self.reporter.build_from_flood_assessment(flood_res)

        self.assertEqual(u_rep.model_uncertainty_level, "HIGH_UNCERTAINTY")
        self.assertEqual(u_rep.data_freshness, "stale")
        self.assertTrue(u_rep.unverified_terrain_information)
        self.assertTrue(u_rep.unverified_historical_records)
        self.assertIn("NOT_AVAILABLE", u_rep.prediction_probability_status)
        self.assertIn("NOT_AN_OFFICIAL_WARNING", u_rep.operational_warning_status)
        self.assertIn("predictive_performance", u_rep.evaluation_dimensions)

    def test_cross_engine_consistency(self):
        """Flood and landslide engines must agree on provenance, freshness, disclaimer, and insufficient data."""
        fv_empty = FeatureVector(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_time=self.obs_time.isoformat(),
            provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
        )
        f_res = self.flood_engine.assess(fv_empty, assessment_time=self.obs_time)
        l_res = self.landslide_engine.assess(fv_empty, assessment_time=self.obs_time)
        consistency = self.reporter.check_cross_engine_consistency(f_res, l_res)
        self.assertTrue(consistency["is_consistent"])
        self.assertTrue(all(consistency["checks"].values()))

    def test_nbro_strict_greater_than_boundaries(self):
        """NBRO reference check must use strict '>' comparisons and preserve source_url."""
        cases = [
            (75.0, 75.0, "NONE"),          # Equal to 75.0 -> NOT exceeded
            (0.0, 75.1, "LEVEL_1_YELLOW"), # > 75 mm in 24h
            (0.0, 100.0, "LEVEL_1_YELLOW"),# Equal to 100.0 -> still Level 1
            (0.0, 100.1, "LEVEL_2_AMBER"), # > 100 mm in 24h
            (0.0, 150.0, "LEVEL_2_AMBER"), # Equal to 150.0 -> still Level 2
            (0.0, 150.1, "LEVEL_3_RED"),   # > 150 mm in 24h
            (75.1, 80.0, "LEVEL_3_RED"),   # > 75 mm in 1h
        ]
        for r1, r24, expected in cases:
            fv = FeatureVector(
                station_id="KG-ELA",
                latitude=6.63,
                longitude=80.38,
                observation_time=self.obs_time.isoformat(),
                rain_1h_mm=r1,
                rain_24h_mm=r24,
                provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
            )
            res = self.landslide_engine.assess(fv, assessment_time=self.obs_time)
            self.assertEqual(res.nbro_reference_check["criterion_level"], expected, msg=f"Failed for 1h={r1}, 24h={r24}")
            self.assertEqual(res.nbro_reference_check["source_url"], "https://www.nbro.gov.lk/")
            self.assertFalse(res.nbro_reference_check["is_official_warning"])


if __name__ == "__main__":
    unittest.main()
