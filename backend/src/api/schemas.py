"""
ClimateGuard AI - Pydantic Request & Response Schemas (Day 7)
Enforces strict coordinate, timestamp, unit, and numeric-bound validation,
and prevents clients from injecting file paths, URLs, or fake verification flags.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


ALLOWED_RAINFALL_UNITS = {"mm", "cm", "m", "inch", "in"}
ALLOWED_RAINFALL_PROVENANCE = Literal[
    "observed",
    "satellite_estimated",
    "model_estimated",
    "synthetic_test_data",
]


class AssessmentInputBase(BaseModel):
    """Validated environmental observation context for flood/landslide assessment."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "station_id": "KG-RAT",
                "latitude": 6.6828,
                "longitude": 80.4034,
                "observation_time": "2026-11-25T18:00:00+05:30",
                "rain_1h": 12.5,
                "rain_3h": 28.0,
                "rain_24h": 85.0,
                "rain_72h": 140.0,
                "api_7d": 95.0,
                "rainfall_unit": "mm",
                "provenance_label": "synthetic_test_data",
                "district": "Ratnapura",
            }
        },
    )

    station_id: str = Field(..., min_length=1, max_length=64, description="Reference station or location ID.")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="WGS84 latitude in degrees.")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="WGS84 longitude in degrees.")
    observation_time: str = Field(..., min_length=10, max_length=64, description="ISO-8601 observation timestamp.")

    rain_1h: Optional[float] = Field(default=None, ge=0.0, le=400.0, description="1-hour rainfall.")
    rain_3h: Optional[float] = Field(default=None, ge=0.0, le=800.0, description="3-hour rolling rainfall.")
    rain_24h: Optional[float] = Field(default=None, ge=0.0, le=1500.0, description="24-hour rolling rainfall.")
    rain_72h: Optional[float] = Field(default=None, ge=0.0, le=3000.0, description="72-hour rolling rainfall.")
    api_7d: Optional[float] = Field(default=None, ge=0.0, le=3000.0, description="7-day Antecedent Precipitation Index.")
    rainfall_unit: str = Field(default="mm", description="Unit of supplied rainfall values (mm, cm, m, inch, in).")
    provenance_label: ALLOWED_RAINFALL_PROVENANCE = Field(
        default="model_estimated",
        description="Origin classification of supplied rainfall values.",
    )
    district: Optional[str] = Field(default=None, max_length=64, description="Optional Sri Lankan district name.")

    # Optional terrain/wetness inputs (accepted as unverified client inputs unless server-verified)
    elevation_m: Optional[float] = Field(default=None, ge=-50.0, le=3000.0)
    slope_degrees: Optional[float] = Field(default=None, ge=0.0, le=90.0)
    aspect_degrees: Optional[float] = Field(default=None, ge=-1.0, le=360.0)
    flow_accumulation_cells: Optional[float] = Field(default=None, gt=0.0)
    twi: Optional[float] = Field(default=None, ge=0.0, le=30.0)

    @field_validator("rainfall_unit")
    @classmethod
    def validate_unit(cls, v: str) -> str:
        norm = v.strip().lower()
        if norm not in ALLOWED_RAINFALL_UNITS:
            raise ValueError(f"Unsupported rainfall_unit '{v}'. Allowed: {sorted(ALLOWED_RAINFALL_UNITS)}")
        return norm


class FloodAssessmentRequest(AssessmentInputBase):
    """Request payload for flood risk assessment."""


class LandslideAssessmentRequest(AssessmentInputBase):
    """Request payload for landslide risk assessment."""
    soil_moisture_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class CombinedAssessmentRequest(LandslideAssessmentRequest):
    """Request payload for independent flood + landslide assessment."""


class HealthResponse(BaseModel):
    """API health status (does not fabricate external service health)."""
    application_name: str
    application_version: str
    api_status: str
    environment: str
    timestamp: str
    operational: bool
    external_services_checked: bool = False
    note: str


class ProjectInfoResponse(BaseModel):
    """Project metadata, supported hazards, and official warning disclaimer."""
    project_name: str
    description: str
    study_area: str
    supported_hazards: List[str]
    prototype_status: str
    official_warning_disclaimer: str


class FloodAssessmentResponse(BaseModel):
    """Structured flood risk assessment API response."""
    assessment_id: str
    assessment_timestamp: str
    station_id: str
    risk_category: str
    is_official_warning: Literal[False] = False
    provisional_composite_index: Optional[float]
    indicators: Dict[str, Any]
    available_features: List[str]
    missing_features: List[str]
    evidence_quality: str
    evidence_quality_reason: str
    uncertainty_report: Dict[str, Any]
    data_provenance: Dict[str, str]
    data_freshness: str
    input_basis_note: str
    disclaimer: str


class LandslideAssessmentResponse(BaseModel):
    """Structured landslide risk assessment API response."""
    assessment_id: str
    assessment_timestamp: str
    station_id: str
    risk_category: str
    is_official_warning: Literal[False] = False
    provisional_composite_index: Optional[float]
    nbro_reference_check: Dict[str, Any]
    indicators: Dict[str, Any]
    available_features: List[str]
    missing_features: List[str]
    evidence_quality: str
    evidence_quality_reason: str
    uncertainty_report: Dict[str, Any]
    data_provenance: Dict[str, str]
    data_freshness: str
    input_basis_note: str
    disclaimer: str


class CombinedAssessmentResponse(BaseModel):
    """Independent flood and landslide assessments without merging or averaging scores."""
    assessment_id: str
    assessment_timestamp: str
    flood_assessment: FloodAssessmentResponse
    landslide_assessment: LandslideAssessmentResponse
    cross_engine_consistency: Dict[str, Any]
    disclaimer: str


class DataAvailabilityResponse(BaseModel):
    """Honest summary of locally available vs missing datasets and provenance."""
    generated_at: str
    geographic_coverage: Dict[str, Any]
    locally_available_datasets: List[Dict[str, Any]]
    missing_datasets: List[Dict[str, Any]]
    registered_catalog_sources: List[Dict[str, Any]]
    limitations: List[str]


class StudyAreaResponse(BaseModel):
    """Validated study-area GeoJSON and provenance report."""
    geojson: Dict[str, Any]
    validation_report: Dict[str, Any]


class WarningsListResponse(BaseModel):
    """Official warnings listing response (returns empty list when no verified records exist)."""
    warnings: List[Dict[str, Any]]
    total_returned: int
    sources: List[Dict[str, Any]]
    disclaimer: str


class WarningsSummaryResponse(BaseModel):
    """Summary of official warning counts and emergency hotline."""
    total_records: int
    status_counts: Dict[str, int]
    kalu_ganga_relevant_count: int
    latest_retrieval_timestamp: Optional[str]
    emergency_hotline: str
    official_sources_count: int
    note: str


class WarningSourcesResponse(BaseModel):
    """Official Sri Lankan disaster warning authority directory."""
    sources: List[Dict[str, Any]]
    emergency_hotline: str


class ErrorResponse(BaseModel):
    """Safe client-facing error response without internal stack traces."""
    error: str
    detail: Any
    timestamp: str
