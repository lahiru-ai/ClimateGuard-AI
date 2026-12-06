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

from backend.config import GEO_DIR, KALU_GANGA_BBOX, KEY_MONITORING_STATIONS, REFERENCE_DIR, SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.data_catalog import global_catalog
from backend.src.data.historical_baseline import HistoricalBaselinePipeline
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityValidator
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.gis.river_watershed_service import RiverWatershedService
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.gis.study_area_validator import StudyAreaValidator
from backend.src.gis.terrain_service import TerrainService
from backend.src.models.flood_risk_engine import FloodRiskEngine
from backend.src.models.landslide_risk_engine import LandslideContextInputs, LandslideRiskEngine
from backend.src.models.uncertainty import UncertaintyReporter
from backend.src.services.weather_service import WeatherService
from backend.src.api.schemas import (
    AssessmentInputBase,
    CombinedAssessmentRequest,
    FloodAssessmentRequest,
    LandslideAssessmentRequest,
)


class AssessmentService:
    """Service layer orchestrating flood, landslide, and data-availability workflows."""

    def __init__(
        self,
        weather_service: Optional[WeatherService] = None,
        terrain_service: Optional[TerrainService] = None,
        river_service: Optional[RiverWatershedService] = None,
    ):
        self.validator = DataQualityValidator()
        self.flood_engine = FloodRiskEngine(validator=self.validator)
        self.landslide_engine = LandslideRiskEngine(validator=self.validator)
        self.uncertainty_reporter = UncertaintyReporter()
        self.baseline_pipeline = HistoricalBaselinePipeline(validator=self.validator)
        self.study_area_validator = StudyAreaValidator()
        self.boundary_validator = SriLankaBoundaryValidator()
        self.weather_service = weather_service or WeatherService(validator=self.validator)
        self.terrain_service = terrain_service or TerrainService(study_area_validator=self.study_area_validator)
        self.river_service = river_service or RiverWatershedService(study_area_validator=self.study_area_validator)

    def _to_mm(self, val: Optional[float], unit: str, resolution: str = "hourly") -> Optional[float]:
        if val is None:
            return None
        return self.validator.convert_rainfall_to_mm(val, unit=unit, temporal_resolution=resolution)

    def _build_feature_vector(self, req: AssessmentInputBase) -> FeatureVector:
        """Convert validated API input into a causal FeatureVector with normalized units/timestamps."""
        geo_check = self.boundary_validator.validate(req.latitude, req.longitude)
        if not geo_check.is_valid:
            raise ValueError(
                f"Coordinates ({req.latitude}, {req.longitude}) are outside supported Sri Lanka land territory: {geo_check.reason}"
            )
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
        # Server enforces unverified river geometry and unvalidated hydrology flags (no client override allowed)
        result = self.flood_engine.assess(
            fv,
            district=req.district,
            is_verified_river_geometry=False,
            is_hydrology_validated=False,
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
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
            "input_basis_note": self._input_basis_note(req),
            "disclaimer": result.disclaimer,
            "_raw_assessment": result,
        }

    def assess_landslide(self, req: LandslideAssessmentRequest) -> Dict[str, Any]:
        """Execute landslide risk assessment and attach structured uncertainty report."""
        fv = self._build_feature_vector(req)
        now_dt = datetime.now(COLOMBO_TZ)
        # Server enforces unverified soil/geology/land-cover and unvalidated hydrology flags
        ctx = LandslideContextInputs(
            soil_moisture_pct=req.soil_moisture_pct,
            is_verified_soil_geology=False,
            is_verified_land_cover=False,
        )
        result = self.landslide_engine.assess(
            fv,
            context=ctx,
            district=req.district,
            is_hydrology_validated=False,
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
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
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

    def _resolve_automatic_features(
        self,
        station_id: str,
        reference_time: Optional[datetime] = None,
    ):
        if station_id not in KEY_MONITORING_STATIONS:
            raise ValueError(f"Unknown station_id '{station_id}'.")
        station = KEY_MONITORING_STATIONS[station_id]
        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        fv, meta = self.weather_service.build_station_features(station_id, reference_time=now_dt)
        terrain = self.terrain_service.get_station_terrain(station_id)
        river = self.river_service.get_station_river_context(station_id)

        if fv is None or meta.get("is_synthetic", False):
            fv = FeatureVector(
                station_id=station_id,
                latitude=station.latitude,
                longitude=station.longitude,
                observation_time=now_dt.isoformat(),
                provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
            )
            basis_note = (
                f"No validated Open-Meteo weather data available for {station.name_en} ({station_id}); "
                "returning Insufficient Data without fabricating rainfall."
            )
        else:
            basis_note = (
                f"Automated assessment using validated Open-Meteo NWP model-estimated weather data "
                f"for {station.name_en} ({station_id}) [freshness: {meta['data_freshness']}]."
            )
            if terrain.get("dem_available") and not terrain.get("is_synthetic", False):
                fv.elevation_m = terrain.get("elevation_m")
                fv.slope_degrees = terrain.get("slope_degrees")
                fv.aspect_degrees = terrain.get("aspect_degrees")
                if terrain.get("hydrologically_conditioned", False):
                    fv.flow_accumulation_cells = terrain.get("flow_accumulation_cells")
                    fv.twi = terrain.get("twi")
                fv.provenance_by_feature["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value

        terrain_meta = {
            "dem_available": bool(terrain.get("dem_available", False)),
            "dem_source": terrain.get("dem_source"),
            "resolution": terrain.get("resolution"),
            "hydrologically_conditioned": bool(terrain.get("hydrologically_conditioned", False)),
            "hydrology_validated": bool(terrain.get("hydrology_validated", False)),
            "source_dataset_status": terrain.get("source_dataset_status", "UNAVAILABLE"),
            "hydrological_derivatives_status": terrain.get("hydrological_derivatives_status", "UNAVAILABLE"),
            "research_suitability_status": terrain.get("research_suitability_status", "RESEARCH_PROTOTYPE_NOT_VALIDATED"),
            "terrain_data_quality": terrain.get("terrain_data_quality", "UNAVAILABLE"),
            "processing_timestamp": terrain.get("processing_timestamp"),
            "missing_reasons": terrain.get("missing_reasons", []),
        }
        river_meta = {
            "river_network_available": bool(river.get("river_network_available", False)),
            "verified_river_available": bool(river.get("verified_river_available", False)),
            "candidate_river_available": bool(river.get("candidate_river_available", False)),
            "is_verified_river_geometry": bool(river.get("is_verified_river_geometry", False)),
            "river_data_source": river.get("river_data_source"),
            "river_provenance": river.get("river_provenance", "unavailable"),
            "source_resolution": river.get("source_resolution"),
            "watershed_boundary_verified": bool(river.get("watershed_boundary_verified", False)),
            "nearest_river_distance_m": river.get("nearest_river_distance_m"),
            "nearest_river_distance_km": river.get("nearest_river_distance_km"),
            "nearest_river_id": river.get("nearest_river_id"),
            "nearest_river_name": river.get("nearest_river_name"),
            "projected_crs": river.get("projected_crs", "EPSG:32644"),
            "processing_status": river.get("processing_status", "UNAVAILABLE"),
        }
        return station, now_dt, fv, meta, terrain_meta, river_meta, basis_note

    def assess_flood_automatic(
        self,
        station_id: str = "KG-RAT",
        district: Optional[str] = None,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Run flood risk assessment from the latest validated Open-Meteo weather data."""
        station, now_dt, fv, meta, terrain_meta, river_meta, basis_note = self._resolve_automatic_features(
            station_id, reference_time=reference_time
        )
        result = self.flood_engine.assess(
            fv,
            district=district or station.district,
            is_verified_river_geometry=False,
            is_hydrology_validated=bool(terrain_meta.get("hydrology_validated", False)),
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_flood_assessment(result)
        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "reference_location": {
                "station_id": station.id,
                "name": station.name_en,
                "district": station.district,
                "latitude": station.latitude,
                "longitude": station.longitude,
                "is_verified_physical_gauge": False,
            },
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
            "data_source": meta["data_source"],
            "data_freshness": meta["data_freshness"] if not meta["data_available"] else result.data_freshness,
            "is_synthetic": bool(meta.get("is_synthetic", False)),
            "model_calibration_status": "UNVALIDATED_PROVISIONAL_WEIGHTS",
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
            "terrain_metadata": terrain_meta,
            "river_metadata": river_meta,
            "input_basis_note": basis_note,
            "disclaimer": result.disclaimer,
            "_raw_assessment": result,
        }

    def assess_landslide_automatic(
        self,
        station_id: str = "KG-RAT",
        district: Optional[str] = None,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Run landslide risk assessment from the latest validated Open-Meteo rainfall and soil moisture."""
        station, now_dt, fv, meta, terrain_meta, river_meta, basis_note = self._resolve_automatic_features(
            station_id, reference_time=reference_time
        )
        ctx = LandslideContextInputs(
            soil_moisture_pct=meta.get("soil_moisture_0_to_7cm_pct"),
            is_verified_soil_geology=False,
            is_verified_land_cover=False,
        )
        result = self.landslide_engine.assess(
            fv,
            context=ctx,
            district=district or station.district,
            is_hydrology_validated=bool(terrain_meta.get("hydrology_validated", False)),
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_landslide_assessment(result)
        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "reference_location": {
                "station_id": station.id,
                "name": station.name_en,
                "district": station.district,
                "latitude": station.latitude,
                "longitude": station.longitude,
                "is_verified_physical_gauge": False,
            },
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
            "data_source": meta["data_source"],
            "data_freshness": meta["data_freshness"] if not meta["data_available"] else result.data_freshness,
            "is_synthetic": bool(meta.get("is_synthetic", False)),
            "model_calibration_status": "UNVALIDATED_PROVISIONAL_WEIGHTS",
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
            "terrain_metadata": terrain_meta,
            "river_metadata": river_meta,
            "input_basis_note": basis_note,
            "disclaimer": result.disclaimer,
            "_raw_assessment": result,
        }

    def assess_combined_automatic(
        self,
        station_id: str = "KG-RAT",
        district: Optional[str] = None,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Run independent flood and landslide automatic assessments from validated weather data."""
        flood_out = self.assess_flood_automatic(
            station_id=station_id, district=district, reference_time=reference_time
        )
        landslide_out = self.assess_landslide_automatic(
            station_id=station_id, district=district, reference_time=reference_time
        )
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

        missing_datasets = []
        terrain_sum = self.terrain_service.get_terrain_summary()
        if terrain_sum.get("dem_available"):
            locally_available.append({
                "name": "Copernicus DEM GLO-30 (Clipped Kalu Ganga AOI)",
                "path": "data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif",
                "data_type": "source_verified_dem_unvalidated_hydrology",
                "freshness": terrain_sum.get("processing_timestamp", "static"),
            })
        else:
            missing_datasets.append({
                "name": "Copernicus DEM GLO-30 (N06E079, N06E080)",
                "status": "MISSING_LOCAL_FILES",
                "reason": "GeoTIFF tiles not yet downloaded from Copernicus Data Space Ecosystem.",
            })

        rivers_candidate_path = Path(GEO_DIR) / "rivers" / "kalu_ganga_hydrorivers_candidate.geojson"
        if rivers_candidate_path.exists():
            locally_available.append({
                "name": "HydroSHEDS HydroRIVERS v1.0 (Kalu Ganga Candidate MAIN_RIV=41407423)",
                "path": "data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson",
                "data_type": "hydrosheds_candidate_unverified",
                "is_verified_river_geometry": False,
                "freshness": "static_candidate",
            })

        watershed_candidate_path = Path(GEO_DIR) / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"
        if watershed_candidate_path.exists():
            locally_available.append({
                "name": "HydroSHEDS HydroBASINS v1.c Level 08 (Kalu Ganga Candidate MAIN_BAS=4080049010)",
                "path": "data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson",
                "data_type": "hydrosheds_candidate_unverified",
                "is_verified_watershed": False,
                "freshness": "static_candidate",
            })

        missing_datasets.extend([
            {
                "name": "In-Situ Rain & River-Stage Gauge Time-Series (Met Dept / Irrigation Dept)",
                "status": "MISSING_LOCAL_FILES",
                "reason": "Only static threshold criteria exist; zero physical sensor time-series are ingested.",
            },
            {
                "name": "Historical Rainfall Archives (CHIRPS v3 / GPM IMERG / ERA5)",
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
            {
                "name": "Verified Government River Network & Official Watershed Polygons",
                "status": "MISSING_LOCAL_FILES",
                "reason": "Only ~500m unverified HydroSHEDS candidates exist locally.",
            },
        ])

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
