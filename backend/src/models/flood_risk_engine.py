"""
ClimateGuard AI - Explainable Flood Risk Assessment Engine (Day 4 Prototype)
Evaluates flood-risk indicators for the Kalu Ganga approximate study area using
explicitly separated indicators, provisional research weights, data-freshness checks,
and strict evidence-quality / confidence classification.

IMPORTANT:
- Internal research prototype ONLY; NEVER issues official Sri Lankan flood warnings.
- Does NOT invent terrain, river-level, or historical flood observations.
- Never conflates evidence-quality confidence with probability of flooding.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import math

from backend.config import KALU_GANGA_BBOX, SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.elevation_service import elevation_service
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityValidator
from backend.src.features.feature_schema import (
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)


class FloodRiskCategory(str, Enum):
    """Internal prototype flood risk categories (NOT official Sri Lankan warning levels)."""
    INSUFFICIENT_DATA = "Insufficient Data"
    LOW = "Low"
    MODERATE = "Moderate"
    ELEVATED = "Elevated"
    HIGH = "High"


class EvidenceQuality(str, Enum):
    """Confidence / evidence-quality classification (distinct from flood probability)."""
    INSUFFICIENT = "Insufficient"
    LOW = "Low"
    MODERATE = "Moderate"
    HIGH = "High"


@dataclass(frozen=True)
class ProvisionalFloodWeights:
    """
    Configurable provisional research weights and reference scales.
    EXPLICITLY UNCALIBRATED: These are provisional research assumptions, NOT
    validated hydrological parameters or official Sri Lankan thresholds.
    """
    rainfall_intensity_weight: float = 0.30
    accumulated_rainfall_weight: float = 0.40
    terrain_drainage_weight: float = 0.20
    historical_evidence_weight: float = 0.10

    # Provisional reference scales for [0, 1] indicator normalization
    intensity_1h_ref_mm: float = 50.0
    intensity_3h_ref_mm: float = 90.0
    accum_24h_ref_mm: float = 150.0
    accum_72h_ref_mm: float = 250.0
    api_7d_ref_mm: float = 200.0
    assumption_label: str = "PROVISIONAL_RESEARCH_ASSUMPTION (Uncalibrated)"

    def validate(self) -> None:
        weights = [
            self.rainfall_intensity_weight,
            self.accumulated_rainfall_weight,
            self.terrain_drainage_weight,
            self.historical_evidence_weight,
        ]
        if any(w < 0.0 or math.isnan(w) or math.isinf(w) for w in weights):
            raise ValueError("All provisional indicator weights must be finite and >= 0.")
        if sum(weights) <= 0.0:
            raise ValueError("Sum of provisional indicator weights must be > 0.")
        for name, scale in (
            ("intensity_1h_ref_mm", self.intensity_1h_ref_mm),
            ("intensity_3h_ref_mm", self.intensity_3h_ref_mm),
            ("accum_24h_ref_mm", self.accum_24h_ref_mm),
            ("accum_72h_ref_mm", self.accum_72h_ref_mm),
            ("api_7d_ref_mm", self.api_7d_ref_mm),
        ):
            if scale <= 0.0 or math.isnan(scale):
                raise ValueError(f"{name} must be > 0.")


@dataclass
class IndicatorResult:
    """Individual explainable flood-risk indicator output."""
    name: str
    score: Optional[float]  # [0.0, 1.0] or None when unavailable
    available: bool
    input_features: List[str]
    missing_features: List[str]
    calculation_method: str
    unit: str
    data_source: str
    limitations: str
    confidence_implication: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FloodRiskAssessment:
    """Complete explainable flood risk assessment output."""
    station_id: str
    latitude: float
    longitude: float
    within_unverified_aoi_bbox: bool
    risk_category: str
    is_official_warning: bool
    provisional_composite_index: Optional[float]
    provisional_weights_label: str
    indicators: Dict[str, Dict[str, Any]]
    available_features: List[str]
    missing_features: List[str]
    data_sources: Dict[str, str]
    latest_observation_timestamp: str
    data_freshness: str
    freshness_age_hours: Optional[float]
    evidence_quality: str
    evidence_quality_reason: str
    explanation: str
    limitations: List[str]
    excluded_unvalidated_indicators: List[str] = field(default_factory=list)
    disclaimer: str = SYSTEM_DISCLAIMER_NOTICE["en"]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class FloodRiskEngine:
    """Modular, confidence-aware flood risk assessment engine (Day 4 prototype)."""

    FRESH_MAX_HOURS = 3.0
    AGING_MAX_HOURS = 6.0

    def __init__(
        self,
        weights: Optional[ProvisionalFloodWeights] = None,
        validator: Optional[DataQualityValidator] = None,
    ):
        self.weights = weights or ProvisionalFloodWeights()
        self.weights.validate()
        self.validator = validator or DataQualityValidator()

    def _clamp01(self, val: float) -> float:
        return round(min(1.0, max(0.0, val)), 4)

    def _evaluate_freshness(
        self,
        obs_time_iso: str,
        assessment_time: Optional[datetime] = None,
    ) -> Tuple[str, Optional[float]]:
        """Classify observation freshness relative to assessment_time."""
        obs_dt = self.validator.parse_and_normalize_timestamp(obs_time_iso)
        ref_dt = assessment_time or datetime.now(COLOMBO_TZ)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=COLOMBO_TZ)
        else:
            ref_dt = ref_dt.astimezone(COLOMBO_TZ)

        age_hours = round((ref_dt - obs_dt).total_seconds() / 3600.0, 2)
        if age_hours < -0.5:
            return "future_timestamp", age_hours
        if age_hours <= self.FRESH_MAX_HOURS:
            return "fresh", max(0.0, age_hours)
        if age_hours <= self.AGING_MAX_HOURS:
            return "aging", age_hours
        return "stale", age_hours

    def _compute_rainfall_intensity_indicator(self, fv: FeatureVector) -> IndicatorResult:
        inputs_used: List[str] = []
        missing: List[str] = []
        ratios: List[float] = []

        if fv.rain_1h_mm is not None:
            if fv.rain_1h_mm < 0:
                raise ValueError(f"Negative rain_1h_mm is invalid: {fv.rain_1h_mm}")
            inputs_used.append("rain_1h_mm")
            ratios.append(fv.rain_1h_mm / self.weights.intensity_1h_ref_mm)
        else:
            missing.append("rain_1h_mm")

        if fv.rain_3h_mm is not None:
            if fv.rain_3h_mm < 0:
                raise ValueError(f"Negative rain_3h_mm is invalid: {fv.rain_3h_mm}")
            inputs_used.append("rain_3h_mm")
            ratios.append(fv.rain_3h_mm / self.weights.intensity_3h_ref_mm)
        else:
            missing.append("rain_3h_mm")

        source = fv.provenance_by_feature.get("rainfall_features", "unspecified")
        available = len(ratios) > 0
        score = self._clamp01(max(ratios)) if available else None

        return IndicatorResult(
            name="rainfall_intensity",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=missing,
            calculation_method=(
                f"max(rain_1h/{self.weights.intensity_1h_ref_mm}, "
                f"rain_3h/{self.weights.intensity_3h_ref_mm}) clamped to [0, 1] [PROVISIONAL]"
            ),
            unit="normalized_index_0_to_1",
            data_source=source,
            limitations="Short-duration convective peaks may be smoothed in gridded NWP/satellite estimates.",
            confidence_implication=(
                "High uncertainty if NWP/synthetic rather than physical rain gauge."
                if source != ProvenanceLabel.OBSERVED.value
                else "Direct gauge intensity improves short-term flash-flood signal."
            ),
        )

    def _compute_accumulated_rainfall_indicator(self, fv: FeatureVector) -> IndicatorResult:
        inputs_used: List[str] = []
        missing: List[str] = []
        ratios: List[float] = []

        for fname, val, ref in (
            ("rain_24h_mm", fv.rain_24h_mm, self.weights.accum_24h_ref_mm),
            ("rain_72h_mm", fv.rain_72h_mm, self.weights.accum_72h_ref_mm),
            ("api_7d_mm", fv.api_7d_mm, self.weights.api_7d_ref_mm),
        ):
            if val is not None:
                if val < 0:
                    raise ValueError(f"Negative {fname} is invalid: {val}")
                inputs_used.append(fname)
                ratios.append(min(1.0, val / ref))
            else:
                missing.append(fname)

        source = fv.provenance_by_feature.get("rainfall_features", "unspecified")
        available = len(ratios) > 0
        score = self._clamp01(sum(ratios) / len(ratios)) if available else None

        return IndicatorResult(
            name="accumulated_rainfall",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=missing,
            calculation_method=(
                f"Mean of available normalized ratios (24h/{self.weights.accum_24h_ref_mm}, "
                f"72h/{self.weights.accum_72h_ref_mm}, api_7d/{self.weights.api_7d_ref_mm}) [PROVISIONAL]"
            ),
            unit="normalized_index_0_to_1",
            data_source=source,
            limitations=(
                f"Missingness in 24h={fv.missing_hours_24h}h, 72h={fv.missing_hours_72h}h. "
                "Does not model upstream-to-downstream river routing."
            ),
            confidence_implication="Reduced confidence when 72h or 7-day antecedent history is missing.",
        )

    def _compute_terrain_drainage_indicator(
        self,
        fv: FeatureVector,
        is_verified_river_geometry: bool = False,
        is_hydrology_validated: bool = False,
    ) -> IndicatorResult:
        inputs_used: List[str] = []
        missing: List[str] = []
        sub_scores: List[float] = []

        if fv.elevation_m is not None:
            inputs_used.append("elevation_m")
            # Lower floodplain elevation (<50m) has higher riverine inundation propensity
            sub_scores.append(self._clamp01(1.0 - (max(0.0, fv.elevation_m) / 100.0)))
        else:
            missing.append("elevation_m")

        if fv.slope_degrees is not None:
            inputs_used.append("slope_degrees")
            # Flatter terrain (<15 deg) accumulates surface water more readily
            sub_scores.append(self._clamp01(1.0 - (max(0.0, fv.slope_degrees) / 20.0)))
        else:
            missing.append("slope_degrees")

        if fv.distance_to_river_km is not None and is_verified_river_geometry:
            inputs_used.append("distance_to_river_km")
            sub_scores.append(self._clamp01(1.0 - (max(0.0, fv.distance_to_river_km) / 5.0)))
        else:
            missing.append("distance_to_river_km (verified)")

        if fv.flow_accumulation_cells is not None and fv.flow_accumulation_cells > 0:
            if is_hydrology_validated:
                inputs_used.append("flow_accumulation_cells")
                sub_scores.append(self._clamp01(math.log10(fv.flow_accumulation_cells + 1.0) / 4.0))
            else:
                # Gate unvalidated D8 flow accumulation out of scoring until independently validated
                missing.append("flow_accumulation_cells (excluded: unvalidated hydrology)")
        else:
            missing.append("flow_accumulation_cells")

        # Require at least verified elevation AND slope (or verified river distance)
        available = (fv.elevation_m is not None and fv.slope_degrees is not None)
        score = self._clamp01(sum(sub_scores) / len(sub_scores)) if available else None
        source = fv.provenance_by_feature.get("terrain_dem_features", "unavailable")

        return IndicatorResult(
            name="terrain_drainage_context",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=missing,
            calculation_method=(
                "Mean of normalized low-elevation, gentle-slope"
                + (", verified-river-proximity" if is_verified_river_geometry else "")
                + (", validated D8 flow accumulation" if is_hydrology_validated else " [unvalidated D8 flow_accumulation_cells excluded]")
                + " [PROVISIONAL]"
            ),
            unit="normalized_index_0_to_1",
            data_source=source,
            limitations=(
                "Reduced-capability mode: real Copernicus DEM and/or verified HydroSHEDS river geometry unavailable; "
                "schematic AOI is unverified and no hydraulic inundation model is run."
                if not available
                else (
                    "Static DEM elevation/slope proxy only; unvalidated D8 flow_accumulation_cells excluded and "
                    "does not replace 2D hydraulic flood inundation modelling."
                    if not is_hydrology_validated
                    else "Static terrain proxy only; does not replace 2D hydraulic flood inundation modelling."
                )
            ),
            confidence_implication=(
                "Terrain evidence absent; overall evidence quality cannot reach High."
                if not available
                else "Verified DEM elevation/slope improves spatial context, though river-stage gauges and validated hydrology remain needed."
            ),
        )

    def _compute_historical_flood_indicator(
        self,
        fv: FeatureVector,
        historical_events: Optional[List[HistoricalEventRecord]],
        district: Optional[str] = None,
    ) -> IndicatorResult:
        if not historical_events:
            return IndicatorResult(
                name="historical_flood_evidence",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_historical_flood_records"],
                calculation_method="Count of verified official flood events on/before observation_time [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source="unavailable",
                limitations="No historical flood archive provided. Absence of recorded floods does NOT imply zero flood risk.",
                confidence_implication="Missing historical baseline limits empirical validation.",
            )

        obs_dt = self.validator.parse_and_normalize_timestamp(fv.observation_time)
        verified_prior_floods: List[HistoricalEventRecord] = []
        for evt in historical_events:
            if evt.disaster_type != "flood":
                continue
            if evt.verification_status != "verified_official":
                continue
            evt_dt = self.validator.parse_and_normalize_timestamp(evt.event_date)
            if evt_dt > obs_dt:
                # Strictly exclude future events relative to observation_time (no leakage)
                continue
            if district and evt.district.lower() != district.lower():
                continue
            verified_prior_floods.append(evt)

        if not verified_prior_floods:
            return IndicatorResult(
                name="historical_flood_evidence",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_prior_flood_records_for_location"],
                calculation_method="Count of verified official flood events on/before observation_time [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source=ProvenanceLabel.HISTORICAL_EVENT_RECORD.value,
                limitations="Zero verified prior flood records matched; absence of records is UNKNOWN, not a negative label.",
                confidence_implication="No empirical flood frequency adjustment applied.",
            )

        count = len(verified_prior_floods)
        score = self._clamp01(0.4 + 0.2 * count)
        return IndicatorResult(
            name="historical_flood_evidence",
            score=score,
            available=True,
            input_features=[f"verified_flood_events_count={count}"],
            missing_features=[],
            calculation_method="min(1.0, 0.4 + 0.2 * verified_prior_flood_count) [PROVISIONAL]",
            unit="normalized_index_0_to_1",
            data_source=ProvenanceLabel.HISTORICAL_EVENT_RECORD.value,
            limitations="Archive completeness varies by DSD and year; reflects historical reporting frequency.",
            confidence_implication="Provides historical recurrence context without replacing real-time gauge measurements.",
        )

    def _classify_evidence_quality(
        self,
        fv: FeatureVector,
        freshness: str,
        terrain_ind: IndicatorResult,
        rainfall_available: bool,
        is_verified_river_geometry: bool,
    ) -> Tuple[EvidenceQuality, str]:
        """Determine confidence / evidence-quality classification (never flood probability)."""
        if not rainfall_available:
            return EvidenceQuality.INSUFFICIENT, "No valid rainfall intensity or accumulation inputs available."

        rain_prov = fv.provenance_by_feature.get("rainfall_features", "unspecified")
        if rain_prov == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            return EvidenceQuality.LOW, "Input rainfall is SYNTHETIC_TEST_DATA; cannot produce Moderate/High evidence quality."

        if freshness in ("stale", "future_timestamp"):
            return EvidenceQuality.LOW, f"Rainfall observation is {freshness}; temporal relevance is degraded."

        if not terrain_ind.available or not is_verified_river_geometry:
            return (
                EvidenceQuality.LOW if freshness == "aging" else EvidenceQuality.MODERATE,
                "Rainfall estimates available, but real DEM and/or verified river geometry are missing (reduced-capability mode).",
            )

        if rain_prov == ProvenanceLabel.OBSERVED.value and freshness == "fresh":
            return EvidenceQuality.HIGH, "Fresh observed rainfall, verified DEM terrain, and verified river geometry present."

        return EvidenceQuality.MODERATE, "Fresh NWP/satellite rainfall with verified terrain, but lacking direct physical gauge observations."

    def assess(
        self,
        fv: FeatureVector,
        historical_events: Optional[List[HistoricalEventRecord]] = None,
        district: Optional[str] = None,
        is_verified_river_geometry: bool = False,
        is_hydrology_validated: bool = False,
        assessment_time: Optional[datetime] = None,
    ) -> FloodRiskAssessment:
        """Produce a complete, explainable, confidence-aware flood risk assessment."""
        elevation_service.validate_coordinates(fv.latitude, fv.longitude)
        self.validator.assert_no_feature_leakage(fv)

        within_aoi = KALU_GANGA_BBOX.contains(fv.latitude, fv.longitude)
        freshness, age_hours = self._evaluate_freshness(fv.observation_time, assessment_time=assessment_time)

        ind_intensity = self._compute_rainfall_intensity_indicator(fv)
        ind_accum = self._compute_accumulated_rainfall_indicator(fv)
        ind_terrain = self._compute_terrain_drainage_indicator(
            fv,
            is_verified_river_geometry=is_verified_river_geometry,
            is_hydrology_validated=is_hydrology_validated,
        )
        ind_hist = self._compute_historical_flood_indicator(fv, historical_events=historical_events, district=district)

        excluded_unvalidated: List[str] = []
        if fv.distance_to_river_km is not None and not is_verified_river_geometry:
            excluded_unvalidated.append("distance_to_river_km (unverified river geometry)")
        if fv.flow_accumulation_cells is not None and not is_hydrology_validated:
            excluded_unvalidated.append("flow_accumulation_cells (unvalidated D8 hydrology)")

        indicators_list = [ind_intensity, ind_accum, ind_terrain, ind_hist]
        weight_map = {
            "rainfall_intensity": self.weights.rainfall_intensity_weight,
            "accumulated_rainfall": self.weights.accumulated_rainfall_weight,
            "terrain_drainage_context": self.weights.terrain_drainage_weight,
            "historical_flood_evidence": self.weights.historical_evidence_weight,
        }

        rainfall_available = ind_intensity.available or ind_accum.available
        if not rainfall_available:
            category = FloodRiskCategory.INSUFFICIENT_DATA
            composite = None
        else:
            weighted_sum = 0.0
            active_weight = 0.0
            for ind in indicators_list:
                if ind.available and ind.score is not None:
                    w = weight_map[ind.name]
                    weighted_sum += w * ind.score
                    active_weight += w
            composite = round(weighted_sum / active_weight, 4) if active_weight > 0 else None

            if composite is None:
                category = FloodRiskCategory.INSUFFICIENT_DATA
            elif composite < 0.25:
                category = FloodRiskCategory.LOW
            elif composite < 0.50:
                category = FloodRiskCategory.MODERATE
            elif composite < 0.75:
                category = FloodRiskCategory.ELEVATED
            else:
                category = FloodRiskCategory.HIGH

        ev_quality, ev_reason = self._classify_evidence_quality(
            fv=fv,
            freshness=freshness,
            terrain_ind=ind_terrain,
            rainfall_available=rainfall_available,
            is_verified_river_geometry=is_verified_river_geometry,
        )

        available_features: List[str] = []
        missing_features: List[str] = []
        for ind in indicators_list:
            available_features.extend(ind.input_features)
            missing_features.extend(ind.missing_features)

        limitations: List[str] = [
            "Internal research prototype only; NOT an official Sri Lankan flood warning or evacuation directive.",
            "Composite index uses provisional uncalibrated weights; does not represent probability of flooding.",
            "Kalu Ganga bounding box is an approximate AOI, not a verified hydrological watershed boundary.",
        ]
        if not ind_terrain.available:
            limitations.append("Terrain/drainage indicator unavailable: real Copernicus DEM and verified river geometry not provided.")
        if fv.flow_accumulation_cells is not None and not is_hydrology_validated:
            limitations.append(
                "Unvalidated D8 flow_accumulation_cells is excluded from flood composite scoring until hydrologically validated."
            )
        if fv.provenance_by_feature.get("rainfall_features") == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            limitations.append("Assessment driven by SYNTHETIC_TEST_DATA; for software verification only.")

        explanation = (
            f"Prototype category '{category.value}' (provisional index={composite}) derived from "
            f"{sum(1 for i in indicators_list if i.available)}/4 available indicators. "
            f"Evidence quality is '{ev_quality.value}': {ev_reason}"
        )

        return FloodRiskAssessment(
            station_id=fv.station_id,
            latitude=fv.latitude,
            longitude=fv.longitude,
            within_unverified_aoi_bbox=within_aoi,
            risk_category=category.value,
            is_official_warning=False,
            provisional_composite_index=composite,
            provisional_weights_label=self.weights.assumption_label,
            indicators={ind.name: ind.to_dict() for ind in indicators_list},
            available_features=available_features,
            missing_features=missing_features,
            data_sources=dict(fv.provenance_by_feature),
            latest_observation_timestamp=fv.observation_time,
            data_freshness=freshness,
            freshness_age_hours=age_hours,
            evidence_quality=ev_quality.value,
            evidence_quality_reason=ev_reason,
            explanation=explanation,
            limitations=limitations,
            excluded_unvalidated_indicators=excluded_unvalidated,
        )
