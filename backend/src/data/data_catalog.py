"""
ClimateGuard AI - Data Catalog & Provenance Manager
Enforces strict transparency, dataset lineage tracking, attribution, and tiering.
Distinguishes planned, registered, acquired, measured, and verified datasets.
Complies with requirement: Do not invent datasets or disaster records;
do not classify potential physical gauge sources as available measured datasets
without verified local observations; verify local files before claiming availability.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from backend.config import DATA_DIR


class DataTier(str, Enum):
    """
    Data Tier Classification:
    - MEASURED: In-situ direct physical sensor observations (requires verified local time-series).
    - REMOTE_ESTIMATE: Satellite, radar, or numerical weather assimilation products.
    - MODEL_PREDICTION: Algorithmic output or simulated hazard index.
    - OFFICIAL_ADVISORY: Government reference criteria, thresholds, bulletins, or warnings.
    """
    MEASURED = "measured"
    REMOTE_ESTIMATE = "remote_estimate"
    MODEL_PREDICTION = "model_prediction"
    OFFICIAL_ADVISORY = "official_advisory"


class AcquisitionStatus(str, Enum):
    """Lifecycle status distinguishing roadmap/external targets from locally present files."""
    PLANNED = "planned"
    REGISTERED = "registered"
    ACQUIRED = "acquired"


class VerificationStatus(str, Enum):
    """Scientific verification status separate from acquisition status."""
    UNVERIFIED = "unverified"
    REFERENCE_CRITERIA_ONLY = "reference_criteria_only"
    CANDIDATE_UNVERIFIED = "candidate_unverified"
    SOURCE_VERIFIED = "source_verified"
    MEASURED_VERIFIED = "measured_verified"


@dataclass
class DatasetMetadata:
    """Metadata specification for every registered dataset in ClimateGuard AI."""
    id: str
    name: str
    tier: DataTier
    source_organization: str
    source_url: str
    license_type: str
    spatial_coverage: str
    spatial_resolution: str
    temporal_resolution: str
    description: str
    is_official_warning: bool = False
    registered_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    last_fetched_at: Optional[str] = None
    data_hash: Optional[str] = None
    sample_records_count: int = 0
    # Never default any dataset to verified without explicit verification.
    validation_status: str = "UNVERIFIED"
    acquisition_status: str = AcquisitionStatus.REGISTERED.value
    verification_status: str = VerificationStatus.UNVERIFIED.value
    local_files_verified: bool = False
    local_paths: List[str] = field(default_factory=list)
    has_measured_observations: bool = False
    is_official_government_data: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert metadata to dictionary representation."""
        data = asdict(self)
        data["tier"] = self.tier.value
        return data


