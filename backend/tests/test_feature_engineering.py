"""
Unit tests for Day 3 Feature Engineering, Data Quality, Historical Baseline, and Anti-Leakage Safeguards.
All test records are explicitly labelled SYNTHETIC_TEST_DATA.
"""

from datetime import datetime, timedelta
import unittest

from backend.src.data.historical_baseline import HistoricalBaselinePipeline
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import (
    DataLeakageError,
    DataQualityError,
    DataQualityValidator,
)
from backend.src.features.feature_engineer import CausalFeatureEngineer
from backend.src.features.feature_schema import (
    FEATURE_SCHEMA_REGISTRY,
    FORBIDDEN_LEAKAGE_FIELDS,
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)


class TestFeatureEngineeringAndQuality(unittest.TestCase):
    """Test suite for Day 3 causal feature engineering and data quality."""

    def setUp(self):
        self.validator = DataQualityValidator()
        self.engineer = CausalFeatureEngineer(validator=self.validator)
        self.baseline = HistoricalBaselinePipeline(validator=self.validator)

    def _make_synthetic_hourly_records(
        self,
        hours: int = 80,
        rain_per_hour: float = 2.0,
        unit: str = "mm",
    ):
        """Generate explicitly labelled SYNTHETIC_TEST_DATA hourly records."""
        start = datetime(2026, 11, 20, 0, 0, tzinfo=COLOMBO_TZ)
        records = []
        for h in range(hours):
            ts = (start + timedelta(hours=h)).isoformat()
            records.append({
                "station_id": "KG-RAT",
                "timestamp": ts,
                "latitude": 6.6828,
                "longitude": 80.4034,
                "rainfall": rain_per_hour,
                "unit": unit,
                "temporal_resolution": "hourly",
                "spatial_resolution": "SYNTHETIC_POINT",
                "provenance_label": ProvenanceLabel.SYNTHETIC_TEST_DATA.value,
                "source": "SYNTHETIC_TEST_FIXTURE",
            })
        return records

    def test_feature_schema_registry_completeness(self):
        """Verify documented feature schema includes rainfall, terrain, and TWI specs."""
        for key in ("rain_1h_mm", "rain_3h_mm", "rain_6h_mm", "rain_24h_mm", "rain_72h_mm", "api_7d_mm", "twi"):
            self.assertIn(key, FEATURE_SCHEMA_REGISTRY)
            spec = FEATURE_SCHEMA_REGISTRY[key]
            self.assertTrue(spec.definition)
            self.assertTrue(spec.unit)
            self.assertTrue(spec.limitations)

    def test_rolling_window_causal_aggregation_and_no_future_leakage(self):
        """Verify 1h, 3h, 6h, 24h, 72h rolling sums are strictly backward-looking."""
        raw = self._make_synthetic_hourly_records(hours=80, rain_per_hour=1.5)
        # Inject a large spike at hour 75; hour 71 MUST NOT see it
        raw[75]["rainfall"] = 50.0
        cleaned, stats = self.validator.validate_and_clean_series(raw)
        self.assertEqual(stats["valid_unique"], 80)

        vectors = self.engineer.build_feature_vectors(cleaned)
        fv_71 = vectors[71]
        self.assertEqual(fv_71.rain_1h_mm, 1.5)
        self.assertEqual(fv_71.rain_3h_mm, 4.5)
        self.assertEqual(fv_71.rain_6h_mm, 9.0)
        self.assertEqual(fv_71.rain_24h_mm, 36.0)
        self.assertEqual(fv_71.rain_72h_mm, 108.0)

        # Hour 75 sees the 50.0 mm spike
        fv_75 = vectors[75]
        self.assertEqual(fv_75.rain_1h_mm, 50.0)
        self.assertEqual(fv_75.rain_3h_mm, 53.0)

    def test_missing_observations_handling(self):
        """Missing hours must be tracked; >25% missingness in 24h must return None."""
        raw = self._make_synthetic_hourly_records(hours=30, rain_per_hour=2.0)
        # Set 8 hours missing inside [6..29] (>25% of 24h)
        for idx in range(10, 18):
            raw[idx]["rainfall"] = None
        cleaned, stats = self.validator.validate_and_clean_series(raw)
        self.assertEqual(stats["missing_rainfall_count"], 8)

        vectors = self.engineer.build_feature_vectors(cleaned)
        fv_last = vectors[-1]
        self.assertEqual(fv_last.missing_hours_24h, 8)
        self.assertIsNone(fv_last.rain_24h_mm)

    def test_timestamp_normalization_and_missing_rejection(self):
        """UTC timestamps normalize to +05:30; missing or invalid timestamps raise DataQualityError."""
        dt = self.validator.parse_and_normalize_timestamp("2026-11-25T00:00:00Z")
        self.assertEqual(dt.utcoffset(), timedelta(hours=5, minutes=30))
        self.assertEqual(dt.hour, 5)
        self.assertEqual(dt.minute, 30)

        with self.assertRaises(DataQualityError):
            self.validator.parse_and_normalize_timestamp("")
        with self.assertRaises(DataQualityError):
            self.validator.parse_and_normalize_timestamp("not-a-timestamp")

    def test_unit_consistency_and_conversion(self):
        """Verify cm and inch convert to mm, and unknown units raise DataQualityError."""
        self.assertEqual(self.validator.convert_rainfall_to_mm(2.5, "cm"), 25.0)
        self.assertEqual(self.validator.convert_rainfall_to_mm(1.0, "inch"), 25.4)
        with self.assertRaises(DataQualityError):
            self.validator.convert_rainfall_to_mm(10.0, "gallons")

    def test_duplicate_records_detection_and_removal(self):
        """Duplicate (station_id, timestamp) records are detected and deduplicated or rejected."""
        raw = self._make_synthetic_hourly_records(hours=3, rain_per_hour=4.0)
        raw.append(dict(raw[1]))  # Duplicate hour 1

        cleaned, stats = self.validator.validate_and_clean_series(raw, deduplicate=True)
        self.assertEqual(stats["duplicates_removed"], 1)
        self.assertEqual(len(cleaned), 3)

        with self.assertRaises(DataQualityError):
            self.validator.validate_and_clean_series(raw, deduplicate=False)

    def test_invalid_rainfall_and_resolution_mismatch_rejected(self):
        """Negative, unrealistic (>400 mm/h), and mixed-resolution records must raise DataQualityError."""
        with self.assertRaises(DataQualityError):
            self.validator.convert_rainfall_to_mm(-0.5, "mm", "hourly")
        with self.assertRaises(DataQualityError):
            self.validator.convert_rainfall_to_mm(450.0, "mm", "hourly")

        raw = self._make_synthetic_hourly_records(hours=2)
        raw[1]["temporal_resolution"] = "daily"
        with self.assertRaises(DataQualityError):
            self.validator.validate_and_clean_series(raw, expected_temporal_resolution="hourly")

    def test_twi_requires_valid_slope_and_flow_accumulation(self):
        """TWI must be forced to None if slope or positive flow_accumulation_cells is missing."""
        raw = self._make_synthetic_hourly_records(hours=5)
        cleaned, _ = self.validator.validate_and_clean_series(raw)

        # Missing flow_accumulation_cells -> twi must be None
        vectors_no_fa = self.engineer.build_feature_vectors(
            cleaned, terrain_overrides={"elevation_m": 45.0, "slope_degrees": 18.0, "twi": 6.5}
        )
        self.assertIsNone(vectors_no_fa[0].twi)

        # Valid slope and positive flow_accumulation_cells -> twi retained
        vectors_valid = self.engineer.build_feature_vectors(
            cleaned,
            terrain_overrides={
                "elevation_m": 45.0,
                "slope_degrees": 18.0,
                "flow_accumulation_cells": 25.0,
                "twi": 6.5,
            },
        )
        self.assertEqual(vectors_valid[0].twi, 6.5)

    def test_provenance_retention_and_label_separation(self):
        """FeatureVector must retain provenance and contain zero forbidden historical label fields."""
        raw = self._make_synthetic_hourly_records(hours=5)
        cleaned, _ = self.validator.validate_and_clean_series(raw)
        vectors = self.engineer.build_feature_vectors(cleaned)

        fv_dict = vectors[0].to_dict()
        self.assertEqual(fv_dict["provenance_by_feature"]["rainfall_features"], "synthetic_test_data")
        self.assertEqual(set(fv_dict.keys()).intersection(FORBIDDEN_LEAKAGE_FIELDS), set())

    def test_data_leakage_safeguards_with_historical_event(self):
        """Features observed after historical event_date must trigger DataLeakageError and be excluded."""
        raw = self._make_synthetic_hourly_records(hours=10)
        cleaned, _ = self.validator.validate_and_clean_series(raw)
        vectors = self.engineer.build_feature_vectors(cleaned)

        evt = HistoricalEventRecord(
            event_id="SYNTHETIC_EVT_001",
            event_date="2026-11-20T05:00:00+05:30",
            district="Ratnapura",
            dsd="Ratnapura",
            location="Ratnapura Town",
            latitude=6.6828,
            longitude=80.4034,
            disaster_type="flood",
            reported_rainfall_mm=None,
            river_level_m=None,
            affected_areas=None,
            source="SYNTHETIC_TEST_EVENT",
            verification_status="unverified_report",
        )

        # Pairing only keeps causal features (hours 0..5, i.e., 6 vectors)
        paired = self.baseline.pair_causal_features_with_event(vectors, evt)
        self.assertEqual(len(paired), 6)
        self.assertIn("features", paired[0])
        self.assertIn("historical_event", paired[0])

        # Direct leakage check on hour 8 (> 05:00) must raise DataLeakageError
        with self.assertRaises(DataLeakageError):
            self.validator.assert_no_feature_leakage(vectors[8], evt)

    def test_historical_baseline_manifest_no_invented_files(self):
        """Manifest must honestly report 0 files when data/historical/ does not exist."""
        manifest = self.baseline.build_baseline_manifest()
        self.assertEqual(manifest.rainfall_files_found, [])
        self.assertEqual(manifest.disaster_record_files_found, [])
        self.assertEqual(manifest.historical_event_records_count, 0)


if __name__ == "__main__":
    unittest.main()
