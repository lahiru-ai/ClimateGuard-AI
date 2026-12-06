"""
Unit tests for Day 5 LandslideRiskEngine:
Rainfall indicators, antecedent wetness, slope handling, missing terrain/soil/geology,
NBRO reference check, historical event validation, provenance, risk classification,
evidence quality, invalid values, synthetic restrictions, leakage prevention,
reduced-capability mode, and reproducibility.
"""

from datetime import datetime, timedelta
import unittest

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.feature_schema import (
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)
from backend.src.models.flood_risk_engine import EvidenceQuality
from backend.src.models.landslide_risk_engine import (
    LandslideContextInputs,
    LandslideRiskCategory,
    LandslideRiskEngine,
    ProvisionalLandslideWeights,
)


class TestLandslideRiskEngine(unittest.TestCase):
    """Test suite for explainable, confidence-aware LandslideRiskEngine."""

    def setUp(self):
        self.engine = LandslideRiskEngine()
        self.obs_time = datetime(2026, 11, 25, 18, 0, tzinfo=COLOMBO_TZ)

    def _make_fv(self, **kwargs) -> FeatureVector:
        defaults = dict(
            station_id="KG-ELA",
            latitude=6.6300,
            longitude=80.3800,
            observation_time=self.obs_time.isoformat(),
            rain_1h_mm=5.0,
            rain_3h_mm=15.0,
            rain_24h_mm=40.0,
            rain_72h_mm=70.0,
            api_7d_mm=60.0,
            elevation_m=None,
            slope_degrees=None,
            aspect_degrees=None,
            twi=None,
            provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
        )
        defaults.update(kwargs)
        return FeatureVector(**defaults)

    def test_nbro_reference_check_is_informational_not_official_warning(self):
        """NBRO reference check must evaluate 1h and 24h criteria with is_official_warning=False."""
        res_y = self.engine.assess(self._make_fv(rain_1h_mm=10.0, rain_24h_mm=80.0), assessment_time=self.obs_time)
        self.assertEqual(res_y.nbro_reference_check["criterion_level"], "LEVEL_1_YELLOW")
        self.assertFalse(res_y.nbro_reference_check["is_official_warning"])
        self.assertFalse(res_y.is_official_warning)

        res_r_1h = self.engine.assess(self._make_fv(rain_1h_mm=76.0, rain_24h_mm=80.0), assessment_time=self.obs_time)
        self.assertEqual(res_r_1h.nbro_reference_check["criterion_level"], "LEVEL_3_RED")

        res_unavail = self.engine.assess(
            self._make_fv(rain_1h_mm=None, rain_24h_mm=None), assessment_time=self.obs_time
        )
        self.assertEqual(res_unavail.nbro_reference_check["criterion_level"], "UNAVAILABLE")

    def test_risk_classification_and_reduced_capability_without_terrain(self):
        """Engine runs in reduced-capability mode without DEM/soil/geology and classifies risk tiers."""
        res_insuff = self.engine.assess(
            self._make_fv(rain_1h_mm=None, rain_3h_mm=None, rain_24h_mm=None, rain_72h_mm=None, api_7d_mm=None),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_insuff.risk_category, LandslideRiskCategory.INSUFFICIENT_DATA.value)
        self.assertEqual(res_insuff.evidence_quality, EvidenceQuality.INSUFFICIENT.value)

        res_high = self.engine.assess(
            self._make_fv(
                rain_1h_mm=75.0,
                rain_3h_mm=110.0,
                rain_24h_mm=160.0,
                rain_72h_mm=220.0,
                api_7d_mm=210.0,
            ),
            assessment_time=self.obs_time,
        )
        self.assertEqual(res_high.risk_category, LandslideRiskCategory.HIGH.value)
        self.assertFalse(res_high.indicators["slope_and_terrain"]["available"])
        self.assertFalse(res_high.indicators["soil_and_geological_context"]["available"])
        self.assertFalse(res_high.indicators["land_cover_context"]["available"])
        self.assertIn("slope_degrees", res_high.missing_features)

    def test_slope_and_context_inputs_when_verified(self):
        """Verified slope, soil/geology, land cover, and valid TWI contribute to their indicators."""
        fv = self._make_fv(
            elevation_m=180.0,
            slope_degrees=32.0,
            aspect_degrees=180.0,
            twi=8.5,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.OBSERVED.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        ctx = LandslideContextInputs(
            soil_moisture_pct=85.0,
            clay_content_pct=42.0,
            geology_unit="Highland Complex Charnockitic Gneiss",
            distance_to_fault_km=1.0,
            is_verified_soil_geology=True,
            soil_geology_source="GSMB Sheet 16 + Lab Sample",
            land_cover_class="bare_cut_slope",
            is_verified_land_cover=True,
            land_cover_source="ESA WorldCover 10m",
        )
        res = self.engine.assess(fv, context=ctx, assessment_time=self.obs_time)
        self.assertTrue(res.indicators["slope_and_terrain"]["available"])
        self.assertTrue(res.indicators["soil_and_geological_context"]["available"])
        self.assertTrue(res.indicators["land_cover_context"]["available"])
        self.assertEqual(res.evidence_quality, EvidenceQuality.HIGH.value)

    def test_synthetic_data_and_stale_observations_restricted_to_low_evidence(self):
        """Synthetic data and stale (>6h) observations cannot exceed Low evidence quality."""
        fv_syn = self._make_fv(
            slope_degrees=30.0,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.SYNTHETIC_TEST_DATA.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        res_syn = self.engine.assess(fv_syn, assessment_time=self.obs_time)
        self.assertEqual(res_syn.evidence_quality, EvidenceQuality.LOW.value)

        fv_obs = self._make_fv(
            slope_degrees=30.0,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.OBSERVED.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        res_stale = self.engine.assess(fv_obs, assessment_time=self.obs_time + timedelta(hours=10))
        self.assertEqual(res_stale.data_freshness, "stale")
        self.assertEqual(res_stale.evidence_quality, EvidenceQuality.LOW.value)

    def test_historical_landslide_event_separation_and_no_leakage(self):
        """Only verified prior landslide events contribute; future/unverified/flood events excluded."""
        fv = self._make_fv()
        events = [
            HistoricalEventRecord(
                event_id="LS_PRIOR_VERIFIED",
                event_date=(self.obs_time - timedelta(days=15)).isoformat(),
                district="Ratnapura",
                dsd="Elapatha",
                location="Elapatha",
                latitude=6.63,
                longitude=80.38,
                disaster_type="landslide",
                reported_rainfall_mm=160.0,
                river_level_m=None,
                affected_areas="Elapatha",
                source="NBRO",
                verification_status="verified_official",
            ),
            HistoricalEventRecord(
                event_id="LS_FUTURE_LEAK",
                event_date=(self.obs_time + timedelta(days=2)).isoformat(),
                district="Ratnapura",
                dsd="Elapatha",
                location="Elapatha",
                latitude=6.63,
                longitude=80.38,
                disaster_type="landslide",
                reported_rainfall_mm=200.0,
                river_level_m=None,
                affected_areas="Elapatha",
                source="NBRO",
                verification_status="verified_official",
            ),
            HistoricalEventRecord(
                event_id="FLOOD_WRONG_TYPE",
                event_date=(self.obs_time - timedelta(days=5)).isoformat(),
                district="Ratnapura",
                dsd="Elapatha",
                location="Elapatha",
                latitude=6.63,
                longitude=80.38,
                disaster_type="flood",
                reported_rainfall_mm=150.0,
                river_level_m=5.5,
                affected_areas="Elapatha",
                source="DMC",
                verification_status="verified_official",
            ),
        ]
        res = self.engine.assess(fv, historical_events=events, district="Ratnapura", assessment_time=self.obs_time)
        hist = res.indicators["historical_landslide_evidence"]
        self.assertTrue(hist["available"])
        self.assertEqual(hist["input_features"], ["verified_landslide_events_count=1"])

    def test_invalid_inputs_and_weights_rejected(self):
        """Negative rainfall, out-of-range slope/soil moisture, and invalid weights raise ValueError."""
        with self.assertRaises(ValueError):
            ProvisionalLandslideWeights(slope_terrain_weight=-0.2).validate()
        with self.assertRaises(ValueError):
            self.engine.assess(self._make_fv(rain_1h_mm=-1.0), assessment_time=self.obs_time)
        with self.assertRaises(ValueError):
            self.engine.assess(self._make_fv(slope_degrees=95.0), assessment_time=self.obs_time)
        with self.assertRaises(ValueError):
            self.engine.assess(
                self._make_fv(),
                context=LandslideContextInputs(soil_moisture_pct=120.0),
                assessment_time=self.obs_time,
            )

    def test_reproducibility(self):
        """Identical inputs produce bit-for-bit identical LandslideRiskAssessment dicts."""
        fv = self._make_fv()
        r1 = self.engine.assess(fv, assessment_time=self.obs_time).to_dict()
        r2 = self.engine.assess(fv, assessment_time=self.obs_time).to_dict()
        self.assertEqual(r1, r2)

    def test_unvalidated_twi_is_excluded_by_default(self):
        """Unvalidated D8-derived TWI must be excluded from wetness scoring unless hydrology is validated."""
        fv = self._make_fv(
            elevation_m=118.95,
            slope_degrees=13.88,
            aspect_degrees=52.27,
            twi=8.195,
            provenance_by_feature={
                "rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value,
                "terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value,
            },
        )
        ctx = LandslideContextInputs(soil_moisture_pct=90.0)
        res_gated = self.engine.assess(fv, context=ctx, assessment_time=self.obs_time)
        res_validated = self.engine.assess(
            fv, context=ctx, is_hydrology_validated=True, assessment_time=self.obs_time
        )

        self.assertNotIn("twi", res_gated.indicators["antecedent_rainfall_wetness"]["input_features"])
        self.assertIn("twi (excluded: unvalidated hydrology)", res_gated.missing_features)
        self.assertIn("twi (unvalidated D8 hydrology)", res_gated.excluded_unvalidated_indicators)
        self.assertNotEqual(res_gated.provisional_composite_index, res_validated.provisional_composite_index)
        self.assertIn("twi", res_validated.indicators["antecedent_rainfall_wetness"]["input_features"])


if __name__ == "__main__":
    unittest.main()
