"""
ClimateGuard AI - Data Catalog & Provenance Manager
Enforces strict transparency, dataset lineage tracking, attribution, and tiering.
Complies with requirement: Do not invent datasets or disaster records;
document the source, license, and timestamp of every external dataset.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, Any, List, Optional
import hashlib
import json
from datetime import datetime, timezone


class DataTier(str, Enum):
    """
    Data Tier Classification:
    - MEASURED: In-situ direct physical sensor observations (e.g. river water level staff gauge).
    - REMOTE_ESTIMATE: Satellite, radar, or numerical weather assimilation products (e.g. Open-Meteo precipitation).
    - MODEL_PREDICTION: Algorithmic output or simulated hazard index (e.g. ML Flood Susceptibility).
    - OFFICIAL_ADVISORY: Government issued bulletin or warning (e.g. NBRO Landslide Early Warning).
    """
    MEASURED = "measured"
    REMOTE_ESTIMATE = "remote_estimate"
    MODEL_PREDICTION = "model_prediction"
    OFFICIAL_ADVISORY = "official_advisory"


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
    validation_status: str = "VERIFIED"

    def to_dict(self) -> Dict[str, Any]:
        """Convert metadata to dictionary representation."""
        data = asdict(self)
        data["tier"] = self.tier.value
        return data


class DataCatalog:
    """Central registry maintaining verified datasets and record integrity."""

    def __init__(self):
        self._registry: Dict[str, DatasetMetadata] = {}
        self._register_default_datasets()

    def _register_default_datasets(self) -> None:
        """Register the verified external and authoritative sources for Kalu Ganga basin."""
        # 1. Open-Meteo Weather API
        self.register(DatasetMetadata(
            id="open-meteo-weather",
            name="Open-Meteo NWP Weather & Soil Moisture",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="Open-Meteo GmbH / DWD / ECMWF assimilation",
            source_url="https://open-meteo.com/",
            license_type="CC-BY 4.0 / Open Data",
            spatial_coverage="Kalu Ganga Basin, Sri Lanka (6.4N-6.95N, 79.9E-80.7E)",
            spatial_resolution="~11 km (0.1 degree grid)",
            temporal_resolution="Hourly and Daily",
            description="Precipitation, rain sum, temperature, and multi-depth soil moisture assimilation for catchment rainfall tracking."
        ))

        # 2. Copernicus DEM GLO-30 / SRTM
        self.register(DatasetMetadata(
            id="copernicus-dem-30m",
            name="Copernicus DEM GLO-30 / SRTM Topography",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="European Space Agency (ESA) / Airbus / NASA",
            source_url="https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
            license_type="Open Access (Public Copernicus License)",
            spatial_coverage="Sri Lanka (South-West Quadrant)",
            spatial_resolution="30 meters",
            temporal_resolution="Static (Topographic Baseline)",
            description="Digital elevation model used to derive slope gradient, aspect, and hydrological flow paths in Kalu Ganga."
        ))

        # 3. NBRO Landslide Alert Framework
        self.register(DatasetMetadata(
            id="nbro-landslide-thresholds",
            name="NBRO Landslide Early Warning Rainfall Criteria",
            tier=DataTier.OFFICIAL_ADVISORY,
            source_organization="National Building Research Organisation (NBRO), Sri Lanka",
            source_url="https://www.nbro.gov.lk/",
            license_type="Official Sri Lanka Public Advisory Data",
            spatial_coverage="Ratnapura and Kalutara Districts",
            spatial_resolution="Divisional Secretariat Division (DSD) level",
            temporal_resolution="24-hour and 1-hour rainfall criteria",
            is_official_warning=True,
            description="Reference landslide rainfall thresholds (Level 1: >=75mm/24h, Level 2: >=100mm/24h, Level 3: >=150mm/24h or >=75mm/1h)."
        ))

        # 4. Irrigation Department River Gauge Stages
        self.register(DatasetMetadata(
            id="irrigation-dept-gauge-stages",
            name="Irrigation Department Kalu Ganga River Gauge Stages",
            tier=DataTier.MEASURED,
            source_organization="Department of Irrigation, Sri Lanka (Hydrology Division)",
            source_url="https://irrigation.gov.lk/",
            license_type="Official Government Hydrological Records",
            spatial_coverage="Kalu Ganga Gauge Network (Ratnapura, Ellagawa, Putupaula, Millakanda, Magura, Kalutara)",
            spatial_resolution="Point Sensor Stations",
            temporal_resolution="Observed staff gauge readings",
            description="Minor, Major, and Critical flood water stage thresholds calibrated to river cross-sections."
        ))

        # 5. GADM / HDX Sri Lanka Administrative Boundaries
        self.register(DatasetMetadata(
            id="hdx-srilanka-admin-boundaries",
            name="Sri Lanka Administrative Boundaries (Districts and DSDs)",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="UN OCHA HDX / Survey Department of Sri Lanka",
            source_url="https://data.humdata.org/dataset/cod-ab-lka",
            license_type="Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO)",
            spatial_coverage="Sri Lanka (Focus on Western & Sabaragamuwa Provinces)",
            spatial_resolution="Vector Polygons",
            temporal_resolution="Static (Version 2020/2023 update)",
            description="Vector boundaries for Ratnapura and Kalutara administrative subdivisions."
        ))

    def register(self, metadata: DatasetMetadata) -> None:
        """Register or update a dataset in the catalog."""
        if not metadata.id or not metadata.name:
            raise ValueError("Dataset id and name are required.")
        if not metadata.source_organization or not metadata.source_url:
            raise ValueError("Dataset source_organization and source_url must be explicitly specified.")
        self._registry[metadata.id] = metadata

    def get(self, dataset_id: str) -> Optional[DatasetMetadata]:
        """Retrieve dataset metadata by id."""
        return self._registry.get(dataset_id)

    def list_datasets(self, tier: Optional[DataTier] = None) -> List[DatasetMetadata]:
        """List registered datasets, optionally filtered by tier."""
        if tier is not None:
            return [d for d in self._registry.values() if d.tier == tier]
        return list(self._registry.values())

    def update_fetch_audit(self, dataset_id: str, raw_payload: bytes, record_count: int) -> DatasetMetadata:
        """
        Record a verified fetch event: computes SHA-256 hash of raw payload
        and updates timestamp and count to ensure complete traceability.
        """
        if dataset_id not in self._registry:
            raise KeyError(f"Dataset '{dataset_id}' is not registered in the catalog.")

        meta = self._registry[dataset_id]
        meta.last_fetched_at = datetime.now(timezone.utc).isoformat()
        meta.data_hash = hashlib.sha256(raw_payload).hexdigest()
        meta.sample_records_count = record_count
        return meta

    def compute_payload_hash(self, payload: Any) -> str:
        """Compute SHA-256 checksum of any serializable payload."""
        if isinstance(payload, bytes):
            return hashlib.sha256(payload).hexdigest()
        encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


# Global Singleton Catalog Instance
global_catalog = DataCatalog()
