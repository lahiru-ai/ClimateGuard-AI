import json

from backend.src.features.desinventar_event_consolidation import (
    OUTPUT_GROUPING_JSON,
    build_event_consolidation_research,
)


class TestDesInventarEventConsolidation:
    @classmethod
    def setup_class(cls):
        cls.res = build_event_consolidation_research()
        cls.summary = cls.res["summary"]
        cls.groups = cls.res["groups"]

    def test_exact_reproduction_of_counts_and_record_conservation(self):
        assert self.summary["total_source_records"] == 2300
        assert self.summary["total_grouped_records"] == 2300
        assert self.summary["valid_date_records"] == 2298
        assert self.summary["invalid_date_records"] == 2
        assert self.summary["total_unique_date_event_episodes_all"] == 677
        assert self.summary["total_unique_date_event_episodes_eligible"] == 293

        all_indices = [idx for g in self.groups for idx in g["record_indices"]]
        assert len(all_indices) == 2300
        assert len(set(all_indices)) == 2300

    def test_serial_code_integrity_and_multi_serial_episodes(self):
        sa = self.summary["serial_audit"]
        assert sa["total_unique_serials_valid_dates"] == 306
        assert sa["total_unique_serials_eligible"] == 63
        assert sa["missing_serial_records"] == 0
        assert sa["singleton_serials"] == 239
        assert sa["reused_multi_row_serials"] == 67
        assert sa["serials_spanning_multiple_dates"] == 61
        assert sa["serials_spanning_multiple_event_types"] == 0
        assert sa["serials_spanning_multiple_districts"] == 39
        assert sa["episodes_with_multiple_serials"] == 31

    def test_grouping_consistency_duplicates_and_unresolved(self):
        counts = self.summary["proposed_group_confidence_counts"]
        assert counts == {
            "UNRESOLVED": 2,
            "CONFIRMED_SOURCE_LINK": 446,
            "POSSIBLE_SHARED_EVENT": 182,
            "SAME_DATE_TYPE_ONLY": 52,
        }
        assert sum(counts.values()) == 682

        dup_groups = [
            g for g in self.groups if g["grouping_subtype"] == "exact_impact_signature_duplicate_link"
        ]
        assert len(dup_groups) == 3
        assert sum(g["record_count"] for g in dup_groups) == 6
        assert all(g["confidence_classification"] == "CONFIRMED_SOURCE_LINK" for g in dup_groups)

        unres = [g for g in self.groups if g["confidence_classification"] == "UNRESOLVED"]
        assert len(unres) == 2

    def test_spatial_preservation_no_fabricated_coords_and_determinism(self):
        non_null_coords = sum(
            1
            for g in self.groups
            for c in g["original_coordinates_preserved"]
            if c.get("latitude") is not None
        )
        assert non_null_coords == 13

        # Spatial classes preserved on every group
        for g in self.groups:
            assert len(g["spatial_confidence_classes"]) >= 1
            assert len(g["evidence_classifications"]) >= 1

        exported = json.loads(OUTPUT_GROUPING_JSON.read_text(encoding="utf-8"))
        assert exported == self.res
