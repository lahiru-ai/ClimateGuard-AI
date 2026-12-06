"""
ClimateGuard AI - API v1 Route Definitions (Day 7)
Thin HTTP layer delegating all assessment and inventory logic to AssessmentService.
"""

import asyncio
from datetime import datetime
import os
import time
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Request

from backend.src.gis.national_gis_service import national_gis_service

from backend.config import SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.services.assessment_service import AssessmentService
from backend.src.services.risk_map_service import RiskMapService
from backend.src.services.warning_service import OFFICIAL_WARNING_SOURCES, WarningService
from backend.src.api.config import load_api_settings
from backend.src.api.v1.weather_routes import weather_service
from backend.src.api.schemas import (
    AutomaticAssessmentRequest,
    AutomaticCombinedAssessmentResponse,
    AutomaticFloodAssessmentResponse,
    AutomaticLandslideAssessmentResponse,
    CombinedAssessmentRequest,
    CombinedAssessmentResponse,
    DataAvailabilityResponse,
    ErrorResponse,
    FloodAssessmentRequest,
    FloodAssessmentResponse,
    HealthResponse,
    LandslideAssessmentRequest,
    LandslideAssessmentResponse,
    ProjectInfoResponse,
    RiskMapPointRequest,
    RiskMapPointResponse,
    RiverNetworkResponse,
    StudyAreaResponse,
    TerrainStationResponse,
    TerrainSummaryResponse,
    WarningSourcesResponse,
    WarningsListResponse,
    WarningsSummaryResponse,
    WatershedStatusResponse,
)

router = APIRouter(prefix="/api/v1", tags=["ClimateGuard AI v1"])
_service = AssessmentService(weather_service=weather_service)
_risk_map_service = RiskMapService(
    weather_service=weather_service,
    terrain_service=_service.terrain_service,
    river_service=_service.river_service,
)
_warning_service = WarningService()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service Health Check",
    description="Returns API operational status without fabricating external data-service health.",
)
async def get_health(request: Request) -> HealthResponse:
    settings = load_api_settings()
    started_at = getattr(request.app.state, "started_at_monotonic", None)
    uptime = round(max(0.0, time.monotonic() - started_at), 2) if started_at is not None else None
    scheduler = getattr(request.app.state, "weather_scheduler", None)
    scheduler_task = getattr(scheduler, "_task", None) if scheduler is not None else None
    scheduler_active = bool(scheduler_task is not None and not scheduler_task.done())
    db_ok = await asyncio.to_thread(weather_service.repository.ping)

    return HealthResponse(
        application_name=settings.app_name,
        application_version=settings.app_version,
        api_status="ok" if db_ok else "degraded",
        environment=settings.environment,
        timestamp=datetime.now(COLOMBO_TZ).isoformat(),
        operational=True,
        external_services_checked=False,
        note="Internal API process is operational. External weather/DEM services are not probed by /health.",
        pid=os.getpid(),
        uptime_seconds=uptime,
        database_reachable=db_ok,
        scheduler_active=scheduler_active,
    )


@router.get(
    "/info",
    response_model=ProjectInfoResponse,
    summary="Project Metadata & Disclaimer",
    description="Returns project scope, study area, supported hazards, prototype status, and official warning disclaimer.",
)
async def get_project_info() -> ProjectInfoResponse:
    return ProjectInfoResponse(
        project_name="ClimateGuard AI",
        description=(
            "Explainable, confidence-aware disaster risk intelligence research prototype "
            "for Sri Lanka, initially focused on selected areas of the Kalu Ganga basin."
        ),
        study_area="Selected areas of the Kalu Ganga Basin (Ratnapura & Kalutara Districts, Sri Lanka; approximate AOI)",
        supported_hazards=["flood", "landslide"],
        prototype_status="research_and_demonstration_prototype_unvalidated",
        official_warning_disclaimer=SYSTEM_DISCLAIMER_NOTICE["en"],
    )


@router.post(
    "/assessments/flood",
    response_model=FloodAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Flood Risk Assessment",
    description="Evaluates flood-risk indicators, evidence quality, and uncertainty using FloodRiskEngine.",
)
def assess_flood(payload: FloodAssessmentRequest) -> FloodAssessmentResponse:
    result = _service.assess_flood(payload)
    result.pop("_raw_assessment", None)
    return FloodAssessmentResponse(**result)


@router.post(
    "/assessments/landslide",
    response_model=LandslideAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Landslide Risk Assessment",
    description="Evaluates landslide-risk indicators, NBRO informational reference checks, and uncertainty.",
)
def assess_landslide(payload: LandslideAssessmentRequest) -> LandslideAssessmentResponse:
    result = _service.assess_landslide(payload)
    result.pop("_raw_assessment", None)
    return LandslideAssessmentResponse(**result)


