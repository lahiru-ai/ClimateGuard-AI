"""
ClimateGuard AI - API v1 Route Definitions (Day 7)
Thin HTTP layer delegating all assessment and inventory logic to AssessmentService.
"""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from backend.config import SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.services.assessment_service import AssessmentService
from backend.src.services.warning_service import OFFICIAL_WARNING_SOURCES, WarningService
from backend.src.api.config import load_api_settings
from backend.src.api.schemas import (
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
    StudyAreaResponse,
    WarningSourcesResponse,
    WarningsListResponse,
    WarningsSummaryResponse,
)

router = APIRouter(prefix="/api/v1", tags=["ClimateGuard AI v1"])
_service = AssessmentService()
_warning_service = WarningService()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service Health Check",
    description="Returns API operational status without fabricating external data-service health.",
)
async def get_health() -> HealthResponse:
    settings = load_api_settings()
    return HealthResponse(
        application_name=settings.app_name,
        application_version=settings.app_version,
        api_status="ok",
        environment=settings.environment,
        timestamp=datetime.now(COLOMBO_TZ).isoformat(),
        operational=True,
        external_services_checked=False,
        note="Internal API process is operational. External weather/DEM services are not probed by /health.",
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
async def assess_flood(payload: FloodAssessmentRequest) -> FloodAssessmentResponse:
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
async def assess_landslide(payload: LandslideAssessmentRequest) -> LandslideAssessmentResponse:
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
async def assess_combined(payload: CombinedAssessmentRequest) -> CombinedAssessmentResponse:
    result = _service.assess_combined(payload)
    return CombinedAssessmentResponse(**result)


@router.get(
    "/data/availability",
    response_model=DataAvailabilityResponse,
    summary="Dataset Availability & Provenance Inventory",
    description="Returns an honest summary of locally available vs. missing datasets and provenance.",
)
async def get_data_availability() -> DataAvailabilityResponse:
    return DataAvailabilityResponse(**_service.get_data_availability())


@router.get(
    "/gis/study-area",
    response_model=StudyAreaResponse,
    summary="Study-Area GeoJSON & Validation Report",
    description="Returns the approximate Kalu Ganga study-area GeoJSON and its geometry/provenance validation report.",
)
async def get_study_area() -> StudyAreaResponse:
    return StudyAreaResponse(**_service.get_study_area_geojson())


@router.get(
    "/warnings/summary",
    response_model=WarningsSummaryResponse,
    summary="Official Warnings Summary",
    description="Returns counts of active, expired, withdrawn, and unknown official bulletins.",
)
async def get_warnings_summary() -> WarningsSummaryResponse:
    records = _warning_service.load_verified_records()
    return WarningsSummaryResponse(**_warning_service.summarize(records))


@router.get(
    "/warnings/sources",
    response_model=WarningSourcesResponse,
    summary="Official Sri Lankan Warning Authorities",
    description="Returns verified portal URLs, archive links, formats, and emergency contacts.",
)
async def get_warning_sources() -> WarningSourcesResponse:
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
async def list_warnings(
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
async def get_warning_detail(warning_id: str) -> dict:
    records = _warning_service.load_verified_records()
    for r in records:
        if r.warning_id == warning_id:
            return r.to_dict()
    raise HTTPException(status_code=404, detail=f"Official warning '{warning_id}' not found.")
