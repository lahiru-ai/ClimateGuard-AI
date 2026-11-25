"""
ClimateGuard AI - Data Quality & Leakage Prevention Validator (Day 3)
Validates rainfall observations, timestamps, coordinates, units, resolutions,
and enforces strict causal separation between features and historical event labels.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import math

from backend.src.data.elevation_service import elevation_service
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.feature_schema import (
    FORBIDDEN_LEAKAGE_FIELDS,
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)


class DataQualityError(ValueError):
    """Raised when environmental observations fail physical, unit, or schema validation."""


class DataLeakageError(ValueError):
    """Raised when future information or event labels leak into model input features."""


@dataclass
class RainfallObservation:
    """Single validated rainfall observation with explicit provenance and resolution."""
    station_id: str
    timestamp: datetime  # Always normalized to COLOMBO_TZ (+05:30)
    latitude: float
    longitude: float
    rainfall_mm: Optional[float]  # None indicates explicit missing observation
    temporal_resolution: str  # "hourly" | "daily"
    spatial_resolution: str
    provenance_label: ProvenanceLabel
    source: str


class DataQualityValidator:
    """Performs physical, temporal, unit, and anti-leakage checks on environmental series."""

    MAX_REALISTIC_HOURLY_MM = 400.0   # Above world 1-hour extreme (~305-400mm)
    MAX_REALISTIC_DAILY_MM = 1500.0   # Above Sri Lanka extreme 24h (~800mm)

    UNIT_TO_MM_FACTOR = {
        "mm": 1.0,
        "cm": 10.0,
        "m": 1000.0,
        "inch": 25.4,
        "in": 25.4,
    }

    def parse_and_normalize_timestamp(self, ts_raw: Any) -> datetime:
        """Parse an ISO-8601 timestamp and normalize to Asia/Colombo (+05:30)."""
        if not ts_raw or not isinstance(ts_raw, str):
            raise DataQualityError(f"Missing or non-string timestamp: {ts_raw!r}")
        try:
            dt = datetime.fromisoformat(ts_raw.strip())
        except ValueError as e:
            raise DataQualityError(f"Invalid ISO-8601 timestamp '{ts_raw}': {e}") from e

        if dt.tzinfo is None:
            return dt.replace(tzinfo=COLOMBO_TZ)
        return dt.astimezone(COLOMBO_TZ)

    def convert_rainfall_to_mm(
        self,
        value: Optional[float],
        unit: str,
        temporal_resolution: str = "hourly",
    ) -> Optional[float]:
        """Convert rainfall value to millimeters and validate physical plausibility."""
        if value is None:
            return None
        if not isinstance(value, (int, float)):
            raise DataQualityError(f"Rainfall value must be numeric or None, got {type(value).__name__}.")
        fval = float(value)
        if math.isnan(fval) or math.isinf(fval):
            return None  # Treat NaN explicitly as missing observation

        unit_key = (unit or "").strip().lower()
        if unit_key not in self.UNIT_TO_MM_FACTOR:
            raise DataQualityError(f"Unsupported or inconsistent rainfall unit: {unit!r}")

        mm_val = fval * self.UNIT_TO_MM_FACTOR[unit_key]
        if mm_val < 0.0:
            raise DataQualityError(f"Negative rainfall is physically invalid: {mm_val} mm")

        limit = self.MAX_REALISTIC_HOURLY_MM if temporal_resolution == "hourly" else self.MAX_REALISTIC_DAILY_MM
        if mm_val > limit:
            raise DataQualityError(
                f"Unrealistic {temporal_resolution} rainfall value: {mm_val:.2f} mm (exceeds {limit} mm)"
            )
        return round(mm_val, 4)

    def validate_and_clean_series(
        self,
        raw_records: List[Dict[str, Any]],
        expected_temporal_resolution: str = "hourly",
        deduplicate: bool = True,
    ) -> Tuple[List[RainfallObservation], Dict[str, int]]:
        """
        Validate a list of raw rainfall records, enforcing:
        - Valid timestamps & Asia/Colombo timezone normalization
        - Valid WGS84 coordinates (via ElevationService.validate_coordinates)
        - Consistent temporal resolution
        - Unit normalization to mm & physical bounds
        - Duplicate (station_id, timestamp) detection/removal
        """
        if not raw_records:
            raise DataQualityError("Input observation list is empty.")

        seen_keys: Dict[Tuple[str, datetime], RainfallObservation] = {}
        duplicate_count = 0
        missing_count = 0

        for idx, rec in enumerate(raw_records):
            station_id = rec.get("station_id")
            if not station_id or not isinstance(station_id, str):
                raise DataQualityError(f"Record {idx}: missing or invalid station_id.")

            lat = rec.get("latitude")
            lon = rec.get("longitude")
            elevation_service.validate_coordinates(lat, lon)

            t_res = rec.get("temporal_resolution", expected_temporal_resolution)
            if t_res != expected_temporal_resolution:
                raise DataQualityError(
                    f"Record {idx}: temporal resolution mismatch ('{t_res}' != '{expected_temporal_resolution}')."
                )

            prov_raw = rec.get("provenance_label")
            try:
                prov = ProvenanceLabel(prov_raw)
            except ValueError as e:
                raise DataQualityError(f"Record {idx}: invalid provenance_label {prov_raw!r}.") from e

            ts = self.parse_and_normalize_timestamp(rec.get("timestamp"))
            unit = rec.get("unit", "mm")
            rain_mm = self.convert_rainfall_to_mm(rec.get("rainfall"), unit=unit, temporal_resolution=t_res)
            if rain_mm is None:
                missing_count += 1

            obs = RainfallObservation(
                station_id=station_id,
                timestamp=ts,
                latitude=float(lat),
                longitude=float(lon),
                rainfall_mm=rain_mm,
                temporal_resolution=t_res,
                spatial_resolution=str(rec.get("spatial_resolution", "unspecified")),
                provenance_label=prov,
                source=str(rec.get("source", "unspecified")),
            )

            key = (station_id, ts)
            if key in seen_keys:
                duplicate_count += 1
                if not deduplicate:
                    raise DataQualityError(f"Duplicate observation detected for {station_id} at {ts.isoformat()}.")
                # Keep first non-null observation if duplicate occurs
                if seen_keys[key].rainfall_mm is None and obs.rainfall_mm is not None:
                    seen_keys[key] = obs
            else:
                seen_keys[key] = obs

        cleaned = sorted(seen_keys.values(), key=lambda o: (o.station_id, o.timestamp))
        stats = {
            "total_input": len(raw_records),
            "valid_unique": len(cleaned),
            "duplicates_removed": duplicate_count,
            "missing_rainfall_count": missing_count,
        }
        return cleaned, stats

    def assert_no_feature_leakage(
        self,
        feature_vector: FeatureVector,
        event_record: Optional[HistoricalEventRecord] = None,
    ) -> None:
        """
        Enforce anti-leakage guarantees:
        1. FeatureVector dictionary must contain zero forbidden event-label keys.
        2. If paired with a HistoricalEventRecord for evaluation, feature observation_time
           must be <= event_date (no future observations relative to event).
        """
        f_dict = feature_vector.to_dict()
        leaked_keys = set(f_dict.keys()).intersection(FORBIDDEN_LEAKAGE_FIELDS)
        if leaked_keys:
            raise DataLeakageError(f"Forbidden label fields found inside FeatureVector: {sorted(leaked_keys)}")

        if event_record is not None:
            obs_dt = self.parse_and_normalize_timestamp(feature_vector.observation_time)
            evt_dt = self.parse_and_normalize_timestamp(event_record.event_date)
            if obs_dt > evt_dt:
                raise DataLeakageError(
                    f"Temporal data leakage: feature observation_time ({obs_dt.isoformat()}) "
                    f"is after historical event_date ({evt_dt.isoformat()})."
                )
