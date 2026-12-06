import json

import pytest

from backend.src.features.historical_dataset_analysis import (
    ANALYSIS_SUMMARY_JSON,
    compute_descriptive_stats,
    run_historical_dataset_analysis,
)


class TestHistoricalDatasetAnalysis:
    @classmethod
    def setup_class(cls):
        cls.summary = run_historical_dataset_analysis()

    def test_descriptive_stats_against_independent_calculation(self):
        # Independent hand-calculated example with None preservation
        vals = [10.0, None, 20.0, 30.0, 40.0, None]
        stats = compute_descriptive_stats(vals)
        assert stats["total_records"] == 6
        assert stats["valid_count"] == 4
        assert stats["missing_count"] == 2
        assert stats["missing_pct"] == 33.33
        assert stats["mean"] == 25.0
        assert stats["p50"] == 25.0
        assert stats["min"] == 10.0
        assert stats["max"] == 40.0
        assert stats["std"] == pytest.approx(12.9099, abs=1e-3)

        # All-missing preserves None (never coerced to 0.0)
        all_none = compute_descriptive_stats([None, None])
        assert all_none["valid_count"] == 0
        assert all_none["mean"] is None
        assert all_none["p50"] is None

    def test_inventory_spatial_and_temporal_counts(self):
        inv = self.summary["inventory"]
        assert inv["desinventar_total_records"] == 2300
        assert inv["desinventar_valid_date_records"] == 2298
        assert inv["desinventar_eligible_records"] == 1014
        assert inv["chirps_rnl_rows"] == 16740
        assert inv["chirps_sat_rows"] == 10531
        assert sum(inv["spatial_confidence_counts"].values()) == 2300
        assert sum(inv["evidence_classification_counts"].values()) == 2300
        assert inv["missing_fields"]["invalid_dates"] == 2
        assert inv["missing_fields"]["duplicate_flagged"] == 6

        ind = self.summary["temporal_analysis"]["independence_audit"]
        assert ind["all_datacard_rows"] == 2298
        assert ind["all_unique_date_event_episodes"] == 677
        assert ind["eligible_datacard_rows"] == 1014
        assert ind["eligible_unique_date_event_episodes"] == 293

    def test_separate_rnl_and_sat_and_missingness(self):
        ra = self.summary["rainfall_analysis"]["eligible_overall"]
        rnl_ev = ra["rnl"]["event_date_rain_mm"]
        sat_ev = ra["sat"]["event_date_rain_mm"]
        assert rnl_ev["valid_count"] == 1006
        assert rnl_ev["missing_count"] == 8
        assert sat_ev["valid_count"] == 950
        assert sat_ev["missing_count"] == 64
        # RNL and SAT are distinct series with different means/medians
        assert rnl_ev["mean"] != sat_ev["mean"]
        assert rnl_ev["p50"] != sat_ev["p50"]

    def test_evidence_quality_comparisons_and_deterministic_reproducibility(self):
        eq = self.summary["evidence_quality_comparisons"]
        assert eq["COORDINATE_VERIFIED_RAINFALL_AVAILABLE"]["count"] == 6
        assert eq["ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE"]["count"] == 877
        assert eq["BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE"]["count"] == 123

        # Deterministic match against exported JSON
        exported = json.loads(ANALYSIS_SUMMARY_JSON.read_text(encoding="utf-8"))
        assert exported == self.summary
