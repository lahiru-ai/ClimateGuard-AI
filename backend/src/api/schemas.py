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
    pid: Optional[int] = None
    uptime_seconds: Optional[float] = None
    database_reachable: Optional[bool] = None
    scheduler_active: Optional[bool] = None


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
    excluded_unvalidated_indicators: List[str] = Field(default_factory=list)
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
    excluded_unvalidated_indicators: List[str] = Field(default_factory=list)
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


class AutomaticAssessmentRequest(BaseModel):
    """Request payload for automatic risk assessment using collected weather data."""
    model_config = ConfigDict(extra="forbid")
    station_id: str = Field(default="KG-RAT", min_length=1, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)


class ReferenceLocationInfo(BaseModel):
    station_id: str
    name: str
    district: str
    latitude: float
    longitude: float
    is_verified_physical_gauge: Literal[False] = False


class AutomaticFloodAssessmentResponse(FloodAssessmentResponse):
    """Flood risk assessment driven by automated Open-Meteo collection."""
    reference_location: ReferenceLocationInfo
    data_source: str
    is_synthetic: bool
    model_calibration_status: str
    terrain_metadata: Optional[Dict[str, Any]] = None
    river_metadata: Optional[Dict[str, Any]] = None


class AutomaticLandslideAssessmentResponse(LandslideAssessmentResponse):
    """Landslide risk assessment driven by automated Open-Meteo collection."""
    reference_location: ReferenceLocationInfo
    data_source: str
    is_synthetic: bool
    model_calibration_status: str
    terrain_metadata: Optional[Dict[str, Any]] = None
    river_metadata: Optional[Dict[str, Any]] = None


class AutomaticCombinedAssessmentResponse(BaseModel):
    """Independent automatic flood + landslide assessments."""
    assessment_id: str
    assessment_timestamp: str
    flood_assessment: AutomaticFloodAssessmentResponse
    landslide_assessment: AutomaticLandslideAssessmentResponse
    cross_engine_consistency: Dict[str, Any]
    disclaimer: str


class RiskMapPointRequest(BaseModel):
    """Request payload for time-aware, weather-integrated Risk Map point assessment."""
    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    mode: Literal["live_weather", "synthetic_test"] = "live_weather"
    rain_1h: Optional[float] = Field(default=None, ge=0.0, le=500.0)
    rain_3h: Optional[float] = Field(default=None, ge=0.0, le=1000.0)
    rain_24h: Optional[float] = Field(default=None, ge=0.0, le=2000.0)
    rain_72h: Optional[float] = Field(default=None, ge=0.0, le=4000.0)
    api_7d: Optional[float] = Field(default=None, ge=0.0, le=5000.0)
    soil_moisture_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    previous_input_signature: Optional[str] = Field(default=None, max_length=64)


class RiskMapPointResponse(BaseModel):
    """Response payload for time-aware, weather-integrated Risk Map point assessment."""
    assessment_id: str
    assessment_timestamp: str
    mode: Literal["live_weather", "synthetic_test"]
    location: Dict[str, Any]
    weather_summary: Dict[str, Any]
    terrain_context: Dict[str, Any]
    river_context: Dict[str, Any]
    nearest_station_reference: Dict[str, Any]
    historical_context: Dict[str, Any]
    current_assessment: Dict[str, Any]
    forecast_assessment: Optional[Dict[str, Any]] = None
    input_data_timestamps: Dict[str, Any]
    input_signature: str
    inputs_unchanged: bool
    change_summary: str
    disclaimer: str


