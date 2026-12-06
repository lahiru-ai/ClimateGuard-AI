"""Reproducible national extreme rainfall event research using CHIRPS v3.0 RNL and SAT.

Strictly descriptive and non-predictive:
- Analyzes RNL (1981-2026) and SAT (1998-2026) separately.
- Uses complete calendar years (1981-2025 RNL, 1998-2025 SAT) for climatologies; marks 2026 incomplete.
- Computes daily threshold exceedances (25, 50, 75, 100 mm), rolling 3/7/14-day sums,
  consecutive wet days (>=1 mm), and consecutive heavy-rainfall days (>=50 mm).
- Constructs candidate rainfall episodes using a documented 2-day dry separation rule
  and 8-connected spatial component labeling, kept strictly separate from disaster records.
- Compares spatially eligible, consolidated DesInventar episodes (Ratnapura & Kalutara)
  against an explicit non-event background sample without claiming causality or predictive skill.
"""

from __future__ import annotations

import calendar
import csv
import json
import sys
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))
from acquisition_utils import compute_sha256  # noqa: E402
from gis_pure_utils import write_simple_geotiff  # noqa: E402

RNL_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_rnl_daily" / "chirps_v3_rnl_daily_lka_adm0.npz"
SAT_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_sat_daily" / "chirps_v3_sat_daily_lka_adm0.npz"
ADM2_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin2.geojson"
DESINV_EVIDENCE_PATH = REPO_ROOT / "data" / "processed" / "desinventar" / "desinventar_chirps_spatial_evidence.json"
DESINV_GROUPS_PATH = REPO_ROOT / "data" / "processed" / "desinventar" / "desinventar_event_grouping_research.json"

OUT_DIR = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "extremes"
MAPS_DIR = OUT_DIR / "maps"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-extreme-rainfall-manifest.json"

NODATA = -9999.0
THRESHOLDS_MM = (25.0, 50.0, 75.0, 100.0)
ROLLING_WINDOWS = (3, 7, 14)
EPISODE_MIN_PIXELS = 24  # >= 1.0% of 2,357 valid ADM0 pixels exceeding 50 mm/day
EPISODE_MAX_GAP_DAYS = 1  # <= 1 gap day merged; >= 2 non-qualifying days separates episodes
SEASONS = {
    "NE_Monsoon_DJF": {12, 1, 2},
    "First_InterMonsoon_MAM": {3, 4, 5},
    "SW_Monsoon_JJAS": {6, 7, 8, 9},
    "Second_InterMonsoon_ON": {10, 11},
}


def _points_in_ring_np(px: np.ndarray, py: np.ndarray, ring: list[list[float]]) -> np.ndarray:
    """Vectorized ray-casting point-in-ring test for 1D coordinate arrays."""
    pts = np.asarray(ring, dtype=np.float64)
    if pts.shape[0] < 3:
        return np.zeros(px.shape, dtype=bool)
    x1, y1 = pts[:-1, 0], pts[:-1, 1]
    x2, y2 = pts[1:, 0], pts[1:, 1]
    if pts[0, 0] != pts[-1, 0] or pts[0, 1] != pts[-1, 1]:
        x1 = np.append(x1, pts[-1, 0])
        y1 = np.append(y1, pts[-1, 1])
        x2 = np.append(x2, pts[0, 0])
        y2 = np.append(y2, pts[0, 1])
    minx, maxx = float(np.min(pts[:, 0])), float(np.max(pts[:, 0]))
    miny, maxy = float(np.min(pts[:, 1])), float(np.max(pts[:, 1]))
    in_bbox = (px >= minx) & (px <= maxx) & (py >= miny) & (py <= maxy)
    out = np.zeros(px.shape, dtype=bool)
    if not np.any(in_bbox):
        return out
    qx = px[in_bbox][:, None]
    qy = py[in_bbox][:, None]
    cond_y = (y1[None, :] > qy) != (y2[None, :] > qy)
    denom = np.where(y2[None, :] != y1[None, :], y2[None, :] - y1[None, :], 1e-18)
    x_int = (x2[None, :] - x1[None, :]) * (qy - y1[None, :]) / denom + x1[None, :]
    out[in_bbox] = (np.sum(cond_y & (qx < x_int), axis=1) % 2) == 1
    return out


