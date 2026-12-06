"""
ClimateGuard AI - Historical CHIRPS v3.0 Rainfall Feature Pipeline & DesInventar Alignment

Builds reproducible, strictly causal daily and rolling-window rainfall features separately
for CHIRPS v3.0 `rnl` (ERA5-disaggregated, 1981-2026-10) and `sat` (IMERG-Late-V07-disaggregated,
1998-2026-10), and aligns them with DesInventar historical disaster records under strict
spatial-attribution and missing-data preservation rules.

IMPORTANT:
- Does NOT mix `rnl` and `sat` into a single blended series.
- Does NOT interpret daily `mm/day` totals as hourly rainfall intensity.
- Does NOT substitute missing days with 0.0.
- Does NOT modify FloodRiskEngine or LandslideRiskEngine weights or thresholds.
- Does NOT claim causation from temporal overlap or fabricate event coordinates.
"""

from __future__ import annotations

import calendar
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from backend.config import DATA_DIR, GEO_DIR

KALU_GANGA_AOI_BOUNDS: Tuple[float, float, float, float] = (79.90, 6.40, 80.70, 6.95)
CHIRPS_RAW_DIR = DATA_DIR / "raw" / "chirps_v3"
CHIRPS_PROC_DIR = DATA_DIR / "processed" / "chirps_v3"
DESINVENTAR_JSON_PATH = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_ratnapura_kalutara_hydro_events.json"
)
CANDIDATE_BASIN_GEOJSON_PATH = (
    GEO_DIR / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"
)


@dataclass(frozen=True)
class DailyRainfallRecord:
    """Single-day AOI rainfall summary for one CHIRPS v3.0 product."""
    date: str
    product: str  # "rnl" | "sat"
    aoi_mean_mm: Optional[float]
    aoi_max_mm: Optional[float]
    valid_pixels: int
    nodata_pixels: int


@dataclass(frozen=True)
class HistoricalRainfallFeatureRow:
    """Single-day causal historical rainfall feature vector for one CHIRPS product."""
    date: str
    product: str
    data_tier: str
    is_physical_observation: bool
    units: str
    resolution: str
    daily_rain_mm: Optional[float]
    aoi_max_mm: Optional[float]
    roll_1d_mm: Optional[float]
    roll_3d_mm: Optional[float]
    roll_7d_mm: Optional[float]
    ant_3d_mm: Optional[float]
    ant_7d_mm: Optional[float]
    ant_14d_mm: Optional[float]
    api_7d_mm: Optional[float]
    daily_percentile: Optional[float]
    completeness_rule: str


def _strict_aoi_mask(
    ox: float, oy: float, rx: float, ry: float, shape: Tuple[int, int]
) -> np.ndarray:
    h, w = shape
    lons = ox + (np.arange(w) + 0.5) * rx
    lats = oy - (np.arange(h) + 0.5) * ry
    lon2d, lat2d = np.meshgrid(lons, lats)
    minx, miny, maxx, maxy = KALU_GANGA_AOI_BOUNDS
    return (lon2d >= minx) & (lon2d <= maxx) & (lat2d >= miny) & (lat2d <= maxy)


def load_chirps_daily_series(
    product: str, raw_dir: Path = CHIRPS_RAW_DIR
) -> Dict[str, DailyRainfallRecord]:
    """
    Load all yearly `.npz` archives for `product` (`rnl` or `sat`) into a date-keyed dict.
    Raises ValueError on unknown product or duplicate dates. Preserves NoData as None.
    """
    if product not in ("rnl", "sat"):
        raise ValueError(f"Unsupported CHIRPS product '{product}'; expected 'rnl' or 'sat'.")

    prod_dir = raw_dir / f"daily_{product}_aoi"
    files = sorted(prod_dir.glob(f"chirps_v3_daily_{product}_*_aoi.npz"))
    if not files:
        raise FileNotFoundError(f"No CHIRPS daily files found in {prod_dir}")

    records: Dict[str, DailyRainfallRecord] = {}
    strict_mask: Optional[np.ndarray] = None

    for fp in files:
        with np.load(fp, allow_pickle=False) as z:
            dates = [str(d) for d in z["dates"]]
            arr = z["precip_mm"]
            ox = float(z["origin_x"][0])
            oy = float(z["origin_y"][0])
            rx = float(z["res_x"][0])
            ry = float(z["res_y"][0])
            nd_val = float(z["nodata"][0])

            if strict_mask is None:
                strict_mask = _strict_aoi_mask(ox, oy, rx, ry, (arr.shape[1], arr.shape[2]))

            sub = arr[:, strict_mask].astype(np.float64)
            for i, d_str in enumerate(dates):
                if d_str in records:
                    raise ValueError(f"Duplicate CHIRPS {product} date detected: {d_str}")
                row_vals = sub[i]
                valid_mask = np.isfinite(row_vals) & (row_vals > -9990.0) & (row_vals != nd_val)
                valid_count = int(np.sum(valid_mask))
                nodata_count = int(row_vals.size - valid_count)

                if valid_count == 0 or nodata_count > 0:
                    # Strict completeness: if any AOI pixel is NoData, do not invent partial mean
                    mean_mm = None
                    max_mm = None
                else:
                    valid_vals = row_vals[valid_mask]
                    if np.any(valid_vals < 0.0):
                        raise ValueError(f"Negative precipitation detected in {product} on {d_str}")
                    mean_mm = round(float(np.mean(valid_vals)), 6)
                    max_mm = round(float(np.max(valid_vals)), 6)

                records[d_str] = DailyRainfallRecord(
                    date=d_str,
                    product=product,
                    aoi_mean_mm=mean_mm,
                    aoi_max_mm=max_mm,
                    valid_pixels=valid_count,
                    nodata_pixels=nodata_count,
                )
    return records