class WeatherStationDetailResponse(BaseModel):
    station_id: str
    station_name: str
    district: str
    latitude: float
    longitude: float
    is_verified_physical_gauge: Literal[False] = False
    is_physical_gauge: Literal[False] = False
    location_note: str
    data_available: bool
    data_quality_status: str
    data_freshness: str
    data_age_hours: Optional[float]
    history_hours_count: int
    latest_observation_timestamp: Optional[str]
    latest_collection_timestamp: Optional[str]
    temperature_2m_c: Optional[float]
    rain_1h_mm: Optional[float]
    rain_3h_mm: Optional[float]
    rain_6h_mm: Optional[float]
    rain_24h_mm: Optional[float]
    rain_72h_mm: Optional[float]
    api_7d_mm: Optional[float]
    api_7d_available: bool
    api_7d_status_reason: str
    missing_hours_24h: Optional[int]
    missing_hours_72h: Optional[int]
    soil_moisture_0_to_7cm_pct: Optional[float]
    soil_moisture_7_to_28cm_pct: Optional[float]
    soil_moisture_0_to_1cm: Optional[float]
    soil_moisture_1_to_3cm: Optional[float]
    soil_moisture_3_to_9cm: Optional[float]
    soil_moisture_9_to_27cm: Optional[float]
    soil_moisture_unit_raw: str
    soil_moisture_pct_basis: str
    forecast_next_24h_rain_mm: Optional[float]
    forecast_hours_count: int
    data_tier: str
    data_source: str
    provenance: str
    data_label: str
    is_synthetic: Literal[False] = False
    attribution: str


class WeatherStationsOverviewResponse(BaseModel):
    total_stations: int
    stations_with_data: int
    stations_unavailable: int
    stations: List[WeatherStationDetailResponse]


class WeatherBasinSummaryResponse(BaseModel):
    basin: str
    generated_at: str
    total_stations: int
    stations_with_data: int
    stations_unavailable: int
    basin_avg_temperature_c: Optional[float]
    basin_max_rain_1h_mm: Optional[float]
    basin_max_rain_24h_mm: Optional[float]
    basin_max_forecast_24h_mm: Optional[float]
    data_freshness: str
    data_age_hours: Optional[float]
    last_successful_collection: Optional[str]
    data_source: str
    provenance: str
    attribution: str
    stations: List[WeatherStationDetailResponse]


class WeatherObservationItemResponse(BaseModel):
    station_id: str
    latitude: float
    longitude: float
    observation_timestamp: str
    collection_timestamp: str
    precipitation_mm: Optional[float]
    rain_mm: Optional[float]
    soil_moisture_0_to_1cm: Optional[float]
    soil_moisture_1_to_3cm: Optional[float]
    soil_moisture_3_to_9cm: Optional[float]
    soil_moisture_9_to_27cm: Optional[float]
    temperature_2m_c: Optional[float]
    data_source: str
    provenance: str
    is_synthetic: Literal[False] = False
    validation_status: str
    is_forecast: bool
    data_label: str


class WeatherSeriesResponse(BaseModel):
    station_id: str
    series_type: Literal["historical_past_current", "forecast"]
    count: int
    records: List[WeatherObservationItemResponse]


class WeatherStatusResponse(BaseModel):
    provider: str
    endpoint: str
    data_source: str
    collection_interval_minutes: int
    auto_collection_enabled: bool
    latest_run: Optional[Dict[str, Any]]
    last_successful_collection: Optional[str]
    latest_observation_timestamp: Optional[str]
    data_freshness: str
    data_age_hours: Optional[float]
    source_available: bool
    recent_failures: List[Dict[str, Any]]
    per_station_quality: List[Dict[str, Any]]


class WeatherCollectResponse(BaseModel):
    run_id: str
    started_at: str
    completed_at: Optional[str]
    trigger_type: str
    stations_attempted: int
    stations_succeeded: int
    stations_failed: int
    status: str
    error_summary: Optional[str]