@router.post(
    "/assessments/combined",
    response_model=CombinedAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Independent Flood & Landslide Assessments",
    description="Runs flood and landslide assessments independently without merging or averaging scores.",
)
def assess_combined(payload: CombinedAssessmentRequest) -> CombinedAssessmentResponse:
    result = _service.assess_combined(payload)
    return CombinedAssessmentResponse(**result)


@router.post(
    "/assessments/flood/automatic",
    response_model=AutomaticFloodAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Automatic Flood Risk Assessment",
    description="Evaluates flood risk using the latest validated Open-Meteo weather data stored in the backend.",
)
def assess_flood_automatic(
    payload: Optional[AutomaticAssessmentRequest] = None,
) -> AutomaticFloodAssessmentResponse:
    req = payload or AutomaticAssessmentRequest()
    result = _service.assess_flood_automatic(station_id=req.station_id, district=req.district)
    result.pop("_raw_assessment", None)
    return AutomaticFloodAssessmentResponse(**result)


@router.post(
    "/assessments/landslide/automatic",
    response_model=AutomaticLandslideAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Automatic Landslide Risk Assessment",
    description="Evaluates landslide risk using the latest validated Open-Meteo rainfall and soil moisture data.",
)
def assess_landslide_automatic(
    payload: Optional[AutomaticAssessmentRequest] = None,
) -> AutomaticLandslideAssessmentResponse:
    req = payload or AutomaticAssessmentRequest()
    result = _service.assess_landslide_automatic(station_id=req.station_id, district=req.district)
    result.pop("_raw_assessment", None)
    return AutomaticLandslideAssessmentResponse(**result)


@router.post(
    "/assessments/combined/automatic",
    response_model=AutomaticCombinedAssessmentResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Automatic Combined Flood & Landslide Assessment",
    description="Runs independent flood and landslide assessments using the latest validated Open-Meteo weather data.",
)
def assess_combined_automatic(
    payload: Optional[AutomaticAssessmentRequest] = None,
) -> AutomaticCombinedAssessmentResponse:
    req = payload or AutomaticAssessmentRequest()
    result = _service.assess_combined_automatic(station_id=req.station_id, district=req.district)
    return AutomaticCombinedAssessmentResponse(**result)


@router.post(
    "/assessments/risk-map/point",
    response_model=RiskMapPointResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Run Time-Aware Weather-Integrated Risk Map Point Assessment",
    description=(
        "Evaluates flood and landslide risk independently for a selected Sri Lanka coordinate "
        "using live Open-Meteo NWP past/current and forecast windows, local Copernicus DEM GLO-30 terrain, "
        "and HydroRIVERS proximity (or explicit synthetic test inputs)."
    ),
)
async def assess_risk_map_point(payload: RiskMapPointRequest) -> RiskMapPointResponse:
    try:
        result = await _risk_map_service.assess_point(
            latitude=payload.latitude,
            longitude=payload.longitude,
            mode=payload.mode,
            rain_1h=payload.rain_1h,
            rain_3h=payload.rain_3h,
            rain_24h=payload.rain_24h,
            rain_72h=payload.rain_72h,
            api_7d=payload.api_7d,
            soil_moisture_pct=payload.soil_moisture_pct,
            previous_input_signature=payload.previous_input_signature,
        )
        return RiskMapPointResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/data/availability",
    response_model=DataAvailabilityResponse,
    summary="Dataset Availability & Provenance Inventory",
    description="Returns an honest summary of locally available vs. missing datasets and provenance.",
)
def get_data_availability() -> DataAvailabilityResponse:
    return DataAvailabilityResponse(**_service.get_data_availability())


@router.get(
    "/gis/study-area",
    response_model=StudyAreaResponse,
    summary="Study-Area GeoJSON & Validation Report",
    description="Returns the approximate Kalu Ganga study-area GeoJSON and its geometry/provenance validation report.",
)
def get_study_area() -> StudyAreaResponse:
    return StudyAreaResponse(**_service.get_study_area_geojson())


@router.get(
    "/gis/terrain",
    response_model=TerrainSummaryResponse,
    summary="DEM & Terrain Intelligence Summary",
    description="Returns DEM availability, resolution, derivatives status, and per-station terrain attributes.",
)
def get_terrain_summary() -> TerrainSummaryResponse:
    return TerrainSummaryResponse(**_service.terrain_service.get_terrain_summary())