def _rolling_window_sum(
    daily_map: Dict[str, Optional[float]],
    target_date: date,
    window_days: int,
    offset_days: int = 0,
) -> Optional[float]:
    """
    Strictly compute sum over [target_date - offset_days - (window_days - 1), target_date - offset_days].
    Returns None if ANY calendar day in the window is missing or None.
    """
    total = 0.0
    for i in range(window_days):
        d_iso = (target_date - timedelta(days=offset_days + i)).isoformat()
        val = daily_map.get(d_iso, None)
        if val is None or not math.isfinite(val):
            return None
        total += val
    return round(total, 4)


def _compute_daily_api_7d(
    daily_map: Dict[str, Optional[float]],
    target_date: date,
    decay_k: float = 0.85,
) -> Optional[float]:
    """
    Compute 7-day Antecedent Precipitation Index: sum_{d=1..7} (k^d * R(t - d)).
    Returns None if ANY of the 7 strictly prior calendar days is missing or None.
    """
    api = 0.0
    for d in range(1, 8):
        d_iso = (target_date - timedelta(days=d)).isoformat()
        val = daily_map.get(d_iso, None)
        if val is None or not math.isfinite(val):
            return None
        api += (decay_k ** d) * val
    return round(api, 4)


def build_historical_chirps_features(
    records: Dict[str, DailyRainfallRecord],
    product: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_percentile_sample: int = 30,
) -> List[HistoricalRainfallFeatureRow]:
    """
    Build strictly causal daily & rolling-window historical rainfall features for one product.
    Iterates over every calendar day in [start_date, end_date] to preserve gaps as None.
    """
    if not records:
        return []
    for rec in records.values():
        if rec.product != product:
            raise ValueError(f"Mixed product '{rec.product}' inside '{product}' series.")

    sorted_keys = sorted(records.keys())
    s_date = date.fromisoformat(start_date or sorted_keys[0])
    e_date = date.fromisoformat(end_date or sorted_keys[-1])
    if e_date < s_date:
        raise ValueError("end_date must be >= start_date")

    daily_map: Dict[str, Optional[float]] = {
        d_str: rec.aoi_mean_mm for d_str, rec in records.items()
    }

    # Empirical percentiles computed strictly within this product's valid days
    valid_sorted = np.sort(
        np.array([v for v in daily_map.values() if v is not None], dtype=np.float64)
    )
    has_pct_sample = valid_sorted.size >= min_percentile_sample

    rows: List[HistoricalRainfallFeatureRow] = []
    cur = s_date
    while cur <= e_date:
        d_iso = cur.isoformat()
        rec = records.get(d_iso)
        val = rec.aoi_mean_mm if rec is not None else None
        max_val = rec.aoi_max_mm if rec is not None else None

        if val is not None and has_pct_sample:
            rank = int(np.searchsorted(valid_sorted, val, side="right"))
            pct: Optional[float] = round(100.0 * rank / float(valid_sorted.size), 2)
        else:
            pct = None

        rows.append(
            HistoricalRainfallFeatureRow(
                date=d_iso,
                product=f"chirps_v3_daily_{product}",
                data_tier="remote_estimate",
                is_physical_observation=False,
                units="mm/day",
                resolution="0.05 deg (~5.5 km), daily",
                daily_rain_mm=round(val, 4) if val is not None else None,
                aoi_max_mm=round(max_val, 4) if max_val is not None else None,
                roll_1d_mm=round(val, 4) if val is not None else None,
                roll_3d_mm=_rolling_window_sum(daily_map, cur, 3, offset_days=0),
                roll_7d_mm=_rolling_window_sum(daily_map, cur, 7, offset_days=0),
                ant_3d_mm=_rolling_window_sum(daily_map, cur, 3, offset_days=1),
                ant_7d_mm=_rolling_window_sum(daily_map, cur, 7, offset_days=1),
                ant_14d_mm=_rolling_window_sum(daily_map, cur, 14, offset_days=1),
                api_7d_mm=_compute_daily_api_7d(daily_map, cur),
                daily_percentile=pct,
                completeness_rule="strict_100pct_calendar_days_required",
            )
        )
        cur += timedelta(days=1)
    return rows


