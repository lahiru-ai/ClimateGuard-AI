"""
Unit & API tests for Day 10 Official Disaster Warning Information Centre.
All sample bulletins are explicitly flagged is_sample_fixture=True and are
NEVER presented as actual active Sri Lankan warnings.
"""

from datetime import datetime, timedelta
import json
import tempfile
import unittest
from pathlib import Path

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.services.warning_service import (
    OfficialWarningStatus,
    WarningService,
    WarningValidationError,
    WarningVerificationStatus,
)
from backend.tests.test_api_v1 import _asgi_request


class TestWarningCentre(unittest.TestCase):
    """Test suite for OfficialWarningRecord, status resolution, deduplication, and API endpoints."""

    def setUp(self):
        self.now = datetime(2026, 11, 25, 19, 0, tzinfo=COLOMBO_TZ)
        self.service = WarningService()

    def _sample_raw(self, **overrides):
        base = {
            "warning_id": "SAMPLE-DMC-001",
            "issuing_authority": "Disaster Management Centre (DMC)",
            "hazard_type": "flood",
            "official_warning_title": "Sample Kalu Ganga Flood Advisory (Test Fixture)",
            "warning_reference_number": "DMC/FL/2026/TEST-01",
            "warning_level": "Sample Level",
            "affected_districts": ["Ratnapura"],
            "affected_dsds": ["Ratnapura"],
            "affected_river_basins": ["Kalu Ganga"],
            "geographic_scope_level": "basin",
            "issued_timestamp": (self.now - timedelta(hours=2)).isoformat(),
            "valid_from_timestamp": (self.now - timedelta(hours=2)).isoformat(),
            "valid_until_timestamp": (self.now + timedelta(hours=10)).isoformat(),
            "original_language": "si",
            "original_text": "කළු ගඟ ජල මට්ටම පිළිබඳ ආදර්ශ නිවේදනය",
            "original_bulletin_url": "https://www.dmc.gov.lk/index.php?Itemid=279&lang=en&option=com_dmcreports&report_type_id=8&view=reports",
            "publication_format": "PDF",
            "retrieval_timestamp": self.now.isoformat(),
            "verification_status": WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
            "source_provenance": "SAMPLE_FIXTURE_FOR_UNIT_TEST",
            "is_sample_fixture": True,
        }
        base.update(overrides)
        return base

    def test_active_expired_withdrawn_and_unknown_statuses(self):
        """Verify explicit status lifecycle: active, expired, withdrawn, and unknown."""
        # Active verified bulletin within validity window
        rec_active = self.service.validate_and_normalize(self._sample_raw(), reference_time=self.now)
        self.assertEqual(rec_active.status, OfficialWarningStatus.ACTIVE.value)
        self.assertTrue(rec_active.kalu_ganga_relevant)
        self.assertEqual(rec_active.original_language, "si")

        # Expired archive bulletin (must NOT be active)
        rec_exp = self.service.validate_and_normalize(
            self._sample_raw(
                warning_id="SAMPLE-EXP",
                valid_until_timestamp=(self.now - timedelta(hours=1)).isoformat(),
            ),
            reference_time=self.now,
        )
        self.assertEqual(rec_exp.status, OfficialWarningStatus.EXPIRED.value)

        # Withdrawn bulletin
        rec_withdrawn = self.service.validate_and_normalize(
            self._sample_raw(
                warning_id="SAMPLE-WD",
                is_withdrawn=True,
                withdrawal_notice_ref="DMC/WD/2026/01",
            ),
            reference_time=self.now,
        )
        self.assertEqual(rec_withdrawn.status, OfficialWarningStatus.WITHDRAWN.value)

        # Unknown validity (missing valid_until_timestamp -> never inferred!)
        rec_no_valid = self.service.validate_and_normalize(
            self._sample_raw(warning_id="SAMPLE-NOVAL", valid_until_timestamp=None),
            reference_time=self.now,
        )
        self.assertEqual(rec_no_valid.status, OfficialWarningStatus.UNKNOWN.value)

        # Listing title only unverified -> must remain UNKNOWN
        rec_title_only = self.service.validate_and_normalize(
            self._sample_raw(
                warning_id="SAMPLE-TITLE",
                verification_status=WarningVerificationStatus.LISTING_TITLE_ONLY_UNVERIFIED.value,
            ),
            reference_time=self.now,
        )
        self.assertEqual(rec_title_only.status, OfficialWarningStatus.UNKNOWN.value)

    def test_validation_rejects_bad_authority_hazard_and_urls(self):
        """Reject unrecognized authorities, hazards, and invalid source URLs."""
        with self.assertRaises(WarningValidationError):
            self.service.validate_and_normalize(self._sample_raw(issuing_authority="Unofficial Blog"))
        with self.assertRaises(WarningValidationError):
            self.service.validate_and_normalize(self._sample_raw(hazard_type="tsunami_fake"))
        with self.assertRaises(WarningValidationError):
            self.service.validate_and_normalize(self._sample_raw(original_bulletin_url="ftp://invalid-url"))

    def test_duplicate_detection_and_filters(self):
        """Deduplicate identical reference numbers and filter by district, basin, and status."""
        r1 = self.service.validate_and_normalize(self._sample_raw(), reference_time=self.now)
        r2 = self.service.validate_and_normalize(self._sample_raw(warning_id="SAMPLE-DUP"), reference_time=self.now)
        r3 = self.service.validate_and_normalize(
            self._sample_raw(
                warning_id="SAMPLE-KAL-LS",
                issuing_authority="National Building Research Organisation (NBRO)",
                hazard_type="landslide",
                warning_reference_number="NBRO/LS/2026/02",
                affected_districts=["Kalutara"],
                affected_river_basins=[],
                geographic_scope_level="district",
            ),
            reference_time=self.now,
        )

        deduped, dup_count = self.service.deduplicate_records([r1, r2, r3])
        self.assertEqual(dup_count, 1)
        self.assertEqual(len(deduped), 2)

        by_basin = self.service.filter_warnings(deduped, river_basin="Kalu Ganga")
        self.assertEqual(len(by_basin), 1)
        self.assertEqual(by_basin[0].warning_id, "SAMPLE-DMC-001")

        by_district = self.service.filter_warnings(deduped, district="Kalutara")
        self.assertEqual(len(by_district), 1)
        self.assertEqual(by_district[0].hazard_type, "landslide")

    def test_missing_records_returns_empty_honestly(self):
        """When no verified_bulletins.json exists, service returns [] without inventing warnings."""
        with tempfile.TemporaryDirectory() as tmpdir:
            svc = WarningService(warnings_dir=Path(tmpdir))
            self.assertEqual(svc.load_verified_records(), [])

    def test_warnings_api_endpoints(self):
        """Verify /warnings, /warnings/summary, /warnings/sources, and /warnings/{id} 404."""
        sc_sum, _, b_sum = _asgi_request("GET", "/api/v1/warnings/summary")
        self.assertEqual(sc_sum, 200)
        d_sum = json.loads(b_sum)
        self.assertEqual(d_sum["total_records"], 0)
        self.assertIn("117", d_sum["emergency_hotline"])

        sc_src, _, b_src = _asgi_request("GET", "/api/v1/warnings/sources")
        self.assertEqual(sc_src, 200)
        d_src = json.loads(b_src)
        self.assertEqual(len(d_src["sources"]), 4)

        sc_list, _, b_list = _asgi_request("GET", "/api/v1/warnings")
        self.assertEqual(sc_list, 200)
        d_list = json.loads(b_list)
        self.assertEqual(d_list["total_returned"], 0)
        self.assertEqual(d_list["warnings"], [])

        sc_404, _, _ = _asgi_request("GET", "/api/v1/warnings/NON_EXISTENT")
        self.assertEqual(sc_404, 404)


if __name__ == "__main__":
    unittest.main()
