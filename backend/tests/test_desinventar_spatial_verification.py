from backend.src.features.desinventar_spatial_verification import (
    verify_desinventar_spatial_records,
)


class TestDesInventarSpatialVerification:
    @classmethod
    def setup_class(cls):
        cls.result = verify_desinventar_spatial_records()
        cls.summary = cls.result["summary"]
        cls.records = cls.result["records"]

    def test_total_record_count_and_no_fabricated_coordinates(self):
        assert self.summary["total_records"] == 2300
        assert len(self.records) == 2300
        counts = self.summary["confidence_classification_counts"]
        assert sum(counts.values()) == 2300

        # Only the original 13 records may have non-null coordinates
        with_coords = [
            r
            for r in self.records
            if r["original_coordinates"]["latitude"] is not None
        ]
        assert len(with_coords) == 13
        for r in self.records:
            assert "source_attributes" in r
            assert "original_record_id" in r

    def test_exact_administrative_matches_and_polygon_caveat(self):
        verified_adm = [
            r
            for r in self.records
            if r["confidence_classification"] == "VERIFIED_ADMINISTRATIVE_LOCALITY"
        ]
        assert len(verified_adm) == 1014
        for r in verified_adm[:20]:
            assert r["matched_administrative_unit"]["adm4_gn_pcode"] is not None
            assert r["match_method"] == "exact_adm4_within_dsd"
            assert "polygon != exact event coordinate" in r["verification_evidence"]
            assert r["exclusion_reason"] is not None

    def test_transliteration_and_ambiguous_matches_never_auto_verified(self):
        ambiguous = [
            r
            for r in self.records
            if r["confidence_classification"] == "AMBIGUOUS_LOCALITY"
        ]
        assert len(ambiguous) == 373
        methods = {r["match_method"] for r in ambiguous}
        assert "multi_locality_string" in methods
        assert "directional_subdivision_ambiguous" in methods
        assert "transliteration_candidate_requires_review" in methods
        assert "fuzzy_candidate_requires_review" in methods

        # DSD transliteration aliases (e.g. Mathugama -> Matugama) still match ADM3 cleanly
        dsd_translit = [
            r
            for r in self.records
            if r["matched_administrative_unit"]["dsd_match_method"] == "normalized_transliteration_adm3"
        ]
        assert len(dsd_translit) > 0

    def test_duplicate_records_and_missing_locality_names(self):
        dups = [r for r in self.records if r["duplicate_review_flag"]]
        assert len(dups) == 6
        assert all("duplicate_review_flag" in (r["exclusion_reason"] or "") for r in dups)

        admin_only = [
            r
            for r in self.records
            if r["confidence_classification"] == "ADMINISTRATIVE_ONLY"
        ]
        assert len(admin_only) == 483
        assert all(
            not (r["original_location_description"] or "").strip()
            for r in admin_only
        )

    def test_crossing_dsds_and_outside_basin_records(self):
        crossing = self.summary["dsds_crossing_candidate_basin_boundary"]
        assert len(crossing) == 18
        assert "Ratnapura: Ratnapura" in crossing
        assert "Kalutara: Kalutara" in crossing

        outside = [
            r
            for r in self.records
            if r["confidence_classification"] == "VERIFIED_OUTSIDE_CANDIDATE_BASIN"
        ]
        assert len(outside) == 290
        pt_outside = [
            r
            for r in outside
            if r["candidate_basin_intersection_status"] == "POINT_OUTSIDE_CANDIDATE_BASIN"
        ]
        assert len(pt_outside) == 7

        verified_pts = [
            r
            for r in self.records
            if r["confidence_classification"] == "VERIFIED_COORDINATES"
        ]
        assert len(verified_pts) == 6