@router.get(
    "/gis/terrain/{station_id}",
    response_model=TerrainStationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Station DEM Terrain Attributes",
    description="Returns DEM-derived elevation, slope, aspect, flow accumulation, and TWI for a reference station.",
)
def get_station_terrain(station_id: str) -> TerrainStationResponse:
    try:
        return TerrainStationResponse(**_service.terrain_service.get_station_terrain(station_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/gis/rivers",
    response_model=RiverNetworkResponse,
    summary="River Network & Projected Proximity",
    description="Returns river network availability, provenance, EPSG:32644 station proximity, and GeoJSON when genuine geometry exists.",
)
def get_river_network() -> RiverNetworkResponse:
    return RiverNetworkResponse(**_service.river_service.get_river_network_summary())


@router.get(
    "/gis/watershed",
    response_model=WatershedStatusResponse,
    summary="Watershed Boundary Verification Status",
    description="Returns authoritative watershed boundary status, explicitly distinguishing approximate AOI from verified boundaries.",
)
def get_watershed_status() -> WatershedStatusResponse:
    return WatershedStatusResponse(**_service.river_service.get_watershed_status())


@router.get(
    "/gis/coverage-registry",
    summary="National Geographic Coverage Registry",
    description="Returns dataset coverage registry distinguishing national, regional, Kalu Ganga-only, partial, and unavailable datasets.",
)
def get_coverage_registry() -> dict:
    return national_gis_service.get_coverage_registry()


@router.get(
    "/gis/national-boundary",
    summary="Sri Lanka National Boundary (ADM0)",
    description="Returns simplified Sri Lanka ADM0 national boundary and default national map viewport.",
)
def get_national_boundary() -> dict:
    return national_gis_service.get_national_boundary()


@router.get(
    "/gis/districts",
    responses={404: {"model": ErrorResponse}},
    summary="Sri Lanka Administrative Districts (ADM2)",
    description="Returns all 25 Sri Lankan districts (or a filtered district) with explicit coverage flags; administrative boundaries are not watersheds.",
)
def get_districts(
    district: str | None = Query(default=None, description="Optional district name or ADM2 pcode"),
) -> dict:
    try:
        return national_gis_service.get_districts(district=district)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/gis/basins",
    responses={404: {"model": ErrorResponse}},
    summary="Available River Basins & Watersheds",
    description="Returns locally available river basins (currently Kalu Ganga candidate only) without fabricating national basins.",
)
def get_basins(
    basin_id: str | None = Query(default=None, description="Optional basin ID"),
) -> dict:
    try:
        return national_gis_service.get_basins(basin_id=basin_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/warnings/summary",
    response_model=WarningsSummaryResponse,
    summary="Official Warnings Summary",
    description="Returns counts of active, expired, withdrawn, and unknown official bulletins.",
)
def get_warnings_summary() -> WarningsSummaryResponse:
    records = _warning_service.load_verified_records()
    return WarningsSummaryResponse(**_warning_service.summarize(records))


@router.get(
    "/warnings/sources",
    response_model=WarningSourcesResponse,
    summary="Official Sri Lankan Warning Authorities",
    description="Returns verified portal URLs, archive links, formats, and emergency contacts.",
)
def get_warning_sources() -> WarningSourcesResponse:
    return WarningSourcesResponse(
        sources=[s.to_dict() for s in OFFICIAL_WARNING_SOURCES],
        emergency_hotline="117 (Sri Lanka DMC)",
    )


@router.get(
    "/warnings",
    response_model=WarningsListResponse,
    summary="List Official Disaster Warnings",
    description="Lists verified official government bulletins with optional filters. Returns empty list when none are stored.",
)
def list_warnings(
    hazard_type: Optional[str] = Query(default=None),
    issuing_authority: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    river_basin: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    issue_date: Optional[str] = Query(default=None),
) -> WarningsListResponse:
    records = _warning_service.load_verified_records()
    filtered = _warning_service.filter_warnings(
        records,
        hazard_type=hazard_type,
        issuing_authority=issuing_authority,
        district=district,
        river_basin=river_basin,
        status=status,
        issue_date=issue_date,
    )
    return WarningsListResponse(
        warnings=[r.to_dict() for r in filtered],
        total_returned=len(filtered),
        sources=[s.to_dict() for s in OFFICIAL_WARNING_SOURCES],
        disclaimer=SYSTEM_DISCLAIMER_NOTICE["en"],
    )


@router.get(
    "/warnings/{warning_id}",
    summary="Get Official Warning Detail",
    description="Returns a single official warning bulletin by warning_id.",
)
def get_warning_detail(warning_id: str) -> dict:
    records = _warning_service.load_verified_records()
    for r in records:
        if r.warning_id == warning_id:
            return r.to_dict()
    raise HTTPException(status_code=404, detail=f"Official warning '{warning_id}' not found.")
