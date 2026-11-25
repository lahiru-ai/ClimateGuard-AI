"""
ClimateGuard AI - API v1 Route Definitions (Day 7)
Thin HTTP layer delegating all assessment and inventory logic to AssessmentService.
"""

from datetime import datetime
from fastapi import APIRouter

from backend.config import SYSTEM_DISCLAIMER_NOTICE
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.services.assessment_service import AssessmentService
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
)

router = APIRouter(prefix="/api/v1", tags=["ClimateGuard AI v1"])
_service = AssessmentService()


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
