"""
ClimateGuard AI - Grounded Context Retriever (Day 12)
Retrieves real platform state from existing services (WarningService, AssessmentService,
HistoricalBaselinePipeline, and config) without inventing missing values or exposing
private per-user notification data.
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, List

from backend.config import KALU_GANGA_BBOX, NBRO_THRESHOLDS
from backend.src.data.historical_baseline import HistoricalBaselinePipeline
from backend.src.services.assessment_service import AssessmentService
from backend.src.services.warning_service import OFFICIAL_WARNING_SOURCES, WarningService


@dataclass
class SourceReference:
    """Source citation attached to assistant responses."""
    title: str
    data_category: str  # official_warning | observed | satellite_estimated | model_estimated | historical_event_record | unavailable
    url_or_path: str
    status: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AssistantContextRetriever:
    """Builds grounded context from verified platform services."""

    def __init__(self):
        self.warning_service = WarningService()
        self.assessment_service = AssessmentService()
        self.baseline_pipeline = HistoricalBaselinePipeline()

    def retrieve_context(self) -> Dict[str, Any]:
        """Retrieve current warnings, data availability, NBRO reference criteria, and limitations."""
        warnings = self.warning_service.load_verified_records()
        warning_summary = self.warning_service.summarize(warnings)
        data_avail = self.assessment_service.get_data_availability()
        baseline_manifest = self.baseline_pipeline.build_baseline_manifest()

        sources: List[SourceReference] = [
            SourceReference(
                title="Official Sri Lankan Disaster Warning Directory (DMC, Irrigation, Met Dept, NBRO)",
                data_category="official_warning",
                url_or_path="https://www.dmc.gov.lk/",
                status=f"{warning_summary['total_records']} verified local bulletins stored",
            ),
            SourceReference(
                title="NBRO Reference Rainfall Criteria (Informational Thresholds)",
                data_category="official_warning",
                url_or_path="https://www.nbro.gov.lk/",
                status="available (reference thresholds only)",
            ),
            SourceReference(
                title="Kalu Ganga Approximate Study-Area GeoJSON",
                data_category="model_estimated",
                url_or_path="data/geo/kalu_ganga_basin.geojson",
                status="unverified schematic AOI placeholder (is_verified_watershed=False)",
            ),
            SourceReference(
                title="Copernicus DEM GLO-30 & Historical Rainfall/Disaster Archives",
                data_category="unavailable",
                url_or_path="data/historical/",
                status="unavailable (not yet downloaded locally)",
            ),
        ]

        return {
            "study_area": {
                "name": "Selected areas of Kalu Ganga Basin (Ratnapura & Kalutara)",
                "bbox_wgs84": [
                    KALU_GANGA_BBOX.min_lon,
                    KALU_GANGA_BBOX.min_lat,
                    KALU_GANGA_BBOX.max_lon,
                    KALU_GANGA_BBOX.max_lat,
                ],
                "is_verified_watershed": False,
            },
            "official_warnings": {
                "summary": warning_summary,
                "records": [w.to_dict() for w in warnings[:5]],
                "authorities": [s.to_dict() for s in OFFICIAL_WARNING_SOURCES],
            },
            "data_availability": {
                "locally_available_count": len(data_avail["locally_available_datasets"]),
                "missing_datasets": [m["name"] for m in data_avail["missing_datasets"]],
                "historical_rainfall_files": baseline_manifest.rainfall_files_found,
                "historical_disaster_files": baseline_manifest.disaster_record_files_found,
            },
            "nbro_reference_criteria": {
                "level_1": ">75 mm in 24 hours",
                "level_2": ">100 mm in 24 hours",
                "level_3": ">150 mm in 24 hours OR >75 mm in 1 hour",
                "note": "Informational reference only; not an official warning or probability.",
            },
            "sources_used": [s.to_dict() for s in sources],
        }