class TerrainStationResponse(BaseModel):
    station_id: str
    station_name: str
    district: str
    latitude: float
    longitude: float
    is_verified_physical_gauge: Literal[False] = False
    dem_available: bool
    dem_source: Optional[str]
    resolution: Optional[str]
    elevation_m: Optional[float]
    slope_degrees: Optional[float]
    aspect_degrees: Optional[float]
    flow_accumulation_available: bool
    flow_accumulation_cells: Optional[float]
    twi_available: bool
    twi: Optional[float]
    hydrologically_conditioned: bool = False
    hydrology_validated: bool = False
    source_dataset_status: str = "UNAVAILABLE"
    raster_processing_status: str = "UNAVAILABLE"
    hydrological_derivatives_status: str = "UNAVAILABLE"
    research_suitability_status: str = "RESEARCH_PROTOTYPE_NOT_VALIDATED"
    terrain_data_quality: str
    is_synthetic: bool
    processing_timestamp: Optional[str]
    missing_reasons: List[str]


class TerrainSummaryResponse(BaseModel):
    dem_available: bool
    dem_source: Optional[str]
    dem_files_found: List[str]
    crs: Optional[str]
    resolution: Optional[str]
    aoi_verified_watershed: bool
    flow_accumulation_available: bool
    twi_available: bool
    hydrologically_conditioned: bool = False
    hydrology_validated: bool = False
    source_dataset_status: str = "UNAVAILABLE"
    raster_processing_status: str = "UNAVAILABLE"
    hydrological_derivatives_status: str = "UNAVAILABLE"
    research_suitability_status: str = "RESEARCH_PROTOTYPE_NOT_VALIDATED"
    terrain_data_quality: str
    processing_timestamp: str
    missing_reasons: List[str]
    product_metadata: Dict[str, Any] = Field(default_factory=dict)
    stations: List[TerrainStationResponse]


class RiverStationProximityResponse(BaseModel):
    station_id: str
    station_name: str
    latitude: float
    longitude: float
    is_verified_physical_gauge: Literal[False] = False
    river_distance_available: bool
    nearest_river_distance_m: Optional[float]
    nearest_river_distance_km: Optional[float]
    nearest_river_id: Optional[str]
    nearest_river_name: Optional[str]
    source_resolution: Optional[str] = None
    verification_status: str = "unavailable"
    projected_crs: str
    missing_reason: Optional[str]


class RiverNetworkResponse(BaseModel):
    river_network_available: bool
    verified_river_available: bool = False
    candidate_river_available: bool = False
    is_verified_river_geometry: bool = False
    river_data_source: Optional[str]
    river_provenance: str
    source_resolution: Optional[str] = None
    is_official_government_data: bool
    watershed_boundary_verified: bool
    candidate_watershed_available: bool = False
    watershed_source: str
    projected_crs: str
    processing_status: str
    processing_timestamp: str
    feature_count: int
    repaired_duplicate_vertices: int
    rejected_geometries: int
    missing_reasons: List[str]
    stations: List[RiverStationProximityResponse]
    geojson: Dict[str, Any]
    candidate_geojson: Dict[str, Any] = Field(default_factory=lambda: {"type": "FeatureCollection", "features": []})
    verified_geojson: Dict[str, Any] = Field(default_factory=lambda: {"type": "FeatureCollection", "features": []})


class WatershedStatusResponse(BaseModel):
    watershed_boundary_verified: bool
    candidate_watershed_available: bool = False
    data_provenance: str = "schematic_placeholder"
    data_source: str
    file_name: str
    crs: str
    area_km2: Optional[float]
    bounding_box_wgs84: List[float]
    is_official_government_data: bool = False
    is_synthetic: bool
    processing_timestamp: str
    missing_reasons: List[str]
    candidate_watershed: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Sri Lanka Weather Explorer & Location Search Schemas (Stage 1)
# ---------------------------------------------------------------------------


class GeocodingLocationResponse(BaseModel):
    id: Optional[int] = None
    name: str
    latitude: float
    longitude: float
    country_code: str
    country: Optional[str] = None
    admin1: Optional[str] = None
    admin2: Optional[str] = None
    admin3: Optional[str] = None
    elevation_m: Optional[float] = None
    population: Optional[int] = None
    feature_code: Optional[str] = None
    timezone: Optional[str] = None
    source: str