def check_monthly_aggregation_consistency(
    records: Dict[str, DailyRainfallRecord],
    monthly_npz_path: Path = CHIRPS_RAW_DIR / "monthly_aoi" / "chirps_v3_monthly_1981_2026_aoi.npz",
) -> Dict[str, Any]:
    """Verify complete-month sums of daily AOI means against CHIRPS v3.0 monthly AOI COGs."""
    with np.load(monthly_npz_path, allow_pickle=False) as mz:
        m_dates = [str(x) for x in mz["dates"]]
        m_arr = mz["precip_mm"]
        ox, oy = float(mz["origin_x"][0]), float(mz["origin_y"][0])
        rx, ry = float(mz["res_x"][0]), float(mz["res_y"][0])
        mask = _strict_aoi_mask(ox, oy, rx, ry, (m_arr.shape[1], m_arr.shape[2]))
        m_means = {
            m_dates[i]: float(np.mean(m_arr[i, mask].astype(np.float64)))
            for i in range(len(m_dates))
        }

    by_ym: Dict[str, List[float]] = {}
    for d_str, rec in records.items():
        if rec.aoi_mean_mm is not None:
            by_ym.setdefault(d_str[:7], []).append(rec.aoi_mean_mm)

    checked = 0
    partial_months: List[Dict[str, Any]] = []
    max_abs_diff = 0.0
    max_rel_diff_pct = 0.0
    for ym, vals in sorted(by_ym.items()):
        if ym not in m_means:
            continue
        yi, mi = int(ym[:4]), int(ym[5:7])
        exp_days = calendar.monthrange(yi, mi)[1]
        diff = abs(sum(vals) - m_means[ym])
        if len(vals) < exp_days:
            partial_months.append({"year_month": ym, "actual_days": len(vals), "expected_days": exp_days})
            continue
        checked += 1
        max_abs_diff = max(max_abs_diff, diff)
        if m_means[ym] > 0:
            max_rel_diff_pct = max(max_rel_diff_pct, (diff / m_means[ym]) * 100.0)

    return {
        "complete_months_checked": checked,
        "partial_months": partial_months,
        "max_abs_diff_mm": round(max_abs_diff, 6),
        "max_rel_diff_pct": round(max_rel_diff_pct, 6),
    }


def _point_in_ring(lon: float, lat: float, ring: Sequence[Sequence[float]]) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def _point_in_geojson_polygons(lon: float, lat: float, geojson_data: Dict[str, Any]) -> bool:
    for feat in geojson_data.get("features", []):
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
        for poly in polys:
            if not poly:
                continue
            if _point_in_ring(lon, lat, poly[0]):
                in_hole = any(_point_in_ring(lon, lat, hole) for hole in poly[1:])
                if not in_hole:
                    return True
    return False


def classify_desinventar_spatial_status(
    record: Dict[str, Any], candidate_basin_geojson: Dict[str, Any]
) -> str:
    """Classify a DesInventar record's spatial relationship to the Kalu Ganga candidate basin."""
    lat = record.get("latitude")
    lon = record.get("longitude")
    coord_status = record.get("coordinate_status")
    if lat is not None and lon is not None:
        if coord_status != "valid_sri_lanka":
            return "UNVERIFIED_OR_UNKNOWN_COORDINATES"
        if _point_in_geojson_polygons(float(lon), float(lat), candidate_basin_geojson):
            return "VERIFIED_COORDINATES_INSIDE_CANDIDATE_BASIN"
        return "VERIFIED_COORDINATES_OUTSIDE_CANDIDATE_BASIN"

    loc = (record.get("location") or "").strip()
    if loc:
        return "LOCALITY_GN_OR_DSD_ONLY"
    return "ADMINISTRATIVE_ONLY"


