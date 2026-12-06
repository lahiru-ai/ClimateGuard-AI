"""
ClimateGuard AI - Explainable Landslide Risk Assessment Engine (Day 5 Prototype)
Evaluates landslide-risk indicators for the Kalu Ganga approximate study area using
6 separate explainable indicators, provisional research weights, NBRO rainfall reference
criteria (informational only), and strict evidence-quality classification.

IMPORTANT:
- Internal research prototype ONLY; NEVER issues official NBRO/DMC warnings or evacuation orders.
- NBRO rainfall thresholds are reference indicators, NOT a complete landslide probability model.
- Does NOT invent terrain, soil, geological, land-cover, or historical landslide records.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import math

from backend.config import KALU_GANGA_BBOX, NBRO_THRESHOLDS, SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.elevation_service import elevation_service
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityValidator
from backend.src.features.feature_schema import (
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)
from backend.src.models.flood_risk_engine import EvidenceQuality, IndicatorResult


class LandslideRiskCategory(str, Enum):
    """Internal prototype landslide risk categories (NOT official NBRO warning levels)."""
    INSUFFICIENT_DATA = "Insufficient Data"
    LOW = "Low"
    MODERATE = "Moderate"
    ELEVATED = "Elevated"
    HIGH = "High"


@dataclass(frozen=True)
class ProvisionalLandslideWeights:
    """
    Configurable provisional research weights and reference scales.
    EXPLICITLY UNCALIBRATED: Provisional research assumptions, NOT validated
    geotechnical stability factors or official NBRO probabilities.
    """
    rainfall_intensity_weight: float = 0.25
    antecedent_wetness_weight: float = 0.25
    slope_terrain_weight: float = 0.25
    soil_geology_weight: float = 0.10
    land_cover_weight: float = 0.05
    historical_evidence_weight: float = 0.10

    intensity_1h_ref_mm: float = 75.0   # Aligned with NBRO 1h reference scale
    intensity_3h_ref_mm: float = 110.0
    accum_24h_ref_mm: float = 150.0     # Aligned with NBRO 24h Level 3 reference scale
    accum_72h_ref_mm: float = 200.0
    api_7d_ref_mm: float = 200.0
    slope_critical_deg: float = 35.0
    assumption_label: str = "PROVISIONAL_RESEARCH_ASSUMPTION (Uncalibrated)"

    def validate(self) -> None:
        weights = [
            self.rainfall_intensity_weight,
            self.antecedent_wetness_weight,
            self.slope_terrain_weight,
            self.soil_geology_weight,
            self.land_cover_weight,
            self.historical_evidence_weight,
        ]
        if any(w < 0.0 or math.isnan(w) or math.isinf(w) for w in weights):
            raise ValueError("All provisional landslide weights must be finite and >= 0.")
        if sum(weights) <= 0.0:
            raise ValueError("Sum of provisional landslide weights must be > 0.")
        if self.slope_critical_deg <= 0.0 or math.isnan(self.slope_critical_deg):
            raise ValueError("slope_critical_deg must be > 0.")


@dataclass(frozen=True)
class LandslideContextInputs:
    """Optional verified soil, geological, land-cover, and wetness context."""
    soil_moisture_pct: Optional[float] = None
    clay_content_pct: Optional[float] = None
    depth_to_bedrock_cm: Optional[float] = None
    geology_unit: Optional[str] = None
    distance_to_fault_km: Optional[float] = None
    is_verified_soil_geology: bool = False
    soil_geology_source: str = "unavailable"
    land_cover_class: Optional[str] = None  # e.g. bare_cut_slope, plantation_tea_rubber, dense_forest
    is_verified_land_cover: bool = False
    land_cover_source: str = "unavailable"


@dataclass
class NBROReferenceCheck:
    """
    Informational comparison against NBRO rainfall reference criteria.
    NOT an official NBRO warning and NOT a complete landslide probability model.
    """
    criterion_level: str  # NONE, LEVEL_1_YELLOW, LEVEL_2_AMBER, LEVEL_3_RED, UNAVAILABLE
    criterion_description: str
    unit: str
    source: str
    source_url: str
    scope_and_limitations: str
    is_official_warning: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LandslideRiskAssessment:
    """Complete explainable landslide risk assessment output."""
    station_id: str
    latitude: float
    longitude: float
    within_unverified_aoi_bbox: bool
    risk_category: str
    is_official_warning: bool
    provisional_composite_index: Optional[float]
    provisional_weights_label: str
    nbro_reference_check: Dict[str, Any]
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


class LandslideRiskEngine:
    """Modular, confidence-aware landslide risk assessment engine (Day 5 prototype)."""

    FRESH_MAX_HOURS = 3.0
    AGING_MAX_HOURS = 6.0

    LAND_COVER_SUSCEPTIBILITY = {
        "bare_cut_slope": 0.90,
        "disturbed_urban_slope": 0.80,
        "cropland_tea_rubber": 0.55,
        "shrub_grassland": 0.40,
        "dense_forest": 0.20,
    }

    def __init__(
        self,
        weights: Optional[ProvisionalLandslideWeights] = None,
        validator: Optional[DataQualityValidator] = None,
    ):
        self.weights = weights or ProvisionalLandslideWeights()
        self.weights.validate()
        self.validator = validator or DataQualityValidator()

    def _clamp01(self, val: float) -> float:
        return round(min(1.0, max(0.0, val)), 4)

    def _evaluate_freshness(
        self,
        obs_time_iso: str,
        assessment_time: Optional[datetime] = None,
    ) -> Tuple[str, Optional[float]]:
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

    def _evaluate_nbro_reference(self, fv: FeatureVector) -> NBROReferenceCheck:
        """Compare available 1h/24h rainfall against NBRO reference criteria using strict '>'."""
        r1 = fv.rain_1h_mm
        r24 = fv.rain_24h_mm
        if r1 is None and r24 is None:
            return NBROReferenceCheck(
                criterion_level="UNAVAILABLE",
                criterion_description="1h and 24h rainfall unavailable.",
                unit="mm",
                source="National Building Research Organisation (NBRO), Sri Lanka",
                source_url="https://www.nbro.gov.lk/",
                scope_and_limitations="1h and 24h rainfall unavailable; NBRO reference criterion cannot be evaluated.",
            )

        if (r24 is not None and r24 > NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_24h_mm"]) or (
            r1 is not None and r1 > NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_1h_mm"]
        ):
            lvl = "LEVEL_3_RED"
            desc = "More than 150 mm in 24 hours or more than 75 mm in 1 hour: Level 3 reference."
        elif r24 is not None and r24 > NBRO_THRESHOLDS["LEVEL_2_AMBER"]["rainfall_24h_mm"]:
            lvl = "LEVEL_2_AMBER"
            desc = "More than 100 mm in 24 hours: Level 2 reference."
        elif r24 is not None and r24 > NBRO_THRESHOLDS["LEVEL_1_YELLOW"]["rainfall_24h_mm"]:
            lvl = "LEVEL_1_YELLOW"
            desc = "More than 75 mm in 24 hours: Level 1 reference."
        else:
            lvl = "NONE"
            desc = "At or below 75 mm in 24 hours and 75 mm in 1 hour."

        return NBROReferenceCheck(
            criterion_level=lvl,
            criterion_description=desc,
            unit="mm",
            source="National Building Research Organisation (NBRO), Sri Lanka",
            source_url="https://www.nbro.gov.lk/",
            scope_and_limitations=(
                "Informational rainfall reference check only (DSD-level NBRO guidelines: "
                ">75 mm in 24h Level 1, >100 mm in 24h Level 2, >150 mm in 24h or >75 mm in 1h Level 3). "
                "Not an official NBRO warning and not a complete landslide probability model."
            ),
            is_official_warning=False,
        )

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
            limitations="Gridded NWP/satellite estimates smooth localized intense bursts that trigger shallow slips.",
            confidence_implication=(
                "High uncertainty when derived from NWP/synthetic rather than physical rain gauges."
                if source != ProvenanceLabel.OBSERVED.value
                else "Direct gauge intensity improves short-term triggering assessment."
            ),
        )

    def _compute_antecedent_wetness_indicator(
        self,
        fv: FeatureVector,
        ctx: LandslideContextInputs,
        is_hydrology_validated: bool = False,
    ) -> IndicatorResult:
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

        if ctx.soil_moisture_pct is not None:
            if not (0.0 <= ctx.soil_moisture_pct <= 100.0):
                raise ValueError(f"soil_moisture_pct must be in [0, 100], got {ctx.soil_moisture_pct}")
            inputs_used.append("soil_moisture_pct")
            ratios.append(ctx.soil_moisture_pct / 100.0)
        else:
            missing.append("soil_moisture_pct")

        if fv.twi is not None:
            if is_hydrology_validated:
                inputs_used.append("twi")
                ratios.append(self._clamp01(fv.twi / 15.0))
            else:
                # Gate unvalidated TWI out of antecedent wetness scoring until independently validated
                missing.append("twi (excluded: unvalidated hydrology)")
        else:
            missing.append("twi")

        source = fv.provenance_by_feature.get("rainfall_features", "unspecified")
        available = len(ratios) > 0
        score = self._clamp01(sum(ratios) / len(ratios)) if available else None

        return IndicatorResult(
            name="antecedent_rainfall_wetness",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=missing,
            calculation_method=(
                "Mean of available normalized 24h/72h/API-7d rainfall, soil moisture"
                + (", and validated TWI" if is_hydrology_validated else " [unvalidated TWI excluded]")
                + " [PROVISIONAL]"
            ),
            unit="normalized_index_0_to_1",
            data_source=source,
            limitations=(
                "Pore-water pressure build-up in saprolite cannot be directly measured from rainfall proxies alone; "
                "unvalidated DEM-derived TWI is excluded until hydrologically validated."
                if not is_hydrology_validated
                else "Pore-water pressure build-up in saprolite cannot be directly measured from rainfall proxies alone."
            ),
            confidence_implication="Reduced confidence when 72h, API-7d, or validated hydrological context are missing.",
        )

    def _compute_slope_terrain_indicator(self, fv: FeatureVector) -> IndicatorResult:
        inputs_used: List[str] = []
        missing: List[str] = []

        if fv.slope_degrees is not None:
            if fv.slope_degrees < 0 or fv.slope_degrees > 90:
                raise ValueError(f"slope_degrees must be in [0, 90], got {fv.slope_degrees}")
            inputs_used.append("slope_degrees")
        else:
            missing.append("slope_degrees")

        if fv.elevation_m is not None:
            inputs_used.append("elevation_m")
        else:
            missing.append("elevation_m")

        if fv.aspect_degrees is not None:
            inputs_used.append("aspect_degrees")
        else:
            missing.append("aspect_degrees")

        available = fv.slope_degrees is not None
        score = self._clamp01(fv.slope_degrees / self.weights.slope_critical_deg) if available else None
        source = fv.provenance_by_feature.get("terrain_dem_features", "unavailable")

        return IndicatorResult(
            name="slope_and_terrain",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=missing,
            calculation_method=f"slope_degrees / {self.weights.slope_critical_deg} clamped to [0, 1] [PROVISIONAL]",
            unit="normalized_index_0_to_1",
            data_source=source,
            limitations=(
                "Reduced-capability mode: real Copernicus DEM slope unavailable; no synthetic terrain generated."
                if not available
                else "30m DEM smooths steep road-cut failures (<15m) common in Ratnapura."
            ),
            confidence_implication=(
                "Slope evidence absent; overall evidence quality cannot reach High."
                if not available
                else "Verified DEM slope provides physical terrain susceptibility context."
            ),
        )

    def _compute_soil_geology_indicator(self, ctx: LandslideContextInputs) -> IndicatorResult:
        if not ctx.is_verified_soil_geology:
            return IndicatorResult(
                name="soil_and_geological_context",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_soil_properties", "verified_geological_unit"],
                calculation_method="Verified clay content, bedrock depth, and fault proximity index [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source=ctx.soil_geology_source,
                limitations="GSMB 1:100k geological sheets and local geotechnical borehole data not yet ingested.",
                confidence_implication="Missing soil/geology limits geotechnical certainty.",
            )

        inputs_used: List[str] = []
        sub_scores: List[float] = []
        if ctx.clay_content_pct is not None:
            inputs_used.append("clay_content_pct")
            sub_scores.append(self._clamp01(ctx.clay_content_pct / 60.0))
        if ctx.distance_to_fault_km is not None:
            inputs_used.append("distance_to_fault_km")
            sub_scores.append(self._clamp01(1.0 - (max(0.0, ctx.distance_to_fault_km) / 5.0)))
        if ctx.geology_unit:
            inputs_used.append(f"geology_unit={ctx.geology_unit}")
            sub_scores.append(0.6)

        available = len(sub_scores) > 0
        score = self._clamp01(sum(sub_scores) / len(sub_scores)) if available else None
        return IndicatorResult(
            name="soil_and_geological_context",
            score=score,
            available=available,
            input_features=inputs_used,
            missing_features=[] if available else ["soil_geology_attributes"],
            calculation_method="Mean of verified clay content, fault proximity, and lithology context [PROVISIONAL]",
            unit="normalized_index_0_to_1",
            data_source=ctx.soil_geology_source,
            limitations="SoilGrids 250m is too coarse for individual cut-slope stability analysis.",
            confidence_implication="Provides regional lithological context.",
        )

    def _compute_land_cover_indicator(self, ctx: LandslideContextInputs) -> IndicatorResult:
        if not ctx.is_verified_land_cover or not ctx.land_cover_class:
            return IndicatorResult(
                name="land_cover_context",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_land_cover_class"],
                calculation_method="Land-cover susceptibility lookup (ESA WorldCover / field survey) [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source=ctx.land_cover_source,
                limitations="ESA WorldCover 10m tiles not yet ingested locally.",
                confidence_implication="Missing land-cover context; vegetation root reinforcement unassessed.",
            )

        lc_key = ctx.land_cover_class.strip().lower()
        score = self.LAND_COVER_SUSCEPTIBILITY.get(lc_key, 0.50)
        return IndicatorResult(
            name="land_cover_context",
            score=score,
            available=True,
            input_features=[f"land_cover_class={lc_key}"],
            missing_features=[],
            calculation_method="Lookup susceptibility weight by verified land-cover class [PROVISIONAL]",
            unit="normalized_index_0_to_1",
            data_source=ctx.land_cover_source,
            limitations="10m satellite land cover may miss recent small-scale slope cutting.",
            confidence_implication="Improves surface stability context.",
        )

    def _compute_historical_landslide_indicator(
        self,
        fv: FeatureVector,
        historical_events: Optional[List[HistoricalEventRecord]],
        district: Optional[str] = None,
    ) -> IndicatorResult:
        if not historical_events:
            return IndicatorResult(
                name="historical_landslide_evidence",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_historical_landslide_records"],
                calculation_method="Count of verified official landslide events on/before observation_time [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source="unavailable",
                limitations="No historical landslide archive provided. Absence of recorded landslides does NOT imply slope stability.",
                confidence_implication="Missing historical baseline limits empirical validation.",
            )

        obs_dt = self.validator.parse_and_normalize_timestamp(fv.observation_time)
        verified_prior: List[HistoricalEventRecord] = []
        for evt in historical_events:
            if evt.disaster_type != "landslide":
                continue
            if evt.verification_status != "verified_official":
                continue
            evt_dt = self.validator.parse_and_normalize_timestamp(evt.event_date)
            if evt_dt > obs_dt:
                continue
            if district and evt.district.lower() != district.lower():
                continue
            verified_prior.append(evt)

        if not verified_prior:
            return IndicatorResult(
                name="historical_landslide_evidence",
                score=None,
                available=False,
                input_features=[],
                missing_features=["verified_prior_landslide_records_for_location"],
                calculation_method="Count of verified official landslide events on/before observation_time [PROVISIONAL]",
                unit="normalized_index_0_to_1",
                data_source=ProvenanceLabel.HISTORICAL_EVENT_RECORD.value,
                limitations="Zero verified prior landslide records matched; absence of records is UNKNOWN, not a negative label.",
                confidence_implication="No empirical landslide frequency adjustment applied.",
            )

        count = len(verified_prior)
        score = self._clamp01(0.4 + 0.2 * count)
        return IndicatorResult(
            name="historical_landslide_evidence",
            score=score,
            available=True,
            input_features=[f"verified_landslide_events_count={count}"],
            missing_features=[],
            calculation_method="min(1.0, 0.4 + 0.2 * verified_prior_landslide_count) [PROVISIONAL]",
            unit="normalized_index_0_to_1",
            data_source=ProvenanceLabel.HISTORICAL_EVENT_RECORD.value,
            limitations="Reporting completeness improved post-2003; reflects recorded slope failures only.",
            confidence_implication="Provides historical recurrence context.",
        )

    def _classify_evidence_quality(
        self,
        fv: FeatureVector,
        freshness: str,
        slope_ind: IndicatorResult,
        rainfall_available: bool,
    ) -> Tuple[EvidenceQuality, str]:
        if not rainfall_available:
            return EvidenceQuality.INSUFFICIENT, "No valid rainfall intensity or antecedent wetness inputs available."

        rain_prov = fv.provenance_by_feature.get("rainfall_features", "unspecified")
        if rain_prov == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            return EvidenceQuality.LOW, "Input rainfall is SYNTHETIC_TEST_DATA; capped at Low evidence quality."

        if freshness in ("stale", "future_timestamp"):
            return EvidenceQuality.LOW, f"Rainfall observation is {freshness}; temporal relevance is degraded."

        if not slope_ind.available:
            return (
                EvidenceQuality.LOW if freshness == "aging" else EvidenceQuality.MODERATE,
                "Rainfall estimates available, but verified DEM slope is missing (reduced-capability mode).",
            )

        if rain_prov == ProvenanceLabel.OBSERVED.value and freshness == "fresh":
            return EvidenceQuality.HIGH, "Fresh observed rainfall and verified DEM slope terrain present."

        return EvidenceQuality.MODERATE, "Fresh NWP/satellite rainfall with verified DEM slope, lacking physical rain-gauge observations."

    def assess(
        self,
        fv: FeatureVector,
        context: Optional[LandslideContextInputs] = None,
        historical_events: Optional[List[HistoricalEventRecord]] = None,
        district: Optional[str] = None,
        is_hydrology_validated: bool = False,
        assessment_time: Optional[datetime] = None,
    ) -> LandslideRiskAssessment:
        """Produce a complete, explainable, confidence-aware landslide risk assessment."""
        elevation_service.validate_coordinates(fv.latitude, fv.longitude)
        self.validator.assert_no_feature_leakage(fv)

        ctx = context or LandslideContextInputs()
        within_aoi = KALU_GANGA_BBOX.contains(fv.latitude, fv.longitude)
        freshness, age_hours = self._evaluate_freshness(fv.observation_time, assessment_time=assessment_time)

        nbro_ref = self._evaluate_nbro_reference(fv)
        ind_intensity = self._compute_rainfall_intensity_indicator(fv)
        ind_antecedent = self._compute_antecedent_wetness_indicator(
            fv, ctx, is_hydrology_validated=is_hydrology_validated
        )
        ind_slope = self._compute_slope_terrain_indicator(fv)
        ind_soil = self._compute_soil_geology_indicator(ctx)
        ind_lc = self._compute_land_cover_indicator(ctx)
        ind_hist = self._compute_historical_landslide_indicator(fv, historical_events=historical_events, district=district)

        excluded_unvalidated: List[str] = []
        if fv.twi is not None and not is_hydrology_validated:
            excluded_unvalidated.append("twi (unvalidated D8 hydrology)")

        indicators_list = [ind_intensity, ind_antecedent, ind_slope, ind_soil, ind_lc, ind_hist]
        weight_map = {
            "rainfall_intensity": self.weights.rainfall_intensity_weight,
            "antecedent_rainfall_wetness": self.weights.antecedent_wetness_weight,
            "slope_and_terrain": self.weights.slope_terrain_weight,
            "soil_and_geological_context": self.weights.soil_geology_weight,
            "land_cover_context": self.weights.land_cover_weight,
            "historical_landslide_evidence": self.weights.historical_evidence_weight,
        }

        rainfall_available = ind_intensity.available or ind_antecedent.available
        if not rainfall_available:
            category = LandslideRiskCategory.INSUFFICIENT_DATA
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
                category = LandslideRiskCategory.INSUFFICIENT_DATA
            elif composite < 0.25:
                category = LandslideRiskCategory.LOW
            elif composite < 0.50:
                category = LandslideRiskCategory.MODERATE
            elif composite < 0.75:
                category = LandslideRiskCategory.ELEVATED
            else:
                category = LandslideRiskCategory.HIGH

        ev_quality, ev_reason = self._classify_evidence_quality(
            fv=fv,
            freshness=freshness,
            slope_ind=ind_slope,
            rainfall_available=rainfall_available,
        )

        available_features: List[str] = []
        missing_features: List[str] = []
        for ind in indicators_list:
            available_features.extend(ind.input_features)
            missing_features.extend(ind.missing_features)

        limitations: List[str] = [
            "Internal research prototype only; NOT an official NBRO landslide early warning or evacuation order.",
            "NBRO rainfall reference criteria are informational indicators, NOT a calibrated landslide probability model.",
            "Composite index uses provisional uncalibrated weights; does not represent landslide probability.",
        ]
        if not ind_slope.available:
            limitations.append("Slope/terrain indicator unavailable: real Copernicus DEM not provided (reduced-capability mode).")
        if fv.twi is not None and not is_hydrology_validated:
            limitations.append(
                "Unvalidated D8-derived TWI is excluded from landslide wetness scoring until hydrologically validated."
            )
        if fv.provenance_by_feature.get("rainfall_features") == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            limitations.append("Assessment driven by SYNTHETIC_TEST_DATA; for software verification only.")

        explanation = (
            f"Prototype landslide category '{category.value}' (provisional index={composite}) derived from "
            f"{sum(1 for i in indicators_list if i.available)}/6 available indicators; "
            f"NBRO reference criterion='{nbro_ref.criterion_level}'. "
            f"Evidence quality is '{ev_quality.value}': {ev_reason}"
        )

        return LandslideRiskAssessment(
            station_id=fv.station_id,
            latitude=fv.latitude,
            longitude=fv.longitude,
            within_unverified_aoi_bbox=within_aoi,
            risk_category=category.value,
            is_official_warning=False,
            provisional_composite_index=composite,
            provisional_weights_label=self.weights.assumption_label,
            nbro_reference_check=nbro_ref.to_dict(),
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