class LocationSearchCacheMeta(BaseModel):
    is_cached: bool
    cache_age_seconds: Optional[float] = None


class LocationSearchResponse(BaseModel):
    query: str
    country_code: str
    count: int
    is_ambiguous: bool
    results: List[GeocodingLocationResponse]
    provider: str
    attribution: str
    retrieval_timestamp: str
    cache: LocationSearchCacheMeta


class HourlyWeatherPointResponse(BaseModel):
    timestamp: str
    temperature_c: Optional[float] = None
    apparent_temperature_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    rain_mm: Optional[float] = None
    precipitation_probability_pct: Optional[float] = None
    weather_code: Optional[int] = None
    weather_condition: Optional[str] = None
    wind_speed_kmh: Optional[float] = None
    wind_direction_deg: Optional[float] = None
    wind_gusts_kmh: Optional[float] = None
    cloud_cover_pct: Optional[float] = None
    visibility_m: Optional[float] = None
    uv_index: Optional[float] = None


class WeatherExploreCoordinates(BaseModel):
    latitude: float
    longitude: float


class BoundaryValidationMeta(BaseModel):
    is_valid: bool
    latitude: float
    longitude: float
    validation_method: str
    is_verified_boundary: bool
    reason: str
    limitation: Optional[str] = None


class ResolvedLocationMeta(BaseModel):
    grid_latitude: float
    grid_longitude: float
    model_latitude: Optional[float] = None
    model_longitude: Optional[float] = None
    elevation_m: Optional[float] = None
    country_code: str
    boundary_validation: BoundaryValidationMeta


class WeatherExploreProvenance(BaseModel):
    provider: str
    attribution: str
    data_tier: str
    data_label: str
    is_physical_observation: Literal[False] = False
    is_official_warning: Literal[False] = False
    retrieval_timestamp: str
    forecast_generation_note: str
    generation_time_ms: Optional[float] = None
    disclaimer: str


class WeatherExploreFreshness(BaseModel):
    data_available: bool
    freshness_status: str
    is_cached: bool
    is_stale: bool
    cache_age_seconds: Optional[float] = None
    evaluated_at: str


class WeatherExploreResponse(BaseModel):
    requested_coordinates: WeatherExploreCoordinates
    resolved_location: ResolvedLocationMeta
    timezone: str
    forecast_hours_requested: int
    forecast_hours_returned: int
    current_weather: Optional[HourlyWeatherPointResponse] = None
    hourly_forecast: List[HourlyWeatherPointResponse]
    units: Dict[str, str]
    provenance: WeatherExploreProvenance
    availability_and_freshness: WeatherExploreFreshness


# ---------------------------------------------------------------------------
# Journey Weather Phase 1: Road Routing & Checkpoints Schemas
# ---------------------------------------------------------------------------


class JourneyWaypointInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="WGS84 latitude in degrees.")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="WGS84 longitude in degrees.")
    name: Optional[str] = Field(default=None, max_length=120, description="Optional place label.")


class JourneyRouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: JourneyWaypointInput
    destination: JourneyWaypointInput
    stops: List[JourneyWaypointInput] = Field(default_factory=list, max_length=20)
    departure_time: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Optional ISO-8601 departure timestamp (defaults to current Asia/Colombo time).",
    )
    travel_mode: Literal["driving"] = "driving"


class JourneyRouteLegSummary(BaseModel):
    segment_index: int
    from_label: str
    to_label: str
    distance_km: float
    duration_minutes: float


class JourneyCheckpointResponse(BaseModel):
    checkpoint_index: int
    checkpoint_type: Literal["origin", "stop", "intermediate", "destination"]
    label: str
    latitude: float
    longitude: float
    distance_from_origin_km: float
    estimated_elapsed_minutes: float
    estimated_arrival_timestamp: str


