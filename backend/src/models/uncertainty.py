"""
ClimateGuard AI - Uncertainty Reporting & Cross-Engine Consistency (Day 6)
Produces structured uncertainty reports and verifies cross-engine consistency
between the FloodRiskEngine (Day 4) and LandslideRiskEngine (Day 5).

Clearly distinguishes:
1. Evidence quality (completeness, freshness, provenance)
2. Model uncertainty (uncalibrated weights, missing physics/DEM)
3. Prediction probability (NOT available in current prototype)
4. Operational warning status (NEVER an official Sri Lankan warning)
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Union

from backend.src.features.feature_schema import ProvenanceLabel
from backend.src.models.evaluation import EvaluationReadinessSummary
from backend.src.models.flood_risk_engine import FloodRiskAssessment
from backend.src.models.landslide_risk_engine import LandslideRiskAssessment


@dataclass
class UncertaintyReport:
    """Structured uncertainty report for a single flood or landslide assessment."""
    hazard_type: str  # "flood" | "landslide"
    station_id: str
    missing_inputs: List[str]
    data_provenance: Dict[str, str]
    data_age_hours: Optional[float]
    data_freshness: str
    spatial_resolution: str
    temporal_resolution: str
    geographic_coverage: str
    unverified_terrain_information: bool
    unverified_historical_records: bool
    model_limitations: List[str]
    unreliability_reasons: List[str]

    # Explicit 4-way conceptual separation
    evidence_quality: str
    model_uncertainty_level: str
    prediction_probability_status: str
    operational_warning_status: str

    # Separate 7-dimension evaluation readiness summary
    evaluation_dimensions: Dict[str, str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class UncertaintyReporter:
    """Generates structured uncertainty reports and checks cross-engine consistency."""

    def _build_report(
        self,
        hazard_type: str,
        assessment: Union[FloodRiskAssessment, LandslideRiskAssessment],
        spatial_resolution: str,
        temporal_resolution: str,
    ) -> UncertaintyReport:
        unverified_terrain = any(
            m in assessment.missing_features
            for m in ("elevation_m", "slope_degrees", "distance_to_river_km (verified)")
        )
        unverified_hist = any(
            "historical" in m or "verified_prior" in m
            for m in assessment.missing_features
        )

        reasons: List[str] = []
        rain_prov = assessment.data_sources.get("rainfall_features", "unspecified")
        if rain_prov == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            reasons.append("Input rainfall is SYNTHETIC_TEST_DATA; results have zero operational validity.")
        elif rain_prov != ProvenanceLabel.OBSERVED.value:
            reasons.append(f"Rainfall relies on '{rain_prov}' rather than physical rain-gauge observations.")

        if assessment.data_freshness in ("stale", "future_timestamp"):
            reasons.append(f"Observation freshness is '{assessment.data_freshness}' ({assessment.freshness_age_hours}h).")
        if unverified_terrain:
            reasons.append("Real Copernicus DEM and/or verified river/geological layers are unavailable.")
        if unverified_hist:
            reasons.append("No verified official historical disaster records matched for empirical context.")
        reasons.append("Composite risk index uses uncalibrated provisional research weights.")

        if rain_prov == ProvenanceLabel.SYNTHETIC_TEST_DATA.value or assessment.risk_category == "Insufficient Data":
            uncertainty_lvl = "HIGH_UNCERTAINTY"
        elif unverified_terrain or unverified_hist or assessment.data_freshness != "fresh":
            uncertainty_lvl = "ELEVATED_UNCERTAINTY"
        else:
            uncertainty_lvl = "MODERATE_UNCERTAINTY"

        coverage_desc = (
            f"Point ({assessment.latitude}, {assessment.longitude}); "
            f"within_unverified_aoi_bbox={assessment.within_unverified_aoi_bbox} "
            "(approximate rectangular AOI, NOT a verified watershed boundary)."
        )

        eval_dims = EvaluationReadinessSummary(
            input_data_quality=f"Freshness={assessment.data_freshness}, MissingCount={len(assessment.missing_features)}",
            evidence_quality=f"{assessment.evidence_quality} ({assessment.evidence_quality_reason})",
            risk_classification=f"{assessment.risk_category} (internal prototype category, is_official_warning={assessment.is_official_warning})",
            predictive_performance="UNVALIDATED: No local historical ground-truth archive available.",
            model_uncertainty=uncertainty_lvl,
            geographic_coverage=coverage_desc,
            temporal_coverage=f"Single-epoch assessment at {assessment.latest_observation_timestamp}",
        )

        return UncertaintyReport(
            hazard_type=hazard_type,
            station_id=assessment.station_id,
            missing_inputs=list(assessment.missing_features),
            data_provenance=dict(assessment.data_sources),
            data_age_hours=assessment.freshness_age_hours,
            data_freshness=assessment.data_freshness,
            spatial_resolution=spatial_resolution,
            temporal_resolution=temporal_resolution,
            geographic_coverage=coverage_desc,
            unverified_terrain_information=unverified_terrain,
            unverified_historical_records=unverified_hist,
            model_limitations=list(assessment.limitations),
            unreliability_reasons=reasons,
            evidence_quality=assessment.evidence_quality,
            model_uncertainty_level=uncertainty_lvl,
            prediction_probability_status=(
                "NOT_AVAILABLE: Provisional composite index is NOT a calibrated probability."
            ),
            operational_warning_status=(
                "NOT_AN_OFFICIAL_WARNING: Refer to Sri Lankan DMC, NBRO, and Irrigation Department."
            ),
            evaluation_dimensions=eval_dims.to_dict(),
        )

    def build_from_flood_assessment(
        self,
        assessment: FloodRiskAssessment,
        spatial_resolution: str = "~11 km NWP grid (or point)",
        temporal_resolution: str = "Hourly",
    ) -> UncertaintyReport:
        """Build structured uncertainty report from a FloodRiskAssessment."""
        return self._build_report("flood", assessment, spatial_resolution, temporal_resolution)

    def build_from_landslide_assessment(
        self,
        assessment: LandslideRiskAssessment,
        spatial_resolution: str = "~11 km NWP grid (or point)",
        temporal_resolution: str = "Hourly",
    ) -> UncertaintyReport:
        """Build structured uncertainty report from a LandslideRiskAssessment."""
        return self._build_report("landslide", assessment, spatial_resolution, temporal_resolution)

    def check_cross_engine_consistency(
        self,
        flood: FloodRiskAssessment,
        landslide: LandslideRiskAssessment,
    ) -> Dict[str, Any]:
        """
        Verify structural, provenance, freshness, disclaimer, and evidence-quality
        consistency between FloodRiskAssessment and LandslideRiskAssessment for the same input.
        """
        checks = {
            "same_station_id": flood.station_id == landslide.station_id,
            "same_timestamp": flood.latest_observation_timestamp == landslide.latest_observation_timestamp,
            "same_freshness": flood.data_freshness == landslide.data_freshness,
            "same_disclaimer": flood.disclaimer == landslide.disclaimer,
            "both_non_official": (flood.is_official_warning is False) and (landslide.is_official_warning is False),
            "same_aoi_containment": flood.within_unverified_aoi_bbox == landslide.within_unverified_aoi_bbox,
            "consistent_insufficient_data": (
                (flood.risk_category == "Insufficient Data") == (landslide.risk_category == "Insufficient Data")
            )
            if not flood.available_features and not landslide.available_features
            else True,
        }
        return {
            "is_consistent": all(checks.values()),
            "checks": checks,
        }