def align_desinventar_with_chirps(
    rnl_features: Sequence[HistoricalRainfallFeatureRow],
    sat_features: Sequence[HistoricalRainfallFeatureRow],
    desinventar_path: Path = DESINVENTAR_JSON_PATH,
    basin_geojson_path: Path = CANDIDATE_BASIN_GEOJSON_PATH,
) -> Dict[str, Any]:
    """
    Align DesInventar historical disaster records with separate `rnl` and `sat` CHIRPS features.
    Enforces strict date validation, duplicate flagging, and spatial-attribution exclusions.
    """
    events: List[Dict[str, Any]] = json.loads(desinventar_path.read_text(encoding="utf-8"))
    basin_geojson: Dict[str, Any] = json.loads(basin_geojson_path.read_text(encoding="utf-8"))

    rnl_by_date = {r.date: r for r in rnl_features}
    sat_by_date = {r.date: r for r in sat_features}

    spatial_counts: Dict[str, int] = {}
    exclusion_counts: Dict[str, int] = {}
    aligned_records: List[Dict[str, Any]] = []
    eligible_records: List[Dict[str, Any]] = []

    valid_date_count = 0
    rnl_temporal_overlap = 0
    sat_temporal_overlap = 0
    rnl_full_14d_overlap = 0
    sat_full_14d_overlap = 0

    for idx, ev in enumerate(events):
        raw_date = str(ev.get("date_ymd") or "")
        date_valid = True
        try:
            date.fromisoformat(raw_date)
        except ValueError:
            date_valid = False

        if date_valid:
            valid_date_count += 1

        spatial_class = classify_desinventar_spatial_status(ev, basin_geojson)
        spatial_counts[spatial_class] = spatial_counts.get(spatial_class, 0) + 1

        is_dup = bool(ev.get("duplicate_review_flag"))

        rnl_row = rnl_by_date.get(raw_date) if date_valid else None
        sat_row = sat_by_date.get(raw_date) if date_valid else None

        if date_valid and rnl_row is not None and rnl_row.daily_rain_mm is not None:
            rnl_temporal_overlap += 1
            if rnl_row.ant_14d_mm is not None:
                rnl_full_14d_overlap += 1
        if date_valid and sat_row is not None and sat_row.daily_rain_mm is not None:
            sat_temporal_overlap += 1
            if sat_row.ant_14d_mm is not None:
                sat_full_14d_overlap += 1

        # Determine strict spatial-temporal validation eligibility
        exclusion_reason: Optional[str] = None
        if not date_valid:
            exclusion_reason = "invalid_calendar_date"
        elif is_dup:
            exclusion_reason = "duplicate_review_flag"
        elif spatial_class == "VERIFIED_COORDINATES_OUTSIDE_CANDIDATE_BASIN":
            exclusion_reason = "coordinates_outside_candidate_kalu_ganga_basin"
        elif spatial_class != "VERIFIED_COORDINATES_INSIDE_CANDIDATE_BASIN":
            exclusion_reason = f"no_verified_event_coordinates ({spatial_class})"

        eligible = exclusion_reason is None
        if not eligible and exclusion_reason is not None:
            exclusion_counts[exclusion_reason] = exclusion_counts.get(exclusion_reason, 0) + 1

        # Only attach AOI rainfall values when date is valid AND location is NOT verified outside basin
        allow_aoi_rain_context = date_valid and spatial_class != "VERIFIED_COORDINATES_OUTSIDE_CANDIDATE_BASIN"

        entry = {
            "record_index": idx,
            "serial": ev.get("serial"),
            "clave": ev.get("clave"),
            "event": ev.get("event"),
            "district": ev.get("district"),
            "division": ev.get("division"),
            "location": ev.get("location"),
            "date_ymd": raw_date,
            "date_valid": date_valid,
            "latitude": ev.get("latitude"),
            "longitude": ev.get("longitude"),
            "spatial_classification": spatial_class,
            "duplicate_review_flag": is_dup,
            "spatial_temporal_validation_eligible": eligible,
            "exclusion_reason": exclusion_reason,
            "rnl_date_covered": bool(rnl_row is not None and rnl_row.daily_rain_mm is not None),
            "sat_date_covered": bool(sat_row is not None and sat_row.daily_rain_mm is not None),
            "rnl_features": (
                {
                    "daily_rain_mm": rnl_row.daily_rain_mm,
                    "roll_3d_mm": rnl_row.roll_3d_mm,
                    "roll_7d_mm": rnl_row.roll_7d_mm,
                    "ant_7d_mm": rnl_row.ant_7d_mm,
                    "ant_14d_mm": rnl_row.ant_14d_mm,
                    "api_7d_mm": rnl_row.api_7d_mm,
                    "daily_percentile": rnl_row.daily_percentile,
                }
                if (allow_aoi_rain_context and rnl_row is not None)
                else None
            ),
            "sat_features": (
                {
                    "daily_rain_mm": sat_row.daily_rain_mm,
                    "roll_3d_mm": sat_row.roll_3d_mm,
                    "roll_7d_mm": sat_row.roll_7d_mm,
                    "ant_7d_mm": sat_row.ant_7d_mm,
                    "ant_14d_mm": sat_row.ant_14d_mm,
                    "api_7d_mm": sat_row.api_7d_mm,
                    "daily_percentile": sat_row.daily_percentile,
                }
                if (allow_aoi_rain_context and sat_row is not None)
                else None
            ),
        }
        aligned_records.append(entry)
        if eligible:
            eligible_records.append(entry)

    return {
        "summary": {
            "total_desinventar_records": len(events),
            "valid_calendar_date_records": valid_date_count,
            "invalid_calendar_date_records": len(events) - valid_date_count,
            "rnl_temporal_overlap_valid_dates": rnl_temporal_overlap,
            "rnl_full_14d_antecedent_valid_dates": rnl_full_14d_overlap,
            "sat_temporal_overlap_valid_dates": sat_temporal_overlap,
            "sat_full_14d_antecedent_valid_dates": sat_full_14d_overlap,
            "spatial_classification_counts": spatial_counts,
            "validation_eligible_count": len(eligible_records),
            "exclusion_counts": exclusion_counts,
            "causation_note": "Temporal overlap with CHIRPS AOI rainfall does NOT establish physical causation or validate predictive models.",
        },
        "records": aligned_records,
    }