def assign_adm2_pixels(ox: float, oy: float, rx: float, ry: float, valid_mask: np.ndarray) -> list[dict[str, Any]]:
    """Assign each valid CHIRPS pixel centre to at most one ADM2 district polygon."""
    adm2 = json.loads(ADM2_PATH.read_text(encoding="utf-8"))
    ys, xs = np.where(valid_mask)
    lon_all = ox + (xs + 0.5) * rx
    lat_all = oy - (ys + 0.5) * ry
    districts: list[dict[str, Any]] = []
    assigned = np.zeros(len(ys), dtype=bool)

    for ft in adm2["features"]:
        props = ft["properties"]
        geom = ft["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        rem_idx = np.where(~assigned)[0]
        in_dist = np.zeros(rem_idx.shape, dtype=bool)
        if rem_idx.size > 0:
            px, py = lon_all[rem_idx], lat_all[rem_idx]
            for poly in polys:
                inside = _points_in_ring_np(px, py, poly[0])
                for hole in poly[1:]:
                    inside &= ~_points_in_ring_np(px, py, hole)
                in_dist |= inside
        matched = rem_idx[in_dist]
        mask_2d = np.zeros_like(valid_mask, dtype=bool)
        mask_2d[ys[matched], xs[matched]] = True
        assigned[matched] = True
        districts.append({
            "adm2_pcode": props["adm2_pcode"],
            "adm2_name": props["adm2_name"],
            "mask": mask_2d,
            "pixel_count": int(matched.size),
        })
    return districts


def _rolling_sum_2d(mat: np.ndarray, window: int) -> np.ndarray:
    """Compute exact rolling sum along axis=0 for (T, N) matrix; NaN if any day in window is NaN."""
    t_len, n_px = mat.shape
    if t_len < window:
        return np.empty((0, n_px), dtype=np.float32)
    valid = np.isfinite(mat)
    cs = np.zeros((t_len + 1, n_px), dtype=np.float64)
    np.cumsum(np.where(valid, mat, 0.0), axis=0, out=cs[1:])
    bad_cs = np.zeros((t_len + 1, n_px), dtype=np.int32)
    np.cumsum((~valid).astype(np.int32), axis=0, out=bad_cs[1:])
    sums = (cs[window:] - cs[:-window]).astype(np.float32)
    bad = bad_cs[window:] - bad_cs[:-window]
    sums[bad > 0] = np.nan
    return sums


def _max_consecutive_and_episodes(cond: np.ndarray, min_episode_len: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """For 2D boolean array (T, N), compute max consecutive True run and count of runs >= min_episode_len."""
    t_len, n_px = cond.shape
    max_run = np.zeros(n_px, dtype=np.int32)
    cur_run = np.zeros(n_px, dtype=np.int32)
    ep_count = np.zeros(n_px, dtype=np.int32)
    for t in range(t_len):
        row = cond[t]
        ended = (~row) & (cur_run >= min_episode_len)
        ep_count[ended] += 1
        cur_run = np.where(row, cur_run + 1, 0)
        max_run = np.maximum(max_run, cur_run)
    ep_count[cur_run >= min_episode_len] += 1
    return max_run, ep_count


def _count_connected_components(mask_2d: np.ndarray) -> int:
    """Count 8-connected spatial components in a 2D boolean mask."""
    h, w = mask_2d.shape
    visited = np.zeros_like(mask_2d, dtype=bool)
    comps = 0
    ys, xs = np.where(mask_2d)
    for r0, c0 in zip(ys.tolist(), xs.tolist()):
        if visited[r0, c0]:
            continue
        comps += 1
        q: deque[tuple[int, int]] = deque([(r0, c0)])
        visited[r0, c0] = True
        while q:
            r, c = q.popleft()
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w and mask_2d[nr, nc] and not visited[nr, nc]:
                        visited[nr, nc] = True
                        q.append((nr, nc))
    return comps


def analyze_product_extremes(
    product: str,
    npz_path: Path,
    districts: list[dict[str, Any]],
) -> dict[str, Any]:
    d = np.load(npz_path, allow_pickle=False)
    arr = d["data"].astype(np.float32)
    dates: list[str] = d["dates"].tolist()
    ox, oy = float(d["origin"][0]), float(d["origin"][1])
    rx, ry = float(d["res"][0]), float(d["res"][1])
    nd = float(d["nodata"][0])
    t_len, h, w = arr.shape

    valid_3d = (arr != nd) & np.isfinite(arr) & (arr >= 0.0)
    land_mask = np.any(valid_3d, axis=0)
    ly, lx = np.where(land_mask)
    n_land = int(ly.size)

    # Extract (T, N_land) matrix for fast vectorized pixel-level computations
    mat = arr[:, ly, lx].astype(np.float32)
    mat_valid = valid_3d[:, ly, lx]
    mat = np.where(mat_valid, mat, np.nan)

    years = np.array([int(s[:4]) for s in dates])
    months = np.array([int(s[5:7]) for s in dates])
    all_years = sorted(set(years.tolist()))
    complete_years_set = {
        yr for yr in all_years
        if int(np.sum(years == yr)) == (366 if calendar.isleap(yr) else 365)
    }
    comp_mask = np.array([y in complete_years_set for y in years])
    yr_tag = f"{min(complete_years_set)}_{max(complete_years_set)}"

    # Daily threshold exceedance counts per day across valid land pixels
    exceed_counts = {th: np.sum(mat >= th, axis=1) for th in THRESHOLDS_MM}
    nat_daily_mean = np.nanmean(mat, axis=1)
    nat_daily_max = np.nanmax(mat, axis=1)

    # 1. Annual extreme rainfall frequency (all years, with is_complete_year flag)
    annual_rows: list[dict[str, Any]] = []
    for yr in all_years:
        ym = years == yr
        exp_d = 366 if calendar.isleap(yr) else 365
        obs_d = int(np.sum(ym))
        sub_mat = mat[ym]
        row: dict[str, Any] = {
            "product": product.upper(),
            "year": yr,
            "days_observed": obs_d,
            "expected_days": exp_d,
            "is_complete_year": obs_d == exp_d,
            "max_pixel_1day_mm": round(float(np.nanmax(sub_mat)), 2),
            "max_nat_mean_1day_mm": round(float(np.nanmax(nat_daily_mean[ym])), 3),
        }
        for th in THRESHOLDS_MM:
            thi = int(th)
            px_pct = float(np.mean(sub_mat >= th) * 100.0)
            days_any = int(np.sum(exceed_counts[th][ym] >= 1))
            days_1pct = int(np.sum(exceed_counts[th][ym] >= EPISODE_MIN_PIXELS))
            row[f"pixel_freq_ge_{thi}mm_pct"] = round(px_pct, 4)
            row[f"days_any_pixel_ge_{thi}mm"] = days_any
            row[f"days_ge_1pct_area_ge_{thi}mm"] = days_1pct
        annual_rows.append(row)

    # 2. Monthly & seasonal extreme rainfall frequency (complete years only)
    monthly_seasonal_rows: list[dict[str, Any]] = []
    for mo in range(1, 13):
        mm = comp_mask & (months == mo)
        sub = mat[mm]
        row = {
            "product": product.upper(),
            "period_type": "monthly",
            "period_label": f"M{mo:02d}",
            "complete_years": len(complete_years_set),
            "days_sampled": int(np.sum(mm)),
            "max_pixel_1day_mm": round(float(np.nanmax(sub)), 2),
        }
        for th in THRESHOLDS_MM:
            thi = int(th)
            row[f"pixel_freq_ge_{thi}mm_pct"] = round(float(np.mean(sub >= th) * 100.0), 4)
            row[f"days_ge_1pct_area_ge_{thi}mm"] = int(np.sum(exceed_counts[th][mm] >= EPISODE_MIN_PIXELS))
        monthly_seasonal_rows.append(row)

    for sname, smonths in SEASONS.items():
        sm = comp_mask & np.array([int(m) in smonths for m in months])
        sub = mat[sm]
        row = {
            "product": product.upper(),
            "period_type": "seasonal",
            "period_label": sname,
            "complete_years": len(complete_years_set),
            "days_sampled": int(np.sum(sm)),
            "max_pixel_1day_mm": round(float(np.nanmax(sub)), 2),
        }
        for th in THRESHOLDS_MM:
            thi = int(th)
            row[f"pixel_freq_ge_{thi}mm_pct"] = round(float(np.mean(sub >= th) * 100.0), 4)
            row[f"days_ge_1pct_area_ge_{thi}mm"] = int(np.sum(exceed_counts[th][sm] >= EPISODE_MIN_PIXELS))
        monthly_seasonal_rows.append(row)

    # 3. Pixel-level rolling 3/7/14-day & consecutive wet/heavy days (complete years)
    comp_mat = mat[comp_mask]
    rolling_max_px: dict[int, np.ndarray] = {}
    rolling_p95_px: dict[int, np.ndarray] = {}
    for wlen in ROLLING_WINDOWS:
        r_mat = _rolling_sum_2d(comp_mat, wlen)
        rolling_max_px[wlen] = np.nanmax(r_mat, axis=0)
        rolling_p95_px[wlen] = np.nanpercentile(r_mat, 95.0, axis=0)

    max_cwd_px, _ = _max_consecutive_and_episodes(comp_mat >= 1.0, min_episode_len=2)
    max_chd_px, chd_ep_px = _max_consecutive_and_episodes(comp_mat >= 50.0, min_episode_len=2)

    # 4. Write spatial GeoTIFF maps (complete years)
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    map_paths: list[Path] = []

    def _save_land_tif(fname: str, vals_1d: np.ndarray) -> None:
        grid = np.full((h, w), NODATA, dtype=np.float32)
        grid[ly, lx] = vals_1d.astype(np.float32)
        p = MAPS_DIR / fname
        write_simple_geotiff(p, grid, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=NODATA, epsg_code=4326)
        map_paths.append(p)

    for th in THRESHOLDS_MM:
        thi = int(th)
        freq_px = np.mean(comp_mat >= th, axis=0) * 100.0
        _save_land_tif(f"{product}_freq_ge_{thi}mm_pct_{yr_tag}.tif", freq_px)

    for wlen in ROLLING_WINDOWS:
        _save_land_tif(f"{product}_max_rx{wlen}day_mm_{yr_tag}.tif", rolling_max_px[wlen])

    _save_land_tif(f"{product}_max_consecutive_wet_days_{yr_tag}.tif", max_cwd_px)
    _save_land_tif(f"{product}_max_consecutive_heavy_50mm_days_{yr_tag}.tif", max_chd_px)
    _save_land_tif(f"{product}_chd_50mm_episode_count_{yr_tag}.tif", chd_ep_px)

    # 5. District-level extreme & rolling summaries (complete years)
    # Map (row, col) -> index in `ly, lx`
    rc_to_land_idx = {(int(r), int(c)): i for i, (r, c) in enumerate(zip(ly.tolist(), lx.tolist()))}
    dist_extreme_rows: list[dict[str, Any]] = []
    dist_rolling_rows: list[dict[str, Any]] = []

    for dist in districts:
        dys, dxs = np.where(dist["mask"])
        d_idx = np.array([rc_to_land_idx[(int(r), int(c))] for r, c in zip(dys.tolist(), dxs.tolist())], dtype=np.int32)
        d_mat = comp_mat[:, d_idx]
        d_mean_series = np.nanmean(d_mat, axis=1)

        erow: dict[str, Any] = {
            "product": product.upper(),
            "adm2_pcode": dist["adm2_pcode"],
            "adm2_name": dist["adm2_name"],
            "valid_pixels": dist["pixel_count"],
            "complete_years": len(complete_years_set),
            "max_pixel_1day_mm": round(float(np.nanmax(d_mat)), 2),
            "max_district_mean_1day_mm": round(float(np.nanmax(d_mean_series)), 3),
            "max_pixel_cwd_days": int(np.max(max_cwd_px[d_idx])),
            "mean_pixel_cwd_days": round(float(np.mean(max_cwd_px[d_idx])), 2),
            "max_pixel_chd_50mm_days": int(np.max(max_chd_px[d_idx])),
            "mean_pixel_chd_50mm_episodes": round(float(np.mean(chd_ep_px[d_idx])), 2),
        }
        for th in THRESHOLDS_MM:
            thi = int(th)
            erow[f"pixel_freq_ge_{thi}mm_pct"] = round(float(np.mean(d_mat >= th) * 100.0), 4)
            erow[f"days_any_pixel_ge_{thi}mm"] = int(np.sum(np.any(d_mat >= th, axis=1)))
        dist_extreme_rows.append(erow)

        rrow: dict[str, Any] = {
            "product": product.upper(),
            "adm2_pcode": dist["adm2_pcode"],
            "adm2_name": dist["adm2_name"],
            "valid_pixels": dist["pixel_count"],
            "complete_years": len(complete_years_set),
        }
        for wlen in ROLLING_WINDOWS:
            d_roll = _rolling_sum_2d(d_mean_series[:, None], wlen)[:, 0]
            rrow[f"dist_mean_rx{wlen}d_mean_mm"] = round(float(np.nanmean(d_roll)), 2)
            rrow[f"dist_mean_rx{wlen}d_p95_mm"] = round(float(np.nanpercentile(d_roll, 95.0)), 2)
            rrow[f"dist_mean_rx{wlen}d_max_mm"] = round(float(np.nanmax(d_roll)), 2)
            rrow[f"px_rx{wlen}d_max_mm"] = round(float(np.max(rolling_max_px[wlen][d_idx])), 2)
        dist_rolling_rows.append(rrow)

    # 6. Candidate rainfall episode construction (all observed days, 2-day dry separation rule)
    # Trigger: >= EPISODE_MIN_PIXELS (24, >=1% of 2,357 valid pixels) >= 50 mm/day
    qual_mask = exceed_counts[50.0] >= EPISODE_MIN_PIXELS
    qual_indices = np.where(qual_mask)[0].tolist()
    episode_rows: list[dict[str, Any]] = []
    if qual_indices:
        groups: list[list[int]] = [[qual_indices[0]]]
        for idx in qual_indices[1:]:
            if idx - groups[-1][-1] <= (EPISODE_MAX_GAP_DAYS + 1):
                groups[-1].append(idx)
            else:
                groups.append([idx])

        for ep_i, g_idx in enumerate(groups, start=1):
            s_i, e_i = g_idx[0], g_idx[-1]
            span = range(s_i, e_i + 1)
            q_set = set(g_idx)
            peak_i = max(g_idx, key=lambda ti: int(exceed_counts[50.0][ti]))
            union_2d = np.zeros((h, w), dtype=bool)
            for ti in g_idx:
                px_hit = mat[ti] >= 50.0
                union_2d[ly[px_hit], lx[px_hit]] = True
            n_comp = _count_connected_components(union_2d)
            episode_rows.append({
                "episode_id": f"{product.upper()}_EP_{ep_i:04d}",
                "product": product.upper(),
                "start_date": dates[s_i],
                "end_date": dates[e_i],
                "duration_days": e_i - s_i + 1,
                "qualifying_days": len(q_set),
                "peak_date": dates[peak_i],
                "max_affected_pixels_ge_50mm": int(exceed_counts[50.0][peak_i]),
                "max_affected_pct": round(int(exceed_counts[50.0][peak_i]) / n_land * 100.0, 2),
                "union_affected_pixels_ge_50mm": int(np.sum(union_2d)),
                "spatially_connected_components": n_comp,
                "peak_national_mean_mm": round(float(np.max(nat_daily_mean[s_i:e_i + 1])), 3),
                "peak_single_pixel_mm": round(float(np.max(nat_daily_max[s_i:e_i + 1])), 2),
                "episode_mean_total_mm": round(float(np.sum(nat_daily_mean[s_i:e_i + 1])), 2),
                "is_2026_partial": dates[s_i][:4] == "2026",
            })

    return {
        "product": product.upper(),
        "dates": dates,
        "land_mask": land_mask,
        "rc_to_land_idx": rc_to_land_idx,
        "mat": mat,
        "annual_rows": annual_rows,
        "monthly_seasonal_rows": monthly_seasonal_rows,
        "dist_extreme_rows": dist_extreme_rows,
        "dist_rolling_rows": dist_rolling_rows,
        "episode_rows": episode_rows,
        "maps": map_paths,
        "complete_years_range": yr_tag,
        "complete_years_count": len(complete_years_set),
    }


def compare_desinventar_historical(
    rnl_res: dict[str, Any],
    sat_res: dict[str, Any],
    districts: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Compare consolidated spatially-eligible DesInventar episodes with CHIRPS RNL & SAT."""
    ev_data = json.loads(DESINV_EVIDENCE_PATH.read_text(encoding="utf-8"))
    grp_data = json.loads(DESINV_GROUPS_PATH.read_text(encoding="utf-8"))

    # 1. Preserve all 2,300 DesInventar records by spatial confidence & eligibility
    status_counts = Counter(
        (r["confidence_classification"], bool(r["spatially_eligible_for_evidence"]))
        for r in ev_data["records"]
    )
    status_rows = [
        {
            "confidence_classification": cls,
            "spatially_eligible_for_evidence": elig,
            "record_count": cnt,
            "pct_of_2300": round(cnt / len(ev_data["records"]) * 100.0, 2),
        }
        for (cls, elig), cnt in sorted(status_counts.items())
    ]

    # Map original_record_id -> consolidation group metadata
    rec_to_group: dict[str, dict[str, Any]] = {}
    for g in grp_data["groups"]:
        for rid in g["original_record_ids"]:
            rec_to_group[str(rid)] = {
                "proposed_group_id": g["proposed_group_id"],
                "group_confidence": g["confidence_classification"],
            }

    # Consolidate spatially eligible records to unique (event_date, district) episodes
    eligible_recs = [r for r in ev_data["records"] if r["spatially_eligible_for_evidence"] and r["date_valid"]]
    episodes_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for r in eligible_recs:
        key = (r["event_date"], r["district"])
        ginfo = rec_to_group.get(str(r["original_record_id"]), {"proposed_group_id": "", "group_confidence": "UNKNOWN"})
        if key not in episodes_by_key:
            episodes_by_key[key] = {
                "event_date": r["event_date"],
                "district": r["district"],
                "record_count": 0,
                "event_types": set(),
                "group_ids": set(),
                "group_confidences": set(),
                "confidence_classes": set(),
            }
        ep = episodes_by_key[key]
        ep["record_count"] += 1
        ep["event_types"].add(r["event_type"])
        ep["group_ids"].add(ginfo["proposed_group_id"])
        ep["group_confidences"].add(ginfo["group_confidence"])
        ep["confidence_classes"].add(r["confidence_classification"])

    dist_lookup = {d["adm2_name"]: d for d in districts}
    episode_comp_rows: list[dict[str, Any]] = []
    bg_summary_rows: list[dict[str, Any]] = []

    for prod_res in (rnl_res, sat_res):
        prod = prod_res["product"]
        dates = prod_res["dates"]
        date_to_idx = {dt: i for i, dt in enumerate(dates)}
        rc_map = prod_res["rc_to_land_idx"]
        mat = prod_res["mat"]

        # Precompute district daily mean & max series for Ratnapura & Kalutara
        dist_series: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for dname in ("Ratnapura", "Kalutara"):
            dys, dxs = np.where(dist_lookup[dname]["mask"])
            d_idx = np.array([rc_map[(int(r), int(c))] for r, c in zip(dys.tolist(), dxs.tolist())], dtype=np.int32)
            d_sub = mat[:, d_idx]
            dist_series[dname] = (np.nanmean(d_sub, axis=1), np.nanmax(d_sub, axis=1))

        # DesInventar temporal span within this product (through 2019-12-31)
        di_end_yr = 2019
        ev_indices_by_dist: dict[str, set[int]] = {"Ratnapura": set(), "Kalutara": set()}

        ev_metrics_by_dist: dict[str, dict[str, list[float]]] = {
            dname: {"day0": [], "prev3": [], "prev7": [], "prev14": []}
            for dname in ("Ratnapura", "Kalutara")
        }

        for (edate, dname), ep in sorted(episodes_by_key.items()):
            if edate not in date_to_idx or dname not in dist_series:
                continue
            ti = date_to_idx[edate]
            if ti < 14:
                continue
            d_mean, d_max = dist_series[dname]
            day0_m = float(d_mean[ti])
            day0_x = float(d_max[ti])
            prev3_m = float(np.sum(d_mean[ti - 3:ti]))
            prev7_m = float(np.sum(d_mean[ti - 7:ti]))
            prev14_m = float(np.sum(d_mean[ti - 14:ti]))

            ev_indices_by_dist[dname].add(ti)
            ev_metrics_by_dist[dname]["day0"].append(day0_m)
            ev_metrics_by_dist[dname]["prev3"].append(prev3_m)
            ev_metrics_by_dist[dname]["prev7"].append(prev7_m)
            ev_metrics_by_dist[dname]["prev14"].append(prev14_m)

            episode_comp_rows.append({
                "product": prod,
                "event_date": edate,
                "district": dname,
                "consolidated_datacards": ep["record_count"],
                "event_types": ";".join(sorted(ep["event_types"])),
                "group_ids": ";".join(sorted(ep["group_ids"])),
                "group_confidences": ";".join(sorted(ep["group_confidences"])),
                "spatial_confidences": ";".join(sorted(ep["confidence_classes"])),
                "dist_mean_day0_mm": round(day0_m, 3),
                "dist_max_day0_mm": round(day0_x, 2),
                "dist_mean_prev3d_mm": round(prev3_m, 2),
                "dist_mean_prev7d_mm": round(prev7_m, 2),
                "dist_mean_prev14d_mm": round(prev14_m, 2),
            })

        # Explicit background sample: all non-event days in 1981/1998..2019 in each district (ti >= 14)
        valid_bg_t = [i for i, dt in enumerate(dates) if i >= 14 and int(dt[:4]) <= di_end_yr]
        for dname in ("Ratnapura", "Kalutara"):
            d_mean, _ = dist_series[dname]
            bg_t = [i for i in valid_bg_t if i not in ev_indices_by_dist[dname]]
            bg_day0 = np.array([d_mean[i] for i in bg_t], dtype=np.float64)
            bg_prev3 = np.array([np.sum(d_mean[i - 3:i]) for i in bg_t], dtype=np.float64)
            bg_prev7 = np.array([np.sum(d_mean[i - 7:i]) for i in bg_t], dtype=np.float64)
            bg_prev14 = np.array([np.sum(d_mean[i - 14:i]) for i in bg_t], dtype=np.float64)

            for metric_name, ev_vals, bg_arr in (
                ("day0_mm", ev_metrics_by_dist[dname]["day0"], bg_day0),
                ("prev_3d_mm", ev_metrics_by_dist[dname]["prev3"], bg_prev3),
                ("prev_7d_mm", ev_metrics_by_dist[dname]["prev7"], bg_prev7),
                ("prev_14d_mm", ev_metrics_by_dist[dname]["prev14"], bg_prev14),
            ):
                ev_arr = np.asarray(ev_vals, dtype=np.float64)
                bg_summary_rows.append({
                    "product": prod,
                    "district": dname,
                    "metric": metric_name,
                    "background_window": f"{dates[14][:4]}-{di_end_yr} non-event days",
                    "event_episodes_n": int(ev_arr.size),
                    "background_days_n": int(bg_arr.size),
                    "event_mean_mm": round(float(np.mean(ev_arr)), 2),
                    "event_median_mm": round(float(np.median(ev_arr)), 2),
                    "event_p90_mm": round(float(np.percentile(ev_arr, 90.0)), 2),
                    "background_mean_mm": round(float(np.mean(bg_arr)), 2),
                    "background_median_mm": round(float(np.median(bg_arr)), 2),
                    "background_p90_mm": round(float(np.percentile(bg_arr, 90.0)), 2),
                    "mean_diff_event_minus_bg_mm": round(float(np.mean(ev_arr) - np.mean(bg_arr)), 2),
                    "median_diff_event_minus_bg_mm": round(float(np.median(ev_arr) - np.median(bg_arr)), 2),
                })

    return status_rows, episode_comp_rows, bg_summary_rows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return {
        "path": path.relative_to(REPO_ROOT).as_posix(),
        "rows": len(rows),
        "size_bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rnl_d = np.load(RNL_NPZ, allow_pickle=False)
    ox, oy = float(rnl_d["origin"][0]), float(rnl_d["origin"][1])
    rx, ry = float(rnl_d["res"][0]), float(rnl_d["res"][1])
    valid_mask = np.any((rnl_d["data"] != float(rnl_d["nodata"][0])) & np.isfinite(rnl_d["data"]), axis=0)
    del rnl_d

    districts = assign_adm2_pixels(ox, oy, rx, ry, valid_mask)
    rnl_res = analyze_product_extremes("rnl", RNL_NPZ, districts)
    sat_res = analyze_product_extremes("sat", SAT_NPZ, districts)
    status_rows, ep_comp_rows, bg_rows = compare_desinventar_historical(rnl_res, sat_res, districts)

    csv_meta = {
        "annual_extreme_rainfall_frequency": _write_csv(OUT_DIR / "annual_extreme_rainfall_frequency.csv", rnl_res["annual_rows"] + sat_res["annual_rows"]),
        "monthly_seasonal_extreme_frequency": _write_csv(OUT_DIR / "monthly_seasonal_extreme_frequency.csv", rnl_res["monthly_seasonal_rows"] + sat_res["monthly_seasonal_rows"]),
        "district_extreme_rainfall_summary": _write_csv(OUT_DIR / "district_extreme_rainfall_summary.csv", rnl_res["dist_extreme_rows"] + sat_res["dist_extreme_rows"]),
        "district_rolling_rainfall_summary": _write_csv(OUT_DIR / "district_rolling_rainfall_summary.csv", rnl_res["dist_rolling_rows"] + sat_res["dist_rolling_rows"]),
        "candidate_rainfall_episodes": _write_csv(OUT_DIR / "candidate_rainfall_episodes.csv", rnl_res["episode_rows"] + sat_res["episode_rows"]),
        "desinventar_record_status_summary": _write_csv(OUT_DIR / "desinventar_record_status_summary.csv", status_rows),
        "desinventar_consolidated_episode_rainfall": _write_csv(OUT_DIR / "desinventar_consolidated_episode_rainfall.csv", ep_comp_rows),
        "desinventar_vs_background_summary": _write_csv(OUT_DIR / "desinventar_vs_background_summary.csv", bg_rows),
    }

    map_meta = [
        {"path": mp.relative_to(REPO_ROOT).as_posix(), "size_bytes": mp.stat().st_size, "sha256": compute_sha256(mp)}
        for mp in (rnl_res["maps"] + sat_res["maps"])
    ]

    manifest = {
        "manifest_id": "climateguard-national-extreme-rainfall-research",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "parameters": {
            "daily_thresholds_mm": list(THRESHOLDS_MM),
            "rolling_windows_days": list(ROLLING_WINDOWS),
            "cwd_threshold_mm": 1.0,
            "chd_threshold_mm": 50.0,
            "episode_trigger": f">={EPISODE_MIN_PIXELS} valid ADM0 pixels (>=1.0% of 2,357) exceeding 50 mm/day",
            "episode_separation_rule": f"merge gaps <= {EPISODE_MAX_GAP_DAYS} day; >= {EPISODE_MAX_GAP_DAYS + 1} non-qualifying days separates episodes",
            "complete_years_only_for_climatology": True,
            "rnl_complete_years": rnl_res["complete_years_range"],
            "sat_complete_years": sat_res["complete_years_range"],
        },
        "input_checksums": {
            "rnl_npz_sha256": compute_sha256(RNL_NPZ),
            "sat_npz_sha256": compute_sha256(SAT_NPZ),
            "adm2_geojson_sha256": compute_sha256(ADM2_PATH),
            "desinventar_evidence_sha256": compute_sha256(DESINV_EVIDENCE_PATH),
            "desinventar_groups_sha256": compute_sha256(DESINV_GROUPS_PATH),
        },
        "summary_counts": {
            "rnl_candidate_episodes": len(rnl_res["episode_rows"]),
            "sat_candidate_episodes": len(sat_res["episode_rows"]),
            "desinventar_total_records": 2300,
            "desinventar_eligible_records": 1014,
            "desinventar_consolidated_episode_comparisons": len(ep_comp_rows),
        },
        "csv_outputs": csv_meta,
        "map_outputs": map_meta,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. Wrote {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
