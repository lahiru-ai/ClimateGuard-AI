"""
ClimateGuard AI - Historical Baseline Preparation Pipeline (Day 3)
Prepares historical rainfall series and official disaster event records (DMC, NBRO,
Irrigation Dept) with strict provenance labels and anti-leakage guarantees.

IMPORTANT:
- Never invents historical events.
- Never converts missing records into negative ("no-disaster") events.
- Keeps historical event records strictly separate from model input FeatureVectors.
"""

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json

from backend.config import DATA_DIR
from backend.src.features.data_quality import DataQualityError, DataQualityValidator
from backend.src.features.feature_schema import (
    FeatureVector,
    HistoricalEventRecord,
    ProvenanceLabel,
)


HISTORICAL_DATA_DIR = DATA_DIR / "historical"


@dataclass
class BaselineManifest:
    """Audit manifest describing available vs unavailable historical baseline datasets."""
    historical_dir: str
    rainfall_files_found: List[str]
    disaster_record_files_found: List[str]
    observed_gauge_records_count: int
    satellite_rainfall_records_count: int
    historical_event_records_count: int
    limitations: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class HistoricalBaselinePipeline:
    """Reproducible preparation pipeline for historical rainfall and disaster archives."""

    VALID_DISASTER_TYPES = {"flood", "landslide"}
    VALID_VERIFICATION_STATUS = {"verified_official", "unverified_report", "missing"}

    def __init__(
        self,
        historical_dir: Optional[Path] = None,
        validator: Optional[DataQualityValidator] = None,
    ):
        self.historical_dir = historical_dir or HISTORICAL_DATA_DIR
        self.validator = validator or DataQualityValidator()

    def scan_available_files(self) -> Tuple[List[Path], List[Path]]:
        """Scan data/historical/ for real rainfall and disaster record files without inventing any."""
        if not self.historical_dir.exists():
            return [], []

        rainfall_files: List[Path] = []
        disaster_files: List[Path] = []
        for p in sorted(self.historical_dir.iterdir()):
            if not p.is_file():
                continue
            name_low = p.name.lower()
            if "rain" in name_low or "chirps" in name_low or "imerg" in name_low or "era5" in name_low:
                rainfall_files.append(p)
            elif "disaster" in name_low or "event" in name_low or "dmc" in name_low or "nbro" in name_low:
                disaster_files.append(p)
        return rainfall_files, disaster_files

    def parse_historical_event_records(
        self,
        raw_events: List[Dict[str, Any]],
    ) -> List[HistoricalEventRecord]:
        """
        Validate and normalize official historical flood/landslide event records.
        Missing fields remain None; missing records are never converted into negative labels.
        """
        records: List[HistoricalEventRecord] = []
        for idx, item in enumerate(raw_events):
            event_id = item.get("event_id")
            if not event_id or not isinstance(event_id, str):
                raise DataQualityError(f"Event {idx}: missing or invalid event_id.")

            dtype = str(item.get("disaster_type", "")).strip().lower()
            if dtype not in self.VALID_DISASTER_TYPES:
                raise DataQualityError(f"Event {event_id}: invalid disaster_type {dtype!r}.")

            # Validate and normalize event_date
            norm_dt = self.validator.parse_and_normalize_timestamp(item.get("event_date"))

            v_status = str(item.get("verification_status", "missing")).strip().lower()
            if v_status not in self.VALID_VERIFICATION_STATUS:
                raise DataQualityError(f"Event {event_id}: invalid verification_status {v_status!r}.")

            source = str(item.get("source", "")).strip()
            if not source:
                raise DataQualityError(f"Event {event_id}: source organization must be documented.")

            # Validate coordinates if provided
            lat = item.get("latitude")
            lon = item.get("longitude")
            if lat is not None and lon is not None:
                from backend.src.data.elevation_service import elevation_service
                elevation_service.validate_coordinates(lat, lon)

            records.append(HistoricalEventRecord(
                event_id=event_id,
                event_date=norm_dt.isoformat(),
                district=str(item.get("district", "Unspecified")),
                dsd=item.get("dsd"),
                location=str(item.get("location", "Unspecified")),
                latitude=float(lat) if lat is not None else None,
                longitude=float(lon) if lon is not None else None,
                disaster_type=dtype,
                reported_rainfall_mm=float(item["reported_rainfall_mm"]) if item.get("reported_rainfall_mm") is not None else None,
                river_level_m=float(item["river_level_m"]) if item.get("river_level_m") is not None else None,
                affected_areas=item.get("affected_areas"),
                source=source,
                verification_status=v_status,
                provenance_label=ProvenanceLabel.HISTORICAL_EVENT_RECORD.value,
            ))
        return records

    def pair_causal_features_with_event(
        self,
        feature_vectors: List[FeatureVector],
        event_record: HistoricalEventRecord,
    ) -> List[Dict[str, Any]]:
        """
        Pair strictly causal FeatureVectors (observation_time <= event_date) with an event record
        for research inspection, keeping features and labels in separate sub-objects.
        """
        evt_dt = self.validator.parse_and_normalize_timestamp(event_record.event_date)
        paired: List[Dict[str, Any]] = []
        for fv in feature_vectors:
            obs_dt = self.validator.parse_and_normalize_timestamp(fv.observation_time)
            if obs_dt <= evt_dt:
                self.validator.assert_no_feature_leakage(fv, event_record)
                paired.append({
                    "features": fv.to_dict(),
                    "historical_event": event_record.to_dict(),
                })
        return paired

    def build_baseline_manifest(self) -> BaselineManifest:
        """Inspect local historical directory and produce an honest baseline manifest."""
        rain_files, event_files = self.scan_available_files()
        limitations: List[str] = []
        if not rain_files:
            limitations.append(
                "No local historical rainfall files (CHIRPS, GPM IMERG, or ERA5) exist in data/historical/."
            )
        if not event_files:
            limitations.append(
                "No local official disaster event archives (DMC DesInventar, NBRO, or Irrigation Dept logs) exist in data/historical/."
            )
        limitations.append(
            "Absence of an event record in sparse archives is UNKNOWN and must never be treated as a negative (no-disaster) label."
        )

        return BaselineManifest(
            historical_dir=str(self.historical_dir),
            rainfall_files_found=[p.name for p in rain_files],
            disaster_record_files_found=[p.name for p in event_files],
            observed_gauge_records_count=0,
            satellite_rainfall_records_count=0,
            historical_event_records_count=0,
            limitations=limitations,
        )
