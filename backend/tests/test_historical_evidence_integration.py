import json
from datetime import date, timedelta

from backend.src.features.historical_evidence_integration import (
    OUTPUT_EVIDENCE_JSON,
    build_spatial_evidence_dataset,
    load_chirps_feature_csv,
    CHIRPS_RNL_CSV,
)


class TestHistoricalEvidenceIntegration:
    @classmethod
    def setup_class(cls):
        cls.dataset = build_spatial_evidence_dataset()
        cls.summary = cls.dataset["summary"]
        cls.records = cls.dataset["records"]
        cls.rnl_map = load_chirps_feature_csv(CHIRPS_RNL_CSV)

    def test_total_counts_and_reproducibility(self):
        assert self.summary["total_records"] == 2300
        assert sum(self.summary["evidence_classification_counts"].values()) == 2300
        assert self.summary["spatially_eligible_nondup_valid_date_count"] == 1014
        assert self.summary["eligible_rnl_full_14d_count"] == 1006
        assert self.summary["eligible_sat_full_14d_count"] == 950

        # Reproducibility against exported JSON
        exported = json.loads(OUTPUT_EVIDENCE_JSON.read_text(encoding="utf-8"))
        assert exported["summary"] == self.summary

    def test_window_definitions_exclude_event_date_from_antecedent(self):
        # Pick a coordinate-verified record (e.g. LA2007 on 2007-12-25)
        coord_recs = [
            r
            for r in self.records
            if r["evidence_classification"] == "COORDINATE_VERIFIED_RAINFALL_AVAILABLE"
        ]
        assert len(coord_recs) == 6
        sample = coord_recs[0]
        ev_d = sample["event_date"]
        rnl_ev = sample["rnl_rainfall_evidence"]
        assert rnl_ev["event_date_included_for_event_day"] is True
        assert rnl_ev["event_date_excluded_for_antecedent_windows"] is True

        # Verify prev_1d == R(t - 1) and prev_3d == sum(R(t-3..t-1))
        d_obj = date.fromisoformat(ev_d)
        expected_prev_1d = self.rnl_map[(d_obj - timedelta(days=1)).isoformat()]["daily_rain_mm"]
        expected_prev_3d = sum(
            self.rnl_map[(d_obj - timedelta(days=k)).isoformat()]["daily_rain_mm"]
            for k in (1, 2, 3)
        )
        assert rnl_ev["event_date_rain_mm"] == self.rnl_map[ev_d]["daily_rain_mm"]
        assert rnl_ev["prev_1d_rain_mm"] == expected_prev_1d
        assert abs(rnl_ev["prev_3d_rain_mm"] - expected_prev_3d) < 1e-3

    def test_rnl_sat_separation_and_missing_data_preserved(self):
        # Pre-1981 eligible records must have None for rnl and sat, and be marked INCOMPLETE
        incomplete = [
            r
            for r in self.records
            if r["evidence_classification"] == "ADMIN_LOCALITY_VERIFIED_RAINFALL_INCOMPLETE"
        ]
        assert len(incomplete) == 8
        for r in incomplete:
            assert r["rnl_rainfall_evidence"]["full_14d_window_available"] is False
            assert r["rnl_rainfall_evidence"]["prev_14d_rain_mm"] is None
            assert r["sat_rainfall_evidence"]["full_14d_window_available"] is False
            assert r["sat_rainfall_evidence"]["prev_14d_rain_mm"] is None

    def test_boundary_intersection_duplicates_and_exclusions(self):
        boundary_unc = [
            r
            for r in self.records
            if r["evidence_classification"] == "BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE"
        ]
        assert len(boundary_unc) == 123
        assert all(
            r["candidate_basin_intersection_status"] == "INTERSECTS_CANDIDATE_BASIN_BOUNDARY"
            for r in boundary_unc
        )

        dups = [
            r
            for r in self.records
            if r["evidence_classification"] == "DUPLICATE_EXCLUDED"
        ]
        assert len(dups) == 6
        assert all(r["rnl_rainfall_evidence"] is None for r in dups)

        invalid = [
            r
            for r in self.records
            if r["evidence_classification"] == "INVALID_DATE_EXCLUDED"
        ]
        assert len(invalid) == 2

        outside = [
            r
            for r in self.records
            if r["evidence_classification"] == "OUTSIDE_CANDIDATE_BASIN"
        ]
        assert len(outside) == 289
        assert all(r["rnl_rainfall_evidence"] is None for r in outside)
