import json
from pathlib import Path

from backend.config import BASE_DIR

REGISTER_PATH = (
    BASE_DIR / "data" / "manifests" / "institutional-ground-truth-request-register.json"
)
TRACKER_PATH = (
    BASE_DIR / "docs" / "research" / "institutional-ground-truth-acquisition-tracker.md"
)


class TestInstitutionalGroundTruthTracker:
    @classmethod
    def setup_class(cls):
        cls.register = json.loads(REGISTER_PATH.read_text(encoding="utf-8"))
        cls.requests = cls.register["requests"]
        cls.transitions = cls.register["allowed_status_transitions"]

    def test_all_three_institutions_exist_and_start_not_submitted(self):
        institutions = {r["institution"] for r in self.requests}
        assert institutions == {
            "Department of Irrigation, Sri Lanka",
            "Department of Meteorology, Sri Lanka",
            "National Building Research Organisation (NBRO)",
        }
        assert len(self.requests) == 3
        for r in self.requests:
            assert r["current_submission_status"] == "NOT_SUBMITTED"
            assert r["response_status"] == "NOT_SUBMITTED"
            assert r["data_received_status"] == "NOT_RECEIVED"
            assert r["dataset_validation_status"] == "NOT_APPLICABLE"

    def test_no_invented_dates_channels_or_reference_numbers(self):
        for r in self.requests:
            assert r["submission_date"] is None
            assert r["submission_channel"] is None
            assert r["official_reference_number"] is None
            assert r["follow_up_date"] is None
            assert len(r["outstanding_information"]) > 0

    def test_all_document_paths_resolve(self):
        assert TRACKER_PATH.exists()
        for r in self.requests:
            for key in (
                "request_document_path",
                "requirements_register_path",
                "checklist_path",
                "quality_review_path",
            ):
                target = BASE_DIR / r[key]
                assert target.exists(), f"Missing path for {r['request_id']} ({key}): {target}"

    def test_status_transitions_valid_and_enforce_received_not_validated(self):
        sub_t = self.transitions["submission_status"]
        assert "SUBMITTED" in sub_t["NOT_SUBMITTED"]

        val_t = self.transitions["dataset_validation_status"]
        # Cannot jump directly from NOT_APPLICABLE or RECEIVED_NOT_VALIDATED to VALIDATED
        assert "VALIDATED" not in val_t["NOT_APPLICABLE"]
        assert "VALIDATED" not in val_t["RECEIVED_NOT_VALIDATED"]
        assert val_t["NOT_APPLICABLE"] == ["RECEIVED_NOT_VALIDATED"]
        assert "QA_IN_PROGRESS" in val_t["RECEIVED_NOT_VALIDATED"]
        assert "VALIDATED" in val_t["QA_IN_PROGRESS"]
