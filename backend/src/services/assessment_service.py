"""
ClimateGuard AI - Assessment & Data Availability Service Layer (Day 7)
Connects FastAPI routes to existing Day 1-6 domain modules without duplicating
risk, GIS, data-quality, or uncertainty calculations.
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, Optional
import uuid

from backend.config import GEO_DIR, KALU_GANGA_BBOX, REFERENCE_DIR, SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.data_catalog import global_catalog
from backend.src.data.historical_baseline import HistoricalBaselinePipeline
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityValidator
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.gis.study_area_validator import StudyAreaValidator
from backend.src.models.flood_risk_engine import FloodRiskEngine
from backend.src.models.landslide_risk_engine import LandslideContextInputs, LandslideRiskEngine
from backend.src.models.uncertainty import UncertaintyReporter
from backend.src.api.schemas import (
    AssessmentInputBase,
    CombinedAssessmentRequest,
    FloodAssessmentRequest,
    LandslideAssessmentRequest,
)


class AssessmentService:
    """Service layer orchestrating flood, landslide, and data-availability workflows."""

    def __init__(self):
        self.validator = DataQualityValidator()
        self.flood_engine = FloodRiskEngine(validator=self.validator)
        self.landslide_engine = LandslideRiskEngine(validator=self.validator)
        self.uncertainty_reporter = UncertaintyReporter()
        self.baseline_pipeline = HistoricalBaselinePipeline(validator=self.validator)
        self.study_area_validator = StudyAreaValidator()

    def _to_mm(self, val: Optional[float], unit: str, resolution: str = "hourly") -> Optional[float]:
        if val is None:
            return None
        return self.validator.convert_rainfall_to_mm(val, unit=unit, temporal_resolution=resolution)

    def _build_feature_vector(self, req: AssessmentInputBase) -> FeatureVector:
        """Convert validated API input into a causal FeatureVector with normalized units/timestamps."""
        norm_dt = self.validator.parse_and_normalize_timestamp(req.observation_time)
        unit = req.rainfall_unit

        r1 = self._to_mm(req.rain_1h, unit, "hourly")
        r3 = self._to_mm(req.rain_3h, unit, "daily")
        r24 = self._to_mm(req.rain_24h, unit, "daily")
        r72 = self._to_mm(req.rain_72h, unit, "daily")
        api7 = self._to_mm(req.api_7d, unit, "daily")

        # Gate TWI strictly on valid slope and positive flow accumulation
        twi_val = req.twi
        if twi_val is not None and (req.slope_degrees is None or req.flow_accumulation_cells is None):
            twi_val = None

        prov: Dict[str, str] = {"rainfall_features": req.provenance_label}
        if req.elevation_m is not None or req.slope_degrees is not None:
            # Client-supplied terrain values are never promoted to server-verified DEM
            prov["terrain_dem_features"] = ProvenanceLabel.MODEL_ESTIMATED.value

        return FeatureVector(
            station_id=req.station_id,
            latitude=req.latitude,
            longitude=req.longitude,
            observation_time=norm_dt.isoformat(),
            rain_1h_mm=r1,
            rain_3h_mm=r3,
            rain_24h_mm=r24,
            rain_72h_mm=r72,
            api_7d_mm=api7,
            elevation_m=req.elevation_m,
            slope_degrees=req.slope_degrees,
            aspect_degrees=req.aspect_degrees,
            flow_accumulation_cells=req.flow_accumulation_cells,
            twi=twi_val,
            provenance_by_feature=prov,
        )

    def _input_basis_note(self, req: AssessmentInputBase) -> str:
        if req.provenance_label == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            return "Based on client-supplied SYNTHETIC_TEST_DATA; not a real-world environmental observation."
        return (
            f"Based on client-supplied '{req.provenance_label}' inputs; local historical/DEM archives "
            "are not yet ingested on the server."
        )

    def assess_flood(self, req: FloodAssessmentRequest) -> Dict[str, Any]:
        """Execute flood risk assessment and attach structured uncertainty report."""
        fv = self._build_feature_vector(req)
        now_dt = datetime.now(COLOMBO_TZ)
        # Server enforces is_verified_river_geometry=False (no client override allowed)
        result = self.flood_engine.assess(
            fv,
            district=req.district,
            is_verified_river_geometry=False,
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_flood_assessment(result)

        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "risk_category": result.risk_category,
            "is_official_warning": False,
            "provisional_composite_index": result.provisional_composite_index,
            "indicators": result.indicators,
            "available_features": result.available_features,
            "missing_features": result.missing_features,
            "evidence_quality": result.evidence_quality,
            "evidence_quality_reason": result.evidence_quality_reason,
            "uncertainty_report": uncertainty.to_dict(),
            "data_provenance": result.data_sources,
            "data_freshness": result.data_freshness,
            "input_basis_note": self._input_basis_note(req),
            "disclaimer": result.disclaimer,
            "_raw_assessment": result,
        }

    def assess_landslide(self, req: LandslideAssessmentRequest) -> Dict[str, Any]:
        """Execute landslide risk assessment and attach structured uncertainty report."""
        fv = self._build_feature_vector(req)
        now_dt = datetime.now(COLOMBO_TZ)
        # Server enforces unverified soil/geology/land-cover flags
        ctx = LandslideContextInputs(
            soil_moisture_pct=req.soil_moisture_pct,
            is_verified_soil_geology=False,
            is_verified_land_cover=False,
        )
        result = self.landslide_engine.assess(
            fv,
            context=ctx,
            district=req.district,
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_landslide_assessment(result)

        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "risk_category": result.risk_category,
            "is_official_warning": False,
            "provisional_composite_index": result.provisional_composite_index,
            "nbro_reference_check": result.nbro_reference_check,
            "indicators": result.indicators,
            "available_features": result.available_features,
            "missing_features": result.missing_features,
            "evidence_quality": result.evidence_quality,
            "evidence_quality_reason": result.evidence_quality_reason,
            "uncertainty_report": uncertainty.to_dict(),
            "data_provenance": result.data_sources,
            "data_freshness": result.data_freshness,
            "input_basis_note": self._input_basis_note(req),
            "disclaimer": result.disclaimer,
            "_raw_assessment": result,
        }

    def assess_combined(self, req: CombinedAssessmentRequest) -> Dict[str, Any]:
        """Run flood and landslide assessments independently and verify cross-engine consistency."""
        flood_out = self.assess_flood(FloodAssessmentRequest(**req.model_dump(exclude={"soil_moisture_pct"})))
        landslide_out = self.assess_landslide(req)

        raw_flood = flood_out.pop("_raw_assessment")
        raw_landslide = landslide_out.pop("_raw_assessment")
        consistency = self.uncertainty_reporter.check_cross_engine_consistency(raw_flood, raw_landslide)

        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": datetime.now(COLOMBO_TZ).isoformat(),
            "flood_assessment": flood_out,
            "landslide_assessment": landslide_out,
            "cross_engine_consistency": consistency,
            "disclaimer": SYSTEM_DISCLAIMER_NOTICE["en"],
        }

    def get_data_availability(self) -> Dict[str, Any]:
        """Return an honest inventory of locally available vs missing datasets."""
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        manifest = self.baseline_pipeline.build_baseline_manifest()

        locally_available = []
        geojson_path = Path(GEO_DIR) / "kalu_ganga_basin.geojson"
        if geojson_path.exists():
            gj_rep = self.study_area_validator.validate_geojson_file(geojson_path)
            locally_available.append({
                "name": "Kalu Ganga Schematic AOI GeoJSON",
                "path": "data/geo/kalu_ganga_basin.geojson",
                "data_type": "estimated_schematic_placeholder",
                "is_verified_watershed": gj_rep.is_verified_watershed,
                "area_km2": gj_rep.area_km2,
                "freshness": "static_placeholder",
            })

        thresholds_path = Path(REFERENCE_DIR) / "official_thresholds.json"
        if thresholds_path.exists():
            locally_available.append({
                "name": "NBRO & Irrigation Dept Reference Thresholds JSON",
                "path": "data/reference/official_thresholds.json",
                "data_type": "official_reference_criteria",
                "freshness": "static_reference",
            })

        missing_datasets = [
            {
                "name": "Copernicus DEM GLO-30 (N06E079, N06E080)",
                "status": "MISSING_LOCAL_FILES",
                "reason": "GeoTIFF tiles not yet downloaded from Copernicus Data Space Ecosystem.",
            },
            {
                "name": "Historical Rainfall Archives (CHIRPS / GPM IMERG / ERA5)",
                "status": "MISSING_LOCAL_FILES",
                "reason": "No local files found in data/historical/.",
            },
            {
                "name": "Official Historical Disaster Records (DMC DesInventar / NBRO / Irrigation Dept)",
                "status": "MISSING_LOCAL_FILES",
                "reason": "No local files found in data/historical/.",
            },
            {
                "name": "SoilGrids 250m / GSMB Geology / ESA WorldCover 10m",
                "status": "MISSING_LOCAL_FILES",
                "reason": "Not yet ingested locally.",
            },
        ]

        catalog_sources = [d.to_dict() for d in global_catalog.list_datasets()]

        return {
            "generated_at": now_iso,
            "geographic_coverage": {
                "study_area": "Selected areas of Kalu Ganga Basin (Ratnapura & Kalutara)",
                "approximate_bbox_wgs84": {
                    "min_lon": KALU_GANGA_BBOX.min_lon,
                    "min_lat": KALU_GANGA_BBOX.min_lat,
                    "max_lon": KALU_GANGA_BBOX.max_lon,
                    "max_lat": KALU_GANGA_BBOX.max_lat,
                },
                "is_verified_watershed": False,
            },
            "locally_available_datasets": locally_available,
            "missing_datasets": missing_datasets,
            "registered_catalog_sources": catalog_sources,
            "limitations": manifest.limitations,
        }

    def get_study_area_geojson(self) -> Dict[str, Any]:
        """Load and validate the Kalu Ganga approximate study-area GeoJSON."""
        geojson_path = Path(GEO_DIR) / "kalu_ganga_basin.geojson"
        report = self.study_area_validator.validate_geojson_file(geojson_path)
        with open(geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        return {
            "geojson": gj,
            "validation_report": report.to_dict(),
        }
