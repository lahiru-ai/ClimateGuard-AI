"""
ClimateGuard AI - Official Disaster Warning Information Service (Day 10)
Normalized data model, strict validity/status resolution, duplicate detection,
source registry, and honest filtering for Sri Lankan official disaster bulletins.

IMPORTANT:
- This is an information and awareness module, NOT an official warning issuing system.
- Never fabricates official bulletins or infers missing validity periods.
- Never presents expired or archive-only bulletins as active.
- Preserves original language text without machine-translation replacement.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import urllib.parse

from backend.config import DATA_DIR
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.data_quality import DataQualityValidator


WARNINGS_DATA_DIR = DATA_DIR / "warnings"


class OfficialWarningStatus(str, Enum):
    """Explicit lifecycle status of an official government bulletin."""
    ACTIVE = "active"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"
    UNKNOWN = "unknown"


class WarningVerificationStatus(str, Enum):
    """Verification level of retrieved bulletin content."""
    VERIFIED_OFFICIAL_BULLETIN = "verified_official_bulletin"
    MANUAL_ADMIN_VERIFIED = "manual_admin_verified"
    LISTING_TITLE_ONLY_UNVERIFIED = "listing_title_only_unverified"
    UNVERIFIED = "unverified"


class WarningHazardType(str, Enum):
    FLOOD = "flood"
    LANDSLIDE = "landslide"
    SEVERE_WEATHER = "severe_weather"
    OTHER = "other"


class WarningValidationError(ValueError):
    """Raised when an official warning record fails schema or provenance validation."""


@dataclass(frozen=True)
class OfficialSourceInfo:
    """Metadata for an authoritative Sri Lankan disaster-warning agency."""
    authority_id: str
    authority_name: str
    portal_url: str
    archive_urls: List[str]
    publication_formats: List[str]
    languages_supported: List[str]
    automated_access_status: str
    api_or_rss_endpoints: List[str]
    emergency_contact: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


OFFICIAL_WARNING_SOURCES: List[OfficialSourceInfo] = [
    OfficialSourceInfo(
        authority_id="dmc",
        authority_name="Disaster Management Centre (DMC)",
        portal_url="https://www.dmc.gov.lk/",
        archive_urls=[
            "https://www.dmc.gov.lk/index.php?Itemid=279&lang=en&option=com_dmcreports&report_type_id=8&view=reports",
            "https://www.dmc.gov.lk/index.php?Itemid=276&lang=en&option=com_dmcreports&report_type_id=5&view=reports",
        ],
        publication_formats=["PDF", "HTML"],
        languages_supported=["en", "si", "ta"],
        automated_access_status="Public Joomla report archives (PDFs); RSS hooks present; no official developer JSON API.",
        api_or_rss_endpoints=[],
        emergency_contact="117 (24/7 Toll-Free National Emergency Hotline) / +94 112 136 222",
    ),
    OfficialSourceInfo(
        authority_id="irrigation",
        authority_name="Department of Irrigation (Hydrology Division)",
        portal_url="https://irrigation.gov.lk/web/index.php?lang=en",
        archive_urls=[
            "https://irrigation.gov.lk/web/index.php?Itemid=206&id=35&lang=en&layout=blog&option=com_content&view=category",
        ],
        publication_formats=["PDF", "HTML"],
        languages_supported=["en", "si", "ta"],
        automated_access_status="Public HTML blog category with downloadable PDF notices; no public REST/JSON API documented.",
        api_or_rss_endpoints=[],
        emergency_contact="Hydrology & Disaster Management Unit: +94 112 505 488 / +94 112 590 145",
    ),
    OfficialSourceInfo(
        authority_id="meteo",
        authority_name="Department of Meteorology, Sri Lanka",
        portal_url="https://meteo.gov.lk/",
        archive_urls=["https://was.meteo.gov.lk/"],
        publication_formats=["CAP 1.2 XML", "RSS", "JSON", "PDF"],
        languages_supported=["en", "si", "ta"],
        automated_access_status="Documented Weather Advisory System (was.meteo.gov.lk) with CAP 1.2 RSS feeds and read-only JSON endpoint (rate limits apply).",
        api_or_rss_endpoints=[
            "https://was.meteo.gov.lk/cap/rss.xml",
            "https://was.meteo.gov.lk/cap/{lang}/rss.xml",
            "https://was.meteo.gov.lk/api/warnings?lang={lang}",
        ],
        emergency_contact="+94 112 686 686",
    ),
    OfficialSourceInfo(
        authority_id="nbro",
        authority_name="National Building Research Organisation (NBRO)",
        portal_url="https://www.nbro.gov.lk/",
        archive_urls=[
            "https://www.dmc.gov.lk/index.php?Itemid=276&lang=en&option=com_dmcreports&report_type_id=5&view=reports",
        ],
        publication_formats=["PDF", "HTML"],
        languages_supported=["en", "si", "ta"],
        automated_access_status="Landslide early warnings published by District/DSD as PDF bulletins via NBRO and DMC portals; no public JSON API.",
        api_or_rss_endpoints=[],
        emergency_contact="+94 112 588 946 / DMC Hotline 117",
    ),
]


@dataclass
class OfficialWarningRecord:
    """Normalized official disaster warning record preserving original source & validity."""
    warning_id: str
    issuing_authority: str
    hazard_type: str  # flood | landslide | severe_weather | other
    official_warning_title: str
    warning_reference_number: Optional[str]
    warning_level: Optional[str]
    affected_districts: List[str]
    affected_dsds: List[str]
    affected_river_basins: List[str]
    geographic_scope_level: str  # basin | district | divisional_secretariat | national | unspecified
    issued_timestamp: str
    valid_from_timestamp: Optional[str]
    valid_until_timestamp: Optional[str]
    original_language: str  # en | si | ta
    original_bulletin_url: str
    publication_format: str  # PDF | CAP_XML | HTML | JSON
    retrieval_timestamp: str
    verification_status: str
    source_provenance: str
    original_text: Optional[str] = None
    translations: Dict[str, str] = field(default_factory=dict)
    is_withdrawn: bool = False
    withdrawal_notice_ref: Optional[str] = None
    status: str = OfficialWarningStatus.UNKNOWN.value
    kalu_ganga_relevant: bool = False
    is_sample_fixture: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WarningService:
    """Manages validation, deduplication, status resolution, and querying of official warnings."""

    VALID_AUTHORITIES = {s.authority_name for s in OFFICIAL_WARNING_SOURCES} | {
        "DMC", "NBRO", "Department of Irrigation", "Department of Meteorology"
    }
    VALID_LANGUAGES = {"en", "si", "ta"}
    VALID_SCOPES = {"basin", "district", "divisional_secretariat", "national", "unspecified"}

    def __init__(self, warnings_dir: Optional[Path] = None):
        self.warnings_dir = warnings_dir or WARNINGS_DATA_DIR
        self.validator = DataQualityValidator()

    def _validate_url(self, url: str) -> str:
        if not url or not isinstance(url, str):
            raise WarningValidationError("original_bulletin_url is required.")
        parsed = urllib.parse.urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise WarningValidationError(f"Invalid source URL: {url!r}")
        return url.strip()

    def resolve_warning_status(
        self,
        record: OfficialWarningRecord,
        reference_time: Optional[datetime] = None,
    ) -> OfficialWarningStatus:
        """
        Determine explicit warning status without ever inferring missing validity
        or treating archive-only / unverified items as active.
        """
        if record.is_withdrawn:
            return OfficialWarningStatus.WITHDRAWN

        if not record.valid_until_timestamp:
            return OfficialWarningStatus.UNKNOWN

        ref = reference_time or datetime.now(COLOMBO_TZ)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=COLOMBO_TZ)
        else:
            ref = ref.astimezone(COLOMBO_TZ)

        valid_until_dt = self.validator.parse_and_normalize_timestamp(record.valid_until_timestamp)
        if ref > valid_until_dt:
            return OfficialWarningStatus.EXPIRED

        if record.valid_from_timestamp:
            valid_from_dt = self.validator.parse_and_normalize_timestamp(record.valid_from_timestamp)
            if ref < valid_from_dt:
                return OfficialWarningStatus.UNKNOWN

        if record.verification_status in (
            WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
            WarningVerificationStatus.MANUAL_ADMIN_VERIFIED.value,
        ):
            return OfficialWarningStatus.ACTIVE

        return OfficialWarningStatus.UNKNOWN

    def _compute_kalu_ganga_relevance(self, rec: OfficialWarningRecord) -> bool:
        """True only when official bulletin explicitly names Kalu/Kuda Ganga or Ratnapura/Kalutara."""
        basins_low = {b.lower() for b in rec.affected_river_basins}
        districts_low = {d.lower() for d in rec.affected_districts}
        return (
            any("kalu ganga" in b or "kuda ganga" in b for b in basins_low)
            or "ratnapura" in districts_low
            or "kalutara" in districts_low
        )

    def validate_and_normalize(
        self,
        raw: Dict[str, Any],
        reference_time: Optional[datetime] = None,
    ) -> OfficialWarningRecord:
        """Validate a raw official warning dictionary and compute its status."""
        wid = str(raw.get("warning_id", "")).strip()
        if not wid:
            raise WarningValidationError("warning_id is required.")

        authority = str(raw.get("issuing_authority", "")).strip()
        if authority not in self.VALID_AUTHORITIES:
            raise WarningValidationError(f"Unrecognized issuing_authority: {authority!r}")

        try:
            hazard = WarningHazardType(str(raw.get("hazard_type", "")).strip().lower()).value
        except ValueError as e:
            raise WarningValidationError(f"Invalid hazard_type: {raw.get('hazard_type')!r}") from e

        title = str(raw.get("official_warning_title", "")).strip()
        if not title:
            raise WarningValidationError("official_warning_title is required.")

        lang = str(raw.get("original_language", "")).strip().lower()
        if lang not in self.VALID_LANGUAGES:
            raise WarningValidationError(f"Invalid original_language: {lang!r}")

        scope = str(raw.get("geographic_scope_level", "unspecified")).strip().lower()
        if scope not in self.VALID_SCOPES:
            raise WarningValidationError(f"Invalid geographic_scope_level: {scope!r}")

        url = self._validate_url(raw.get("original_bulletin_url", ""))
        issued_dt = self.validator.parse_and_normalize_timestamp(raw.get("issued_timestamp"))
        retrieval_dt = self.validator.parse_and_normalize_timestamp(raw.get("retrieval_timestamp"))

        vf_raw = raw.get("valid_from_timestamp")
        vu_raw = raw.get("valid_until_timestamp")
        vf_iso = self.validator.parse_and_normalize_timestamp(vf_raw).isoformat() if vf_raw else None
        vu_iso = self.validator.parse_and_normalize_timestamp(vu_raw).isoformat() if vu_raw else None

        try:
            v_status = WarningVerificationStatus(
                str(raw.get("verification_status", WarningVerificationStatus.UNVERIFIED.value)).strip().lower()
            ).value
        except ValueError as e:
            raise WarningValidationError(f"Invalid verification_status: {raw.get('verification_status')!r}") from e

        provenance = str(raw.get("source_provenance", "")).strip()
        if not provenance:
            raise WarningValidationError("source_provenance is required.")

        rec = OfficialWarningRecord(
            warning_id=wid,
            issuing_authority=authority,
            hazard_type=hazard,
            official_warning_title=title,
            warning_reference_number=raw.get("warning_reference_number"),
            warning_level=raw.get("warning_level"),
            affected_districts=list(raw.get("affected_districts") or []),
            affected_dsds=list(raw.get("affected_dsds") or []),
            affected_river_basins=list(raw.get("affected_river_basins") or []),
            geographic_scope_level=scope,
            issued_timestamp=issued_dt.isoformat(),
            valid_from_timestamp=vf_iso,
            valid_until_timestamp=vu_iso,
            original_language=lang,
            original_bulletin_url=url,
            publication_format=str(raw.get("publication_format", "PDF")),
            retrieval_timestamp=retrieval_dt.isoformat(),
            verification_status=v_status,
            source_provenance=provenance,
            original_text=raw.get("original_text"),
            translations=dict(raw.get("translations") or {}),
            is_withdrawn=bool(raw.get("is_withdrawn", False)),
            withdrawal_notice_ref=raw.get("withdrawal_notice_ref"),
            is_sample_fixture=bool(raw.get("is_sample_fixture", False)),
        )
        rec.status = self.resolve_warning_status(rec, reference_time=reference_time).value
        rec.kalu_ganga_relevant = self._compute_kalu_ganga_relevance(rec)
        return rec

    def deduplicate_records(
        self,
        records: List[OfficialWarningRecord],
    ) -> Tuple[List[OfficialWarningRecord], int]:
        """Deduplicate official bulletins by (authority, ref_no) or (authority, url, issued_timestamp)."""
        seen: Dict[Tuple[str, str, str], OfficialWarningRecord] = {}
        dup_count = 0
        for rec in records:
            if rec.warning_reference_number:
                key = (rec.issuing_authority, "REF", rec.warning_reference_number)
            else:
                key = (rec.issuing_authority, rec.original_bulletin_url, rec.issued_timestamp)

            if key in seen:
                dup_count += 1
            else:
                seen[key] = rec
        return list(seen.values()), dup_count

    def load_verified_records(self, reference_time: Optional[datetime] = None) -> List[OfficialWarningRecord]:
        """
        Load verified official warning bulletins from data/warnings/verified_bulletins.json if present.
        Returns an empty list [] if no verified file exists (never fabricates warnings).
        """
        target = self.warnings_dir / "verified_bulletins.json"
        if not target.exists():
            return []
        with open(target, "r", encoding="utf-8") as f:
            raw_list = json.load(f)
        if not isinstance(raw_list, list):
            raise WarningValidationError("verified_bulletins.json must contain a JSON list.")
        normalized = [self.validate_and_normalize(item, reference_time=reference_time) for item in raw_list]
        deduped, _ = self.deduplicate_records(normalized)
        return deduped

    def filter_warnings(
        self,
        records: List[OfficialWarningRecord],
        hazard_type: Optional[str] = None,
        issuing_authority: Optional[str] = None,
        district: Optional[str] = None,
        river_basin: Optional[str] = None,
        status: Optional[str] = None,
        issue_date: Optional[str] = None,
    ) -> List[OfficialWarningRecord]:
        """Filter warnings and sort Kalu Ganga-relevant records first, then newest issued_timestamp."""
        out: List[OfficialWarningRecord] = []
        for r in records:
            if hazard_type and r.hazard_type.lower() != hazard_type.strip().lower():
                continue
            if issuing_authority and issuing_authority.strip().lower() not in r.issuing_authority.lower():
                continue
            if district and not any(district.strip().lower() == d.lower() for d in r.affected_districts):
                continue
            if river_basin and not any(river_basin.strip().lower() in b.lower() for b in r.affected_river_basins):
                continue
            if status and r.status.lower() != status.strip().lower():
                continue
            if issue_date and not r.issued_timestamp.startswith(issue_date.strip()):
                continue
            out.append(r)

        out.sort(key=lambda x: (not x.kalu_ganga_relevant, x.issued_timestamp), reverse=False)
        return out

    def summarize(self, records: List[OfficialWarningRecord]) -> Dict[str, Any]:
        """Compute status counts and source metadata without inventing active warnings."""
        counts = {
            OfficialWarningStatus.ACTIVE.value: 0,
            OfficialWarningStatus.EXPIRED.value: 0,
            OfficialWarningStatus.WITHDRAWN.value: 0,
            OfficialWarningStatus.UNKNOWN.value: 0,
        }
        for r in records:
            counts[r.status] = counts.get(r.status, 0) + 1

        latest_retrieval = max((r.retrieval_timestamp for r in records), default=None)
        return {
            "total_records": len(records),
            "status_counts": counts,
            "kalu_ganga_relevant_count": sum(1 for r in records if r.kalu_ganga_relevant),
            "latest_retrieval_timestamp": latest_retrieval,
            "emergency_hotline": "117 (Sri Lanka DMC)",
            "official_sources_count": len(OFFICIAL_WARNING_SOURCES),
            "note": (
                "No verified official bulletins currently stored locally. Consult the linked official Sri Lankan authorities."
                if not records
                else "Official bulletins are displayed verbatim from verified sources."
            ),
        }