class JourneyRouteResponse(BaseModel):
    origin: JourneyWaypointInput
    destination: JourneyWaypointInput
    stops: List[JourneyWaypointInput]
    travel_mode: str
    timezone: str
    departure_time: str
    estimated_arrival_time: str
    total_distance_km: float
    estimated_duration_minutes: float
    route_geometry: Dict[str, Any]
    route_segments: List[JourneyRouteLegSummary] = Field(default_factory=list)
    checkpoint_count: int
    checkpoints: List[JourneyCheckpointResponse]
    routing_provider: str
    attribution: str
    retrieval_timestamp: str
    cache: LocationSearchCacheMeta
    warnings: List[str] = Field(default_factory=list)
    approximation_note: str


# ---------------------------------------------------------------------------
# Journey Weather Phase 2: Route + Checkpoint Weather Report Schemas
# ---------------------------------------------------------------------------


class CheckpointWeatherProvenance(BaseModel):
    provider: str
    attribution: str
    data_tier: str
    data_label: str
    is_physical_observation: Literal[False] = False
    is_official_warning: Literal[False] = False
    retrieval_timestamp: Optional[str] = None


class CheckpointWeatherCacheMeta(BaseModel):
    is_cached: bool
    is_stale: bool
    cache_age_seconds: Optional[float] = None
    grid_latitude: float
    grid_longitude: float


class JourneyCheckpointWeatherResponse(BaseModel):
    checkpoint_index: int
    checkpoint_type: Literal["origin", "stop", "intermediate", "destination"]
    label: str
    latitude: float
    longitude: float
    distance_from_origin_km: float
    estimated_elapsed_minutes: float
    estimated_arrival_timestamp: str
    forecast_timestamp_used: Optional[str] = None
    forecast_time_offset_minutes: Optional[float] = None
    forecast_availability_status: Literal["available", "stale", "unavailable"]
    availability_reason: Optional[str] = None
    weather: Optional[HourlyWeatherPointResponse] = None
    provenance: CheckpointWeatherProvenance
    cache: Optional[CheckpointWeatherCacheMeta] = None


class JourneyReportOverview(BaseModel):
    origin: JourneyWaypointInput
    destination: JourneyWaypointInput
    stops: List[JourneyWaypointInput]
    travel_mode: str
    timezone: str
    departure_timestamp: str
    estimated_arrival_timestamp: str
    total_distance_km: float
    estimated_duration_minutes: float
    routing_provider: str
    weather_provider: str
    route_retrieval_timestamp: str
    forecast_retrieval_timestamp: Optional[str] = None


class JourneyRouteInformation(BaseModel):
    route_geometry: Dict[str, Any]
    route_segments: List[JourneyRouteLegSummary] = Field(default_factory=list)
    total_distance_km: float
    estimated_duration_minutes: float
    checkpoint_count: int
    routing_attribution: str
    weather_attribution: str
    route_cache: LocationSearchCacheMeta
    warnings: List[str] = Field(default_factory=list)
    approximation_note: str


class JourneyWeatherSummary(BaseModel):
    checkpoints_total: int
    checkpoints_with_forecast: int
    checkpoints_unavailable: int
    checkpoints_stale: int
    rain_checkpoint_count: int
    max_rain_mm: Optional[float] = None
    max_precipitation_mm: Optional[float] = None
    min_temperature_c: Optional[float] = None
    max_temperature_c: Optional[float] = None
    max_wind_speed_kmh: Optional[float] = None
    max_wind_gusts_kmh: Optional[float] = None
    min_visibility_m: Optional[float] = None
    highlights: List[str]
    disclaimer: str


class JourneyWeatherReportResponse(BaseModel):
    journey_overview: JourneyReportOverview
    route_information: JourneyRouteInformation
    checkpoints: List[JourneyCheckpointWeatherResponse]
    journey_summary: JourneyWeatherSummary
    units: Dict[str, str]
    official_advisories_separation_note: str
