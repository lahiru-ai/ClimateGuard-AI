"""
ClimateGuard AI - Feature Engineering Schema & Provenance Registry (Day 3)
Defines the documented feature schema, strict provenance labels,
and separation between causal model-input features and historical event labels.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional


class ProvenanceLabel(str, Enum):
    """Mandatory provenance classification for all Day 3+ datasets and features."""
    OBSERVED = "observed"
    SATELLITE_ESTIMATED = "satellite_estimated"
    MODEL_ESTIMATED = "model_estimated"
    HISTORICAL_EVENT_RECORD = "historical_event_record"
    SYNTHETIC_TEST_DATA = "synthetic_test_data"


@dataclass(frozen=True)
class FeatureSpec:
    """Complete scientific & operational specification for a single feature."""
    name: str
    category: str  # rainfall, terrain, contextual
    definition: str
    unit: str
    source: str
    calculation_method: str
    missing_data_handling: str
    limitations: str
    default_provenance: ProvenanceLabel
    available_in_current_mvp: bool = True

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["default_provenance"] = self.default_provenance.value
        return d


# Documented Feature Schema Registry
FEATURE_SCHEMA_REGISTRY: Dict[str, FeatureSpec] = {
    "rain_1h_mm": FeatureSpec(
        name="rain_1h_mm",
        category="rainfall",
        definition="Precipitation depth accumulated over the 1-hour window ending at observation time t.",
        unit="mm",
        source="Open-Meteo NWP / GPM IMERG / Rain Gauge (when available)",
        calculation_method="Direct hourly value R(t); strictly causal (no future hours).",
        missing_data_handling="Returns None if R(t) is missing; missing count tracked explicitly.",
        limitations="NWP/satellite estimates smooth convective peaks over ~9-11 km grid cells.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "rain_3h_mm": FeatureSpec(
        name="rain_3h_mm",
        category="rainfall",
        definition="Rolling causal precipitation sum over [t-2h, t].",
        unit="mm",
        source="Open-Meteo NWP / GPM IMERG",
        calculation_method="Sum of non-null hourly values in 3-hour backward window.",
        missing_data_handling="Returns None if all 3 hours are missing; otherwise sums valid hours and records missing_3h count.",
        limitations="Partial windows underestimate totals when missing hours > 0.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "rain_6h_mm": FeatureSpec(
        name="rain_6h_mm",
        category="rainfall",
        definition="Rolling causal precipitation sum over [t-5h, t].",
        unit="mm",
        source="Open-Meteo NWP / GPM IMERG",
        calculation_method="Sum of non-null hourly values in 6-hour backward window.",
        missing_data_handling="Returns None if all 6 hours are missing; records missing_6h count.",
        limitations="Partial windows underestimate totals when missing hours > 0.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "rain_24h_mm": FeatureSpec(
        name="rain_24h_mm",
        category="rainfall",
        definition="Rolling causal precipitation sum over [t-23h, t] (aligned with NBRO 24h criterion).",
        unit="mm",
        source="Open-Meteo NWP / CHIRPS Daily / Rain Gauge",
        calculation_method="Sum of non-null hourly values in 24-hour backward window.",
        missing_data_handling="Returns None if >6 hours are missing (>25% missingness); records missing_24h.",
        limitations="NWP/satellite grid estimates cannot replace physical NBRO automated rain gauges.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "rain_72h_mm": FeatureSpec(
        name="rain_72h_mm",
        category="rainfall",
        definition="Rolling causal 3-day antecedent precipitation sum over [t-71h, t].",
        unit="mm",
        source="Open-Meteo NWP / CHIRPS / GPM IMERG",
        calculation_method="Sum of non-null hourly values in 72-hour backward window.",
        missing_data_handling="Returns None if >18 hours are missing (>25% missingness); records missing_72h.",
        limitations="Used for hydrological soil-saturation context only; not an official NBRO warning threshold.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "api_7d_mm": FeatureSpec(
        name="api_7d_mm",
        category="rainfall",
        definition="7-day Antecedent Precipitation Index (decaying soil wetness proxy).",
        unit="mm",
        source="Derived from hourly/daily precipitation history",
        calculation_method="Sum_{d=1..7} (0.85^d * R_day(t - d)) using strictly past days.",
        missing_data_handling="Returns None if fewer than 7 prior days are available.",
        limitations="Assumes uniform recession factor k=0.85 without soil-type calibration.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "elevation_m": FeatureSpec(
        name="elevation_m",
        category="terrain",
        definition="Surface elevation above vertical datum.",
        unit="m",
        source="Copernicus DEM GLO-30 (EGM2008) when ingested; None if unavailable.",
        calculation_method="Raster pixel lookup at (lat, lon).",
        missing_data_handling="Returns None for NoData pixels or when real DEM is not yet ingested.",
        limitations="Copernicus GLO-30 is a DSM (canopy/building bias in Sinharaja rainforest).",
        default_provenance=ProvenanceLabel.SATELLITE_ESTIMATED,
        available_in_current_mvp=False,
    ),
    "slope_degrees": FeatureSpec(
        name="slope_degrees",
        category="terrain",
        definition="Terrain slope angle from horizontal.",
        unit="degrees",
        source="Derived from DEM via Horn (1981) 3x3 method.",
        calculation_method="atan(sqrt((dz/dx)^2 + (dz/dy)^2)) in degrees.",
        missing_data_handling="Returns None on raster borders, NoData neighbors, or without valid DEM.",
        limitations="30m DEM smooths steep road-cut failures (<15m) where many Ratnapura landslides occur.",
        default_provenance=ProvenanceLabel.SATELLITE_ESTIMATED,
        available_in_current_mvp=False,
    ),
    "aspect_degrees": FeatureSpec(
        name="aspect_degrees",
        category="terrain",
        definition="Downslope compass bearing clockwise from North [0, 360), -1 for flat.",
        unit="degrees",
        source="Derived from DEM via Horn (1981) 3x3 method.",
        calculation_method="Compass azimuth of steepest descent vector.",
        missing_data_handling="Returns None on borders/NoData.",
        limitations="Circular variable; requires sin/cos encoding before linear/ML use.",
        default_provenance=ProvenanceLabel.SATELLITE_ESTIMATED,
        available_in_current_mvp=False,
    ),
    "distance_to_river_km": FeatureSpec(
        name="distance_to_river_km",
        category="terrain",
        definition="Minimum distance to schematic Kalu Ganga main stem polyline.",
        unit="km",
        source="ElevationService schematic 8-vertex polyline (pending HydroSHEDS).",
        calculation_method="Local equirectangular point-to-segment distance.",
        missing_data_handling="Requires valid WGS84 coordinates; raises ValueError otherwise.",
        limitations="Excludes major tributaries (Kuda Ganga, Maguru Ganga, Wey Ganga) until HydroSHEDS ingestion.",
        default_provenance=ProvenanceLabel.MODEL_ESTIMATED,
        available_in_current_mvp=True,
    ),
    "flow_accumulation_cells": FeatureSpec(
        name="flow_accumulation_cells",
        category="terrain",
        definition="Number of upslope cells draining into target cell.",
        unit="cells",
        source="Hydrologically conditioned DEM flow-direction grid (D8/D-inf).",
        calculation_method="Computed from sink-filled DEM (WhiteboxTools / HydroSHEDS).",
        missing_data_handling="Returns None unless hydrologically conditioned flow accumulation raster is provided.",
        limitations="Not yet computed in MVP; requires real DEM + sink filling.",
        default_provenance=ProvenanceLabel.SATELLITE_ESTIMATED,
        available_in_current_mvp=False,
    ),
    "twi": FeatureSpec(
        name="twi",
        category="terrain",
        definition="Topographic Wetness Index quantifying steady-state wetness propensity.",
        unit="dimensionless (ln(m))",
        source="Derived from slope_degrees and flow_accumulation_cells.",
        calculation_method="ln(a / tan(beta)) where a is specific contributing area.",
        missing_data_handling="Strictly None unless BOTH valid slope_degrees and positive flow_accumulation_cells exist.",
        limitations="Invalid without hydrologically conditioned flow accumulation.",
        default_provenance=ProvenanceLabel.SATELLITE_ESTIMATED,
        available_in_current_mvp=False,
    ),
}

# Label field names strictly prohibited inside model input FeatureVectors (anti-leakage)
FORBIDDEN_LEAKAGE_FIELDS = frozenset({
    "historical_flood_occurred",
    "historical_landslide_occurred",
    "disaster_type",
    "event_date",
    "event_id",
    "reported_river_level_m",
    "affected_areas",
})


@dataclass
class FeatureVector:
    """
    Causal model-input feature vector for a single (location, observation_time).
    Strictly excludes historical disaster event labels to prevent data leakage.
    """
    station_id: str
    latitude: float
    longitude: float
    observation_time: str  # ISO-8601 +05:30
    rain_1h_mm: Optional[float] = None
    rain_3h_mm: Optional[float] = None
    rain_6h_mm: Optional[float] = None
    rain_24h_mm: Optional[float] = None
    rain_72h_mm: Optional[float] = None
    api_7d_mm: Optional[float] = None
    missing_hours_24h: int = 0
    missing_hours_72h: int = 0
    elevation_m: Optional[float] = None
    slope_degrees: Optional[float] = None
    aspect_degrees: Optional[float] = None
    distance_to_river_km: Optional[float] = None
    flow_accumulation_cells: Optional[float] = None
    twi: Optional[float] = None
    provenance_by_feature: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HistoricalEventRecord:
    """
    Separate historical disaster event record (DMC / NBRO / Irrigation Dept).
    Kept strictly separate from FeatureVector.
    """
    event_id: str
    event_date: str  # ISO-8601 date or datetime
    district: str
    dsd: Optional[str]
    location: str
    latitude: Optional[float]
    longitude: Optional[float]
    disaster_type: str  # "flood" | "landslide"
    reported_rainfall_mm: Optional[float]
    river_level_m: Optional[float]
    affected_areas: Optional[str]
    source: str
    verification_status: str  # "verified_official" | "unverified_report" | "missing"
    provenance_label: str = ProvenanceLabel.HISTORICAL_EVENT_RECORD.value

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
