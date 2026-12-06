import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from backend.src.features.data_quality import DataQualityError
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.models.baseline_evaluation import (
    BASELINE_MANIFEST_PATH,
    BASELINE_MANIFEST_V2_PATH,
    _compute_station_windows_from_db,
    build_provenance_complete_manifest_v2,
    compute_file_sha256,
    inspect_weather_db_coverage,
    run_baseline_evaluation,
)
from backend.src.models.flood_risk_engine import FloodRiskEngine
from backend.src.models.landslide_risk_engine import LandslideRiskEngine


class TestBaselineEvaluation:
    @classmethod
    def setup_class(cls):
        cls.res = run_baseline_evaluation()

    def test_deterministic_reproducibility_and_repeated_execution_consistency(self):
        run2 = run_baseline_evaluation()
        assert run2 == self.res
        exported = json.loads(BASELINE_MANIFEST_PATH.read_text(encoding="utf-8"))
        assert exported == self.res

    def test_manifest_completeness(self):
        for key in (
            "evaluation_metadata",
            "model_configuration",
            "dataset_coverage",
            "station_baseline_assessments",
            "edge_case_behaviour",
        ):
            assert key in self.res
        meta = self.res["evaluation_metadata"]
        assert meta["predictive_validation_status"] == "UNVALIDATED_NO_LOCAL_GROUND_TRUTH"
        assert meta["hydrology_validated"] is False
        assert meta["verified_river_geometry"] is False
        assert "+05:30" in meta["reference_assessment_time"]

    def test_all_nine_stations_evaluated_with_safeguards_and_unavailable_indicators(self):
        stations = self.res["station_baseline_assessments"]
        assert len(stations) == 9
        for st in stations:
            fa = st["flood_assessment"]
            la = st["landslide_assessment"]
            assert fa["is_official_warning"] is False
            assert la["is_official_warning"] is False
            assert fa["model_uncertainty_level"] == "ELEVATED_UNCERTAINTY"
            assert la["model_uncertainty_level"] == "ELEVATED_UNCERTAINTY"
            assert st["inputs"]["api_7d_mm"] is None
            assert "flow_accumulation_cells (unvalidated D8 hydrology)" in fa["excluded_unvalidated_indicators"]
            assert "twi (unvalidated D8 hydrology)" in la["excluded_unvalidated_indicators"]
            assert "verified_historical_flood_records" in fa["missing_features"]
            assert "verified_historical_landslide_records" in la["missing_features"]
            assert "verified_soil_properties" in la["missing_features"]
            assert "verified_geological_unit" in la["missing_features"]
            assert "verified_land_cover_class" in la["missing_features"]

    def test_missing_or_modified_source_dataset_and_unknown_timestamp(self, tmp_path):
        # Missing SQLite DB returns empty dict without fabricating 0.0
        missing_db = tmp_path / "nonexistent_weather.db"
        assert _compute_station_windows_from_db(missing_db, "KG-RAT") == {}

        # Unknown/invalid timestamp must raise an explicit validation error
        fe = FloodRiskEngine()
        le = LandslideRiskEngine()
        fv_bad_ts = FeatureVector(
            station_id="KG-RAT",
            latitude=6.6828,
            longitude=80.4034,
            observation_time="UNKNOWN_TIMESTAMP",
            rain_1h_mm=10.0,
            provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
        )
        with pytest.raises((DataQualityError, ValueError)):
            fe.assess(fv_bad_ts)
        with pytest.raises((DataQualityError, ValueError)):
            le.assess(fv_bad_ts)

    def test_edge_cases_reduced_capability_and_missing_rainfall(self):
        ec = self.res["edge_case_behaviour"]
        mt = ec["missing_terrain_reduced_capability"]
        assert mt["flood_index"] is not None
        assert mt["landslide_index"] is not None
        assert mt["flood_evidence_quality"] == "Moderate"

        mr = ec["missing_rainfall_insufficient_data"]
        assert mr["flood_category"] == "Insufficient Data"
        assert mr["flood_index"] is None
        assert mr["landslide_category"] == "Insufficient Data"
        assert mr["landslide_index"] is None

    def test_dataset_coverage_never_claims_estimates_are_ground_truth(self):
        dc = self.res["dataset_coverage"]
        for key in (
            "chirps_v3_rnl",
            "chirps_v3_sat",
            "open_meteo_nwp",
            "desinventar_lka",
            "copernicus_dem_glo30",
            "hydrosheds_candidates",
            "esa_worldcover_2021",
            "isric_soilgrids_250m",
        ):
            assert dc[key]["is_ground_truth"] is False
        assert dc["missing_official_ground_truth"]["available_locally"] is False
        assert len(dc["missing_official_ground_truth"]["missing_datasets"]) >= 5

    def test_v2_manifest_provenance_hashes_timestamps_and_v1_consistency(self, tmp_path):
        # 1. Correct SHA-256 & missing-file handling
        sample = tmp_path / "sample.bin"
        sample.write_bytes(b"climateguard-sha256-test")
        assert compute_file_sha256(sample) == hashlib.sha256(b"climateguard-sha256-test").hexdigest()
        assert compute_file_sha256(tmp_path / "does_not_exist.bin") is None

        # 2. Missing DB coverage preserves None
        miss_cov = inspect_weather_db_coverage(tmp_path / "missing_weather.db")
        assert miss_cov["available"] is False
        assert miss_cov["earliest_observation_timestamp"] is None
        assert miss_cov["past_observations_count"] is None

        # 3. Exported v2 manifest checks
        v2 = json.loads(BASELINE_MANIFEST_V2_PATH.read_text(encoding="utf-8"))
        assert v2["manifest_version"] == "2.0"
        assert v2["baseline_v1_link"]["reproduces_v1_baseline_outputs"] is True

        ep = v2["execution_provenance"]
        assert len(ep["evaluation_script_sha256"]) == 64
        assert ep["application_version"] == "0.7.0-prototype"
        assert "numpy" in ep["dependency_versions"]
        assert "pydantic" in ep["dependency_versions"]

        # Timezone-aware & distinct timestamps
        gen_dt = datetime.fromisoformat(ep["generation_timestamp"])
        ref_dt = datetime.fromisoformat(ep["reference_assessment_timestamp"])
        assert gen_dt.tzinfo is not None and ref_dt.tzinfo is not None
        assert ep["generation_timestamp"] != ep["reference_assessment_timestamp"]

        # Source hashes & weather_db coverage
        assert v2["source_file_hashes"]["weather_db"]["exists"] is True
        assert len(v2["source_file_hashes"]["weather_db"]["sha256"]) == 64
        wcov = v2["weather_db_coverage"]
        assert wcov["available"] is True
        assert wcov["past_observations_count"] == 855
        assert wcov["forecast_observations_count"] == 225

        # Live rebuild reproduces v1 outputs
        rebuilt = build_provenance_complete_manifest_v2(generation_timestamp_iso=ep["generation_timestamp"])
        assert rebuilt["station_baseline_assessments"] == v2["station_baseline_assessments"]
        assert rebuilt["baseline_v1_link"]["reproduces_v1_baseline_outputs"] is True
