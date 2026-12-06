import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from backend.src.features.historical_chirps_features import (
    DailyRainfallRecord,
    align_desinventar_with_chirps,
    build_historical_chirps_features,
    check_monthly_aggregation_consistency,
    load_chirps_daily_series,
)


def _make_series(product: str, start: str, days: int, values=None, skip_dates=None):
    s = date.fromisoformat(start)
    skip = set(skip_dates or [])
    out = {}
    for i in range(days):
        d = (s + timedelta(days=i)).isoformat()
        if d in skip:
            continue
        v = float(values[i]) if values is not None else float(i + 1)
        out[d] = DailyRainfallRecord(
            date=d,
            product=product,
            aoi_mean_mm=v,
            aoi_max_mm=v * 1.5,
            valid_pixels=176,
            nodata_pixels=0,
        )
    return out


class TestHistoricalChirpsFeatures:
    def test_missing_date_handling_preserves_none_never_zero(self):
        rec = _make_series("rnl", "2020-01-01", 20, skip_dates={"2020-01-10"})
        rows = build_historical_chirps_features(rec, "rnl", min_percentile_sample=10)
        by_date = {r.date: r for r in rows}

        # Missing day itself is None
        assert by_date["2020-01-10"].daily_rain_mm is None
        assert by_date["2020-01-10"].roll_1d_mm is None
        assert by_date["2020-01-10"].roll_3d_mm is None
        assert by_date["2020-01-10"].daily_percentile is None

        # Subsequent days overlapping missing 2020-01-10 must have None for affected windows
        assert by_date["2020-01-11"].daily_rain_mm == 11.0
        assert by_date["2020-01-11"].roll_3d_mm is None
        assert by_date["2020-01-11"].ant_3d_mm is None
        assert by_date["2020-01-12"].roll_3d_mm is None
        # By 2020-01-13, [Jan 11, Jan 12, Jan 13] are all present
        assert by_date["2020-01-13"].roll_3d_mm == pytest.approx(11.0 + 12.0 + 13.0)
        assert by_date["2020-01-13"].ant_7d_mm is None

    def test_rolling_windows_and_api_7d_exact_values(self):
        vals = [10.0] * 15
        rec = _make_series("rnl", "2021-05-01", 15, values=vals)
        rows = build_historical_chirps_features(rec, "rnl", min_percentile_sample=10)
        r15 = rows[-1]
        assert r15.date == "2021-05-15"
        assert r15.roll_1d_mm == 10.0
        assert r15.roll_3d_mm == 30.0
        assert r15.roll_7d_mm == 70.0
        assert r15.ant_3d_mm == 30.0
        assert r15.ant_7d_mm == 70.0
        assert r15.ant_14d_mm == 140.0
        expected_api = sum((0.85 ** d) * 10.0 for d in range(1, 8))
        assert r15.api_7d_mm == pytest.approx(expected_api, abs=1e-4)

    def test_leap_years_and_boundary_dates(self):
        # 2000 is a leap year (divisible by 400); 2024 is a leap year
        rec = _make_series("sat", "2000-02-25", 10)
        rows = build_historical_chirps_features(rec, "sat", min_percentile_sample=5)
        by_date = {r.date: r for r in rows}

        assert "2000-02-29" in by_date
        # First day boundary: rolling windows >1d must be None
        assert by_date["2000-02-25"].roll_1d_mm == 1.0
        assert by_date["2000-02-25"].roll_3d_mm is None
        assert by_date["2000-02-25"].ant_3d_mm is None

        # Mar 01 spans Feb 28 (4), Feb 29 (5), Mar 01 (6)
        assert by_date["2000-03-01"].roll_3d_mm == pytest.approx(4.0 + 5.0 + 6.0)

    def test_rnl_and_sat_separation_enforced(self):
        rec = _make_series("rnl", "2022-01-01", 5)
        rec["2022-01-06"] = DailyRainfallRecord(
            date="2022-01-06",
            product="sat",
            aoi_mean_mm=5.0,
            aoi_max_mm=5.0,
            valid_pixels=176,
            nodata_pixels=0,
        )
        with pytest.raises(ValueError, match="Mixed product"):
            build_historical_chirps_features(rec, "rnl")

    def test_duplicate_events_and_spatial_exclusions_on_real_desinventar(self):
        rnl_rec = load_chirps_daily_series("rnl")
        sat_rec = load_chirps_daily_series("sat")
        rnl_feats = build_historical_chirps_features(rnl_rec, "rnl")
        sat_feats = build_historical_chirps_features(sat_rec, "sat")

        # Reproducibility check on real series
        rnl_feats_2 = build_historical_chirps_features(rnl_rec, "rnl")
        assert rnl_feats[:20] == rnl_feats_2[:20]
        assert rnl_feats[-20:] == rnl_feats_2[-20:]

        # Boundary checks on real series
        assert rnl_feats[0].date == "1981-01-01"
        assert rnl_feats[0].roll_3d_mm is None
        assert rnl_feats[0].ant_14d_mm is None
        assert rnl_feats[-1].date == "2026-10-31"
        assert sat_feats[0].date == "1998-01-01"
        assert sat_feats[0].roll_3d_mm is None

        # Monthly aggregation consistency
        rnl_cons = check_monthly_aggregation_consistency(rnl_rec)
        sat_cons = check_monthly_aggregation_consistency(sat_rec)
        assert rnl_cons["complete_months_checked"] == 550
        assert rnl_cons["partial_months"] == []
        assert rnl_cons["max_abs_diff_mm"] < 1e-3
        assert sat_cons["complete_months_checked"] == 346
        assert sat_cons["partial_months"] == []
        assert sat_cons["max_abs_diff_mm"] < 1e-3

        # DesInventar alignment checks
        alignment = align_desinventar_with_chirps(rnl_feats, sat_feats)
        summary = alignment["summary"]
        assert summary["total_desinventar_records"] == 2300
        assert summary["valid_calendar_date_records"] == 2298
        assert summary["invalid_calendar_date_records"] == 2
        assert summary["rnl_temporal_overlap_valid_dates"] == 2267
        assert summary["sat_temporal_overlap_valid_dates"] == 1998
        assert summary["validation_eligible_count"] == 6

        # Duplicate-flagged records must be excluded; outside-basin coords must have None rainfall context
        dup_rows = [r for r in alignment["records"] if r["duplicate_review_flag"]]
        assert len(dup_rows) == 6
        assert all(not r["spatial_temporal_validation_eligible"] for r in dup_rows)

        outside_rows = [
            r
            for r in alignment["records"]
            if r["spatial_classification"] == "VERIFIED_COORDINATES_OUTSIDE_CANDIDATE_BASIN"
        ]
        assert len(outside_rows) == 7
        assert all(r["rnl_features"] is None and r["sat_features"] is None for r in outside_rows)