def _write_feature_csv(path: Path, rows: Sequence[HistoricalRainfallFeatureRow]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(rows[0]).keys()) if rows else []
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(asdict(r))
    tmp.replace(path)


def generate_historical_research_outputs() -> Dict[str, Any]:
    """Run the full CHIRPS historical feature + DesInventar alignment pipeline and export artifacts."""
    rnl_rec = load_chirps_daily_series("rnl")
    sat_rec = load_chirps_daily_series("sat")

    rnl_feats = build_historical_chirps_features(rnl_rec, "rnl")
    sat_feats = build_historical_chirps_features(sat_rec, "sat")

    rnl_consistency = check_monthly_aggregation_consistency(rnl_rec)
    sat_consistency = check_monthly_aggregation_consistency(sat_rec)

    alignment = align_desinventar_with_chirps(rnl_feats, sat_feats)

    _write_feature_csv(CHIRPS_PROC_DIR / "chirps_v3_historical_features_rnl.csv", rnl_feats)
    _write_feature_csv(CHIRPS_PROC_DIR / "chirps_v3_historical_features_sat.csv", sat_feats)

    research_json_path = (
        DATA_DIR / "processed" / "desinventar" / "desinventar_chirps_research_dataset.json"
    )
    tmp_json = research_json_path.with_suffix(".json.part")
    tmp_json.write_text(
        json.dumps(
            {
                "provenance": {
                    "rnl_source": "CHIRPS v3.0 Daily Final rnl (ERA5-disaggregated, remote_estimate)",
                    "sat_source": "CHIRPS v3.0 Daily Final sat (IMERG-Late-V07-disaggregated, remote_estimate)",
                    "events_source": "UNDRR DesInventar Sri Lanka (Ratnapura & Kalutara, 1974-2019)",
                    "basin_boundary_source": "HydroSHEDS HydroBASINS L08 MAIN_BAS=4080049010 (candidate_unverified)",
                },
                "monthly_consistency": {"rnl": rnl_consistency, "sat": sat_consistency},
                **alignment,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    tmp_json.replace(research_json_path)

    return {
        "rnl_feature_rows": len(rnl_feats),
        "sat_feature_rows": len(sat_feats),
        "rnl_monthly_consistency": rnl_consistency,
        "sat_monthly_consistency": sat_consistency,
        "alignment_summary": alignment["summary"],
    }


if __name__ == "__main__":
    print(json.dumps(generate_historical_research_outputs(), indent=2))