class DataCatalog:
    """Central registry tracking planned, acquired, and verified datasets with local file checks."""

    def __init__(self, data_dir: Optional[Path] = None, db_path: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir is not None else Path(DATA_DIR)
        self.db_path = Path(db_path) if db_path is not None else (self.data_dir / "weather.db")
        self._registry: Dict[str, DatasetMetadata] = {}
        self._register_default_datasets()

    def _inspect_weather_db_records(self) -> int:
        if not self.db_path.exists():
            return 0
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT COUNT(*) FROM weather_observations WHERE is_synthetic = 0"
                ).fetchone()
                return int(row[0]) if row else 0
        except sqlite3.Error:
            return 0

    def _inspect_geojson_feature_count(self, path: Path) -> int:
        if not path.exists():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            feats = payload.get("features")
            return len(feats) if isinstance(feats, list) else 0
        except (OSError, json.JSONDecodeError):
            return 0

    def _register_default_datasets(self) -> None:
        """Register baseline and candidate/planned datasets grounded by local file verification."""
        # 1. Open-Meteo NWP Weather & Soil Moisture (remote NWP estimate, not gauge-measured)
        weather_count = self._inspect_weather_db_records()
        weather_exists = self.db_path.exists() and weather_count > 0
        self.register(DatasetMetadata(
            id="open-meteo-weather",
            name="Open-Meteo NWP Weather & Soil Moisture",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="Open-Meteo GmbH / DWD / ECMWF assimilation",
            source_url="https://api.open-meteo.com/v1/forecast",
            license_type="CC-BY 4.0",
            spatial_coverage="9 approximate reference locations in Kalu Ganga Basin (6.4N-6.95N, 79.9E-80.7E)",
            spatial_resolution="~11 km (NWP model grid)",
            temporal_resolution="Hourly (past & forecast)",
            description="Numerical weather prediction (NWP) rainfall, temperature, and soil moisture stored in data/weather.db; not physical gauge observations.",
            sample_records_count=weather_count,
            validation_status="SOURCE_VERIFIED_NWP_ESTIMATE" if weather_exists else "REGISTERED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if weather_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.SOURCE_VERIFIED.value if weather_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=weather_exists,
            local_paths=["data/weather.db"] if weather_exists else [],
            has_measured_observations=False,
        ))

        # 2. Copernicus DEM GLO-30 (source verified DSM, unvalidated hydrological derivatives)
        dem_path = self.data_dir / "geo" / "dem" / "kalu_ganga_copernicus_glo30_clipped.tif"
        dem_exists = dem_path.exists() and dem_path.stat().st_size > 0
        self.register(DatasetMetadata(
            id="copernicus-dem-30m",
            name="Copernicus DEM GLO-30 (Kalu Ganga AOI)",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="European Space Agency (ESA) / Airbus",
            source_url="https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
            license_type="Copernicus DEM License (Open Access)",
            spatial_coverage="Kalu Ganga AOI (79.9E-80.7E, 6.4N-6.95N)",
            spatial_resolution="1 arc-second (~30.8 m)",
            temporal_resolution="Static (Topographic DSM Baseline)",
            description="Genuine Copernicus DEM GLO-30 mosaic used for elevation, slope, and aspect; Priority-Flood D8 accumulation and TWI remain unvalidated.",
            sample_records_count=1 if dem_exists else 0,
            validation_status="SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY" if dem_exists else "PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if dem_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.SOURCE_VERIFIED.value if dem_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=dem_exists,
            local_paths=["data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif"] if dem_exists else [],
            has_measured_observations=False,
        ))

        # 3. HydroSHEDS HydroRIVERS v1.0 Candidate Network (explicitly unverified candidate)
        rivers_path = self.data_dir / "geo" / "rivers" / "kalu_ganga_hydrorivers_candidate.geojson"
        river_count = self._inspect_geojson_feature_count(rivers_path)
        rivers_exists = river_count > 0
        self.register(DatasetMetadata(
            id="hydrosheds-hydrorivers-v10",
            name="HydroSHEDS HydroRIVERS v1.0 (Kalu Ganga Candidate)",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="WWF / HydroSHEDS (Lehner & Grill, 2013)",
            source_url="https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip",
            license_type="CC-BY 4.0 / HydroSHEDS Open License",
            spatial_coverage="Kalu Ganga candidate MAIN_RIV=41407423",
            spatial_resolution="15 arc-second (~500 m)",
            temporal_resolution="Static hydrography",
            description="Candidate connected river network (MAIN_RIV=41407423); coarse ~500m scale without official Sri Lankan river names or survey verification.",
            sample_records_count=river_count,
            validation_status="CANDIDATE_UNVERIFIED" if rivers_exists else "PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if rivers_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.CANDIDATE_UNVERIFIED.value if rivers_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=rivers_exists,
            local_paths=["data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson"] if rivers_exists else [],
            has_measured_observations=False,
            is_official_government_data=False,
        ))

        # 4. HydroSHEDS HydroBASINS v1.c Level 08 Candidate Sub-Basins (explicitly unverified candidate)
        watershed_path = self.data_dir / "geo" / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"
        watershed_count = self._inspect_geojson_feature_count(watershed_path)
        watershed_exists = watershed_count > 0
        self.register(DatasetMetadata(
            id="hydrosheds-hydrobasins-l08",
            name="HydroSHEDS HydroBASINS v1.c Level 08 (Kalu Ganga Candidate)",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="WWF / HydroSHEDS (Lehner & Grill, 2013)",
            source_url="https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip",
            license_type="CC-BY 4.0 / HydroSHEDS Open License",
            spatial_coverage="Kalu Ganga candidate MAIN_BAS=4080049010 (~2,942.4 km2)",
            spatial_resolution="15 arc-second (~500 m) Level 08 polygons",
            temporal_resolution="Static watershed delineation",
            description="Candidate Pfafstetter Level 08 sub-basin polygons (MAIN_BAS=4080049010); not an official Survey/Irrigation Department boundary.",
            sample_records_count=watershed_count,
            validation_status="CANDIDATE_UNVERIFIED" if watershed_exists else "PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if watershed_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.CANDIDATE_UNVERIFIED.value if watershed_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=watershed_exists,
            local_paths=["data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson"] if watershed_exists else [],
            has_measured_observations=False,
            is_official_government_data=False,
        ))

        # 5. NBRO Landslide Reference Criteria (static thresholds only; not active advisories)
        thresholds_path = self.data_dir / "reference" / "official_thresholds.json"
        thresholds_exists = thresholds_path.exists() and thresholds_path.stat().st_size > 0
        self.register(DatasetMetadata(
            id="nbro-landslide-thresholds",
            name="NBRO Landslide Early Warning Rainfall Criteria (Reference Only)",
            tier=DataTier.OFFICIAL_ADVISORY,
            source_organization="National Building Research Organisation (NBRO), Sri Lanka",
            source_url="https://www.nbro.gov.lk/",
            license_type="Official Sri Lanka Public Advisory Reference",
            spatial_coverage="Ratnapura and Kalutara Districts",
            spatial_resolution="Divisional Secretariat Division (DSD) level",
            temporal_resolution="Static 24h and 1h threshold criteria",
            is_official_warning=False,
            description="Reference rainfall threshold criteria (>75mm/24h, >100mm/24h, >150mm/24h or >75mm/1h); informational checks only, never live bulletins.",
            sample_records_count=3 if thresholds_exists else 0,
            validation_status="REFERENCE_CRITERIA_ONLY" if thresholds_exists else "PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if thresholds_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.REFERENCE_CRITERIA_ONLY.value if thresholds_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=thresholds_exists,
            local_paths=["data/reference/official_thresholds.json"] if thresholds_exists else [],
            has_measured_observations=False,
            is_official_government_data=True,
        ))

        # 6. Irrigation Dept Gauge Stage Thresholds (static reference levels ONLY, NOT measured time-series!)
        self.register(DatasetMetadata(
            id="irrigation-dept-gauge-stages",
            name="Irrigation Department Flood Stage Thresholds (Reference Criteria Only)",
            tier=DataTier.OFFICIAL_ADVISORY,
            source_organization="Department of Irrigation, Sri Lanka (Hydrology Division)",
            source_url="https://www.irrigation.gov.lk/",
            license_type="Official Sri Lanka Government Reference Criteria",
            spatial_coverage="Kalu Ganga reference gauge stations (Ratnapura, Ellagawa, Putupaula, Millakanda, Magura, Kalutara)",
            spatial_resolution="Reference station criteria",
            temporal_resolution="Static stage thresholds (no time-series observations acquired)",
            is_official_warning=False,
            description="Static Alert/Minor/Major/Critical water-level thresholds in data/reference/official_thresholds.json; zero observed staff-gauge time-series exist locally.",
            sample_records_count=6 if thresholds_exists else 0,
            validation_status="REFERENCE_CRITERIA_ONLY" if thresholds_exists else "PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.ACQUIRED.value if thresholds_exists else AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.REFERENCE_CRITERIA_ONLY.value if thresholds_exists else VerificationStatus.UNVERIFIED.value,
            local_files_verified=thresholds_exists,
            local_paths=["data/reference/official_thresholds.json"] if thresholds_exists else [],
            has_measured_observations=False,
            is_official_government_data=True,
        ))

        # 7. Planned In-Situ Gauge Observations (explicitly PLANNED, 0 local records)
        self.register(DatasetMetadata(
            id="irrigation-dept-gauge-observations",
            name="Irrigation & Meteorology Dept Observed Gauge Time-Series (Planned)",
            tier=DataTier.MEASURED,
            source_organization="Department of Irrigation & Department of Meteorology, Sri Lanka",
            source_url="https://www.irrigation.gov.lk/",
            license_type="Institutional Government Data Request Required",
            spatial_coverage="Kalu Ganga surveyed hydrometric & rain gauges",
            spatial_resolution="Point physical gauges (surveyed GPS needed)",
            temporal_resolution="Hourly / Daily observed time-series",
            description="Planned in-situ river water level and rain-gauge observation series; zero measured observations acquired locally.",
            sample_records_count=0,
            validation_status="PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.UNVERIFIED.value,
            local_files_verified=False,
            local_paths=[],
            has_measured_observations=False,
            is_official_government_data=False,
        ))

        # 8. HDX / Survey Dept Sri Lanka Admin Boundaries (explicitly PLANNED, not downloaded locally)
        self.register(DatasetMetadata(
            id="hdx-srilanka-admin-boundaries",
            name="Sri Lanka Administrative Boundaries (COD-AB-LKA, Planned)",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="UN OCHA HDX / Survey Department of Sri Lanka",
            source_url="https://data.humdata.org/dataset/cod-ab-lka",
            license_type="Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO)",
            spatial_coverage="Sri Lanka (District & DSD boundaries)",
            spatial_resolution="Vector Polygons",
            temporal_resolution="Static external catalog candidate (not yet acquired locally)",
            description="Registered external admin boundary target for joining DSD-level DesInventar records; files are not yet downloaded locally.",
            sample_records_count=0,
            validation_status="PLANNED_NOT_ACQUIRED",
            acquisition_status=AcquisitionStatus.PLANNED.value,
            verification_status=VerificationStatus.UNVERIFIED.value,
            local_files_verified=False,
            local_paths=[],
            has_measured_observations=False,
        ))

    def register(self, metadata: DatasetMetadata) -> None:
        """Register or update a dataset in the catalog with anti-misclassification guards."""
        if not metadata.id or not metadata.name:
            raise ValueError("Dataset id and name are required.")
        if not metadata.source_organization or not metadata.source_url:
            raise ValueError("Dataset source_organization and source_url must be explicitly specified.")
        if (
            metadata.has_measured_observations
            or metadata.verification_status == VerificationStatus.MEASURED_VERIFIED.value
        ):
            if not metadata.local_files_verified or metadata.sample_records_count <= 0:
                raise ValueError(
                    f"Dataset '{metadata.id}' cannot claim measured/verified observations without local_files_verified=True and records > 0."
                )
        if metadata.acquisition_status == AcquisitionStatus.PLANNED.value and metadata.local_files_verified:
            raise ValueError(
                f"Dataset '{metadata.id}' cannot be both PLANNED and local_files_verified=True."
            )
        self._registry[metadata.id] = metadata

    def get(self, dataset_id: str) -> Optional[DatasetMetadata]:
        """Retrieve dataset metadata by id."""
        return self._registry.get(dataset_id)

    def list_datasets(self, tier: Optional[DataTier] = None) -> List[DatasetMetadata]:
        """List registered datasets, optionally filtered by tier."""
        if tier is not None:
            return [d for d in self._registry.values() if d.tier == tier]
        return list(self._registry.values())

    def list_acquired_datasets(self) -> List[DatasetMetadata]:
        """List only datasets with verified local files/records on disk."""
        return [
            d
            for d in self._registry.values()
            if d.acquisition_status == AcquisitionStatus.ACQUIRED.value and d.local_files_verified
        ]

    def list_available_measured_datasets(self) -> List[DatasetMetadata]:
        """List only MEASURED datasets that actually have verified local sensor observations."""
        return [
            d
            for d in self._registry.values()
            if d.tier == DataTier.MEASURED and d.local_files_verified and d.has_measured_observations
        ]

    def list_planned_datasets(self) -> List[DatasetMetadata]:
        """List datasets registered as planned targets not yet acquired locally."""
        return [
            d
            for d in self._registry.values()
            if d.acquisition_status == AcquisitionStatus.PLANNED.value
        ]

    def update_fetch_audit(self, dataset_id: str, raw_payload: bytes, record_count: int) -> DatasetMetadata:
        """
        Record a fetch audit event: computes SHA-256 hash of raw payload
        and updates timestamp, record count, and local availability status cleanly.
        """
        if dataset_id not in self._registry:
            raise KeyError(f"Dataset '{dataset_id}' is not registered in the catalog.")

        meta = self._registry[dataset_id]
        meta.last_fetched_at = datetime.now(timezone.utc).isoformat()
        meta.data_hash = hashlib.sha256(raw_payload).hexdigest()
        meta.sample_records_count = record_count
        if record_count > 0:
            meta.acquisition_status = AcquisitionStatus.ACQUIRED.value
            meta.local_files_verified = True
        return meta

    def compute_payload_hash(self, payload: Any) -> str:
        """Compute SHA-256 checksum of any serializable payload."""
        if isinstance(payload, bytes):
            return hashlib.sha256(payload).hexdigest()
        encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


# Global Singleton Catalog Instance
global_catalog = DataCatalog()
