"""
Unit tests for Day 4 FloodRiskEngine:
Risk classification, missing rainfall, stale observations, rainfall sources,
invalid inputs, missing terrain, synthetic restrictions, evidence quality,
provisional weights, explainability, historical event separation, and reproducibility.
"""

from datetime import datetime, timedelta
import unittest

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.feature_schema import (
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)
from backend.src.models.flood_risk_engine import (
    EvidenceQuality,
    FloodRiskCategory,
    FloodRiskEngine,
    ProvisionalFloodWeights,
)


class TestFloodRiskEngine(unittest.TestCase):
    """Test suite for explainable, confidence-aware FloodRiskEngine."""

    def setUp(self):
        self.engine = FloodRiskEngine()
        self.obs_time = datetime(2026, 11, 25, 18, 0, tzinfo=COLOMBO_TZ)

    def _make_fv(self, **kwargs) -> FeatureVector:
        defaults = dict(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_time=self.obs_time.isoformat(),
            rain_1h_mm=5.0,
            rain_3h_mm=12.0,
            rain_6h_mm=20.0,
            rain_24h_mm=40.0,
            rain_72h_mm=80.0,
            api_7d_mm=60.0,
            elevation_m=None,
            slope_degrees=None,
            distance_to_river_km=1.2,
            flow_accumulation_cells=None,
            provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
        )
        defaults.update(kwargs)
        return FeatureVector(**defaults)

    def test_risk_classification_tiers_and_not_official(self):
        """Verify Low, Moderate, Elevated, High, and Insufficient Data categories."""
        # Low
        res_low = self.engine.assess(
            self._make_fv(rain_1h_mm=2.0, rain_3h_mm=5.0, rain_24h_mm=15.0, rain_72h_mm=30.0, api_7d_mm=20.0),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_low.risk_category, FloodRiskCategory.LOW.value)
        self.assertFalse(res_low.is_official_warning)

        # Moderate
        res_mod = self.engine.assess(
            self._make_fv(rain_1h_mm=15.0, rain_3h_mm=35.0, rain_24h_mm=70.0, rain_72h_mm=110.0, api_7d_mm=80.0),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_mod.risk_category, FloodRiskCategory.MODERATE.value)

        # Elevated
        res_elev = self.engine.assess(
            self._make_fv(rain_1h_mm=30.0, rain_3h_mm=60.0, rain_24h_mm=110.0, rain_72h_mm=180.0, api_7d_mm=120.0),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_elev.risk_category, FloodRiskCategory.ELEVATED.value)

        # High
        res_high = self.engine.assess(
            self._make_fv(rain_1h_mm=48.0, rain_3h_mm=90.0, rain_24h_mm=160.0, rain_72h_mm=260.0, api_7d_mm=210.0),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_high.risk_category, FloodRiskCategory.HIGH.value)

    def test_missing_rainfall_data_returns_insufficient_data(self):
        """Missing all rainfall inputs must yield Insufficient Data and Insufficient evidence quality."""
        fv = self._make_fv(rain_1h_mm=None, rain_3h_mm=None, rain_24h_mm=None, rain_72h_mm=None, api_7d_mm=None)
        res = self.engine.assess(fv, assessment_time=self.obs_time)
        self.assertEqual(res.risk_category, FloodRiskCategory.INSUFFICIENT_DATA.value)
        self.assertEqual(res.evidence_quality, EvidenceQuality.INSUFFICIENT.value)
        self.assertIsNone(res.provisional_composite_index)

    def test_stale_observations_degrade_evidence_quality(self):
        """Observations older than 6 hours must be flagged stale and capped at Low evidence quality."""
        fv = self._make_fv(
            elevation_m=20.0,
            slope_degrees=3.0,
            flow_accumulation_cells=500.0,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.OBSERVED.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        later = self.obs_time + timedelta(hours=8)
        res = self.engine.assess(fv, is_verified_river_geometry=True, assessment_time=later)
        self.assertEqual(res.data_freshness, "stale")
        self.assertEqual(res.freshness_age_hours, 8.0)
        self.assertEqual(res.evidence_quality, EvidenceQuality.LOW.value)

    def test_synthetic_data_cannot_produce_high_or_moderate_confidence(self):
        """SYNTHETIC_TEST_DATA must always be capped at Low evidence quality."""
        fv = self._make_fv(
            elevation_m=15.0,
            slope_degrees=2.0,
            flow_accumulation_cells=1000.0,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.SYNTHETIC_TEST_DATA.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        res = self.engine.assess(fv, is_verified_river_geometry=True, assessment_time=self.obs_time)
        self.assertEqual(res.evidence_quality, EvidenceQuality.LOW.value)
        self.assertTrue(any("SYNTHETIC_TEST_DATA" in lim for lim in res.limitations))

    def test_high_evidence_quality_only_with_observed_fresh_and_verified_gis(self):
        """High evidence quality requires fresh observed rainfall + verified DEM + verified river geometry."""
        fv = self._make_fv(
            elevation_m=15.0,
            slope_degrees=2.0,
            flow_accumulation_cells=500.0,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.OBSERVED.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        res_verified = self.engine.assess(fv, is_verified_river_geometry=True, assessment_time=self.obs_time)
        self.assertEqual(res_verified.evidence_quality, EvidenceQuality.HIGH.value)

        # Without verified river geometry, cannot reach High
        res_unverified = self.engine.assess(fv, is_verified_river_geometry=False, assessment_time=self.obs_time)
        self.assertNotEqual(res_unverified.evidence_quality, EvidenceQuality.HIGH.value)

    def test_missing_terrain_runs_in_reduced_capability_mode(self):
        """Engine must run without DEM/river geometry and explicitly report missing terrain features."""
        fv = self._make_fv(elevation_m=None, slope_degrees=None)
        res = self.engine.assess(fv, is_verified_river_geometry=False, assessment_time=self.obs_time)
        self.assertFalse(res.indicators["terrain_drainage_context"]["available"])
        self.assertIsNone(res.indicators["terrain_drainage_context"]["score"])
        self.assertIn("elevation_m", res.missing_features)
        self.assertIn("slope_degrees", res.missing_features)

    def test_invalid_inputs_and_weights_rejected(self):
        """Negative rainfall, invalid coordinates, and invalid weights must raise ValueError."""
        with self.assertRaises(ValueError):
            ProvisionalFloodWeights(rainfall_intensity_weight=-0.1).validate()
        with self.assertRaises(ValueError):
            ProvisionalFloodWeights(0.0, 0.0, 0.0, 0.0).validate()

        with self.assertRaises(ValueError):
            self.engine.assess(self._make_fv(latitude=95.0), assessment_time=self.obs_time)
        with self.assertRaises(ValueError):
            self.engine.assess(self._make_fv(rain_1h_mm=-2.0), assessment_time=self.obs_time)

    def test_provisional_weights_customizable(self):
        """Custom provisional weights must alter composite index and preserve provisional label."""
        fv = self._make_fv(rain_1h_mm=45.0, rain_3h_mm=80.0, rain_24h_mm=10.0, rain_72h_mm=10.0, api_7d_mm=10.0)
        eng_intensity = FloodRiskEngine(
            weights=ProvisionalFloodWeights(
                rainfall_intensity_weight=0.90,
                accumulated_rainfall_weight=0.10,
                terrain_drainage_weight=0.0,
                historical_evidence_weight=0.0,
            )
        )
        eng_accum = FloodRiskEngine(
            weights=ProvisionalFloodWeights(
                rainfall_intensity_weight=0.10,
                accumulated_rainfall_weight=0.90,
                terrain_drainage_weight=0.0,
                historical_evidence_weight=0.0,
            )
        )
        r1 = eng_intensity.assess(fv, assessment_time=self.obs_time)
        r2 = eng_accum.assess(fv, assessment_time=self.obs_time)
        self.assertGreater(r1.provisional_composite_index, r2.provisional_composite_index)
        self.assertIn("PROVISIONAL", r1.provisional_weights_label)

    def test_historical_event_separation_and_no_future_leakage(self):
        """Only verified prior flood events contribute; future/unverified/landslide events are excluded."""
        fv = self._make_fv()
        events = [
            HistoricalEventRecord(
                event_id="EVT_PRIOR_VERIFIED",
                event_date=(self.obs_time - timedelta(days=30)).isoformat(),
                district="Ratnapura",
                dsd="Ratnapura",
                location="Muwagama",
                latitude=6.6828,
                longitude=80.4034,
                disaster_type="flood",
                reported_rainfall_mm=180.0,
                river_level_m=6.5,
                affected_areas="Muwagama",
                source="Irrigation Dept",
                verification_status="verified_official",
            ),
            HistoricalEventRecord(
                event_id="EVT_FUTURE_LEAK",
                event_date=(self.obs_time + timedelta(days=5)).isoformat(),
                district="Ratnapura",
                dsd="Ratnapura",
                location="Muwagama",
                latitude=6.6828,
                longitude=80.4034,
                disaster_type="flood",
                reported_rainfall_mm=200.0,
                river_level_m=7.0,
                affected_areas="Muwagama",
                source="Irrigation Dept",
                verification_status="verified_official",
            ),
            HistoricalEventRecord(
                event_id="EVT_UNVERIFIED",
                event_date=(self.obs_time - timedelta(days=10)).isoformat(),
                district="Ratnapura",
                dsd="Ratnapura",
                location="Muwagama",
                latitude=6.6828,
                longitude=80.4034,
                disaster_type="flood",
                reported_rainfall_mm=None,
                river_level_m=None,
                affected_areas=None,
                source="News",
                verification_status="unverified_report",
            ),
        ]
        res = self.engine.assess(fv, historical_events=events, district="Ratnapura", assessment_time=self.obs_time)
        hist_ind = res.indicators["historical_flood_evidence"]
        self.assertTrue(hist_ind["available"])
        self.assertEqual(hist_ind["input_features"], ["verified_flood_events_count=1"])

        # With zero events, indicator is unavailable (NOT a 0-score "safe" claim)
        res_none = self.engine.assess(fv, historical_events=[], district="Ratnapura", assessment_time=self.obs_time)
        self.assertFalse(res_none.indicators["historical_flood_evidence"]["available"])
        self.assertIsNone(res_none.indicators["historical_flood_evidence"]["score"])

    def test_explainability_and_reproducibility(self):
        """Identical inputs produce identical assessments with full explainability fields."""
        fv = self._make_fv()
        r1 = self.engine.assess(fv, assessment_time=self.obs_time).to_dict()
        r2 = self.engine.assess(fv, assessment_time=self.obs_time).to_dict()
        self.assertEqual(r1, r2)
        self.assertTrue(r1["explanation"])
        self.assertTrue(r1["disclaimer"])
        self.assertIn("rainfall_intensity", r1["indicators"])
        self.assertIn("accumulated_rainfall", r1["indicators"])
        self.assertIn("terrain_drainage_context", r1["indicators"])
        self.assertIn("historical_flood_evidence", r1["indicators"])

    def test_unvalidated_flow_accumulation_is_excluded_by_default(self):
        """Unvalidated D8 flow_accumulation_cells must not alter default flood scores until validated."""
        fv_putupaula_like = self._make_fv(
            station_id="KG-PUT",
            latitude=6.69,
            longitude=80.10,
            rain_1h_mm=0.0,
            rain_3h_mm=0.0,
            rain_24h_mm=30.0,
            rain_72h_mm=60.0,
            api_7d_mm=None,
            elevation_m=12.82,
            slope_degrees=2.66,
            flow_accumulation_cells=1.0,
        )
        res_gated = self.engine.assess(fv_putupaula_like, assessment_time=self.obs_time)
        res_validated = self.engine.assess(
            fv_putupaula_like, is_hydrology_validated=True, assessment_time=self.obs_time
        )

        # Gated mode uses only DEM elevation + slope (not unvalidated D8 flow_accumulation_cells=1.0)
        self.assertNotIn(
            "flow_accumulation_cells",
            res_gated.indicators["terrain_drainage_context"]["input_features"],
        )
        self.assertIn(
            "flow_accumulation_cells (excluded: unvalidated hydrology)",
            res_gated.missing_features,
        )
        self.assertIn("flow_accumulation_cells (unvalidated D8 hydrology)", res_gated.excluded_unvalidated_indicators)
        self.assertNotEqual(res_gated.provisional_composite_index, res_validated.provisional_composite_index)
        self.assertEqual(res_gated.risk_category, FloodRiskCategory.MODERATE.value)
        self.assertEqual(res_validated.risk_category, FloodRiskCategory.LOW.value)


if __name__ == "__main__":
    unittest.main()
