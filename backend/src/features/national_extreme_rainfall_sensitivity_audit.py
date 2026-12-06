"""Independent Scientific Sensitivity and Integrity Audit of National Extreme Rainfall Research.

Preserves all original datasets and previously generated outputs untouched.
Writes all audit outputs under data/processed/national/rainfall/extremes/sensitivity/
and data/manifests/national-extreme-rainfall-sensitivity-manifest.json.
"""

from __future__ import annotations

import calendar
import csv
import json
import math
import sys
from collections import Counter, deque
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))
from acquisition_utils import compute_sha256  # noqa: E402

RNL_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_rnl_daily" / "chirps_v3_rnl_daily_lka_adm0.npz"
SAT_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_sat_daily" / "chirps_v3_sat_daily_lka_adm0.npz"
ADM2_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin2.geojson"
ORIG_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-extreme-rainfall-manifest.json"
DESINV_EVIDENCE_PATH = REPO_ROOT / "data" / "processed" / "desinventar" / "desinventar_chirps_spatial_evidence.json"
DESINV_GROUPS_PATH = REPO_ROOT / "data" / "processed" / "desinventar" / "desinventar_event_grouping_research.json"

SENS_DIR = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "extremes" / "sensitivity"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-extreme-rainfall-sensitivity-manifest.json"

THRESHOLDS_MM = (25.0, 50.0, 75.0, 100.0)
COVERAGE_PCTS = (0.5, 1.0, 2.0, 5.0)
GAP_DAYS = (0, 1, 2)
SEASONS = {
    "NE_Monsoon_DJF": {12, 1, 2},
    "First_InterMonsoon_MAM": {3, 4, 5},
    "SW_Monsoon_JJAS": {6, 7, 8, 9},
    "Second_InterMonsoon_ON": {10, 11},
}


def _points_in_ring_np(px: np.ndarray, py: np.ndarray, ring: list[list[float]]) -> np.ndarray:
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
        districts.append({"adm2_pcode": props["adm2_pcode"], "adm2_name": props["adm2_name"], "mask": mask_2d})
    return districts


def _count_connected_components(mask_2d: np.ndarray) -> int:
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


def _rolling_sum_2d(mat: np.ndarray, window: int) -> np.ndarray:
    t_len, n_px = mat.shape
    valid = np.isfinite(mat)
    cs = np.zeros((t_len + 1, n_px), dtype=np.float64)
    np.cumsum(np.where(valid, mat, 0.0), axis=0, out=cs[1:])
    bad_cs = np.zeros((t_len + 1, n_px), dtype=np.int32)
    np.cumsum((~valid).astype(np.int32), axis=0, out=bad_cs[1:])
    sums = (cs[window:] - cs[:-window]).astype(np.float32)
    sums[(bad_cs[window:] - bad_cs[:-window]) > 0] = np.nan
    return sums


def verify_original_outputs() -> dict[str, Any]:
    """Verify SHA-256s and row counts of original extreme-rainfall outputs."""
    m = json.loads(ORIG_MANIFEST.read_text(encoding="utf-8"))
    for k, info in m["csv_outputs"].items():
        p = REPO_ROOT / info["path"]
        assert p.exists() and compute_sha256(p) == info["sha256"], f"Original CSV mismatch: {k}"
    for info in m["map_outputs"]:
        p = REPO_ROOT / info["path"]
        assert p.exists() and compute_sha256(p) == info["sha256"], f"Original map mismatch: {info['path']}"
    return {
        "verified_csv_count": len(m["csv_outputs"]),
        "verified_map_count": len(m["map_outputs"]),
        "original_rnl_episodes": m["summary_counts"]["rnl_candidate_episodes"],
        "original_sat_episodes": m["summary_counts"]["sat_candidate_episodes"],
    }


def load_product_matrix(npz_path: Path) -> dict[str, Any]:
    d = np.load(npz_path, allow_pickle=False)
    arr = d["data"].astype(np.float32)
    dates: list[str] = d["dates"].tolist()
    nd = float(d["nodata"][0])
    valid_3d = (arr != nd) & np.isfinite(arr) & (arr >= 0.0)
    land_mask = np.any(valid_3d, axis=0)
    ly, lx = np.where(land_mask)
    mat = np.where(valid_3d[:, ly, lx], arr[:, ly, lx], np.nan)
    return {
        "dates": dates,
        "shape": arr.shape,
        "origin": (float(d["origin"][0]), float(d["origin"][1])),
        "res": (float(d["res"][0]), float(d["res"][1])),
        "land_mask": land_mask,
        "ly": ly,
        "lx": lx,
        "mat": mat,
    }


def run_episode_sensitivity(prod_name: str, pdata: dict[str, Any]) -> list[dict[str, Any]]:
    mat = pdata["mat"]
    ly, lx = pdata["ly"], pdata["lx"]
    _, h, w = pdata["shape"]
    n_land = int(ly.size)
    rows: list[dict[str, Any]] = []

    for th in THRESHOLDS_MM:
        exceed_bool = mat >= th
        exceed_cnt = np.sum(exceed_bool, axis=1)
        for pct in COVERAGE_PCTS:
            min_px = int(math.ceil(pct / 100.0 * n_land))
            qual_idx = np.where(exceed_cnt >= min_px)[0].tolist()
            for gap in GAP_DAYS:
                if not qual_idx:
                    rows.append({
                        "product": prod_name,
                        "threshold_mm": int(th),
                        "coverage_pct": pct,
                        "min_pixels": min_px,
                        "max_gap_days": gap,
                        "episode_count": 0,
                        "median_duration_days": 0.0,
                        "p90_duration_days": 0.0,
                        "max_duration_days": 0,
                        "median_peak_pixels": 0.0,
                        "max_peak_pixels": 0,
                        "median_connected_components": 0.0,
                        "max_connected_components": 0,
                    })
                    continue

                groups: list[list[int]] = [[qual_idx[0]]]
                for idx in qual_idx[1:]:
                    if idx - groups[-1][-1] <= (gap + 1):
                        groups[-1].append(idx)
                    else:
                        groups.append([idx])

                durs = []
                peaks = []
                comps = []
                for g in groups:
                    durs.append(g[-1] - g[0] + 1)
                    peaks.append(int(max(exceed_cnt[t] for t in g)))
                    union_2d = np.zeros((h, w), dtype=bool)
                    for t in g:
                        hit = exceed_bool[t]
                        union_2d[ly[hit], lx[hit]] = True
                    comps.append(_count_connected_components(union_2d))

                rows.append({
                    "product": prod_name,
                    "threshold_mm": int(th),
                    "coverage_pct": pct,
                    "min_pixels": min_px,
                    "max_gap_days": gap,
                    "episode_count": len(groups),
                    "median_duration_days": round(float(np.median(durs)), 2),
                    "p90_duration_days": round(float(np.percentile(durs, 90.0)), 2),
                    "max_duration_days": int(max(durs)),
                    "median_peak_pixels": round(float(np.median(peaks)), 1),
                    "max_peak_pixels": int(max(peaks)),
                    "median_connected_components": round(float(np.median(comps)), 1),
                    "max_connected_components": int(max(comps)),
                })
    return rows


def run_desinventar_integrity_and_matched_bg(
    rnl_data: dict[str, Any],
    sat_data: dict[str, Any],
    districts: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ev_data = json.loads(DESINV_EVIDENCE_PATH.read_text(encoding="utf-8"))
    grp_data = json.loads(DESINV_GROUPS_PATH.read_text(encoding="utf-8"))

    rec_to_group: dict[str, dict[str, Any]] = {}
    for g in grp_data["groups"]:
        for rid in g["original_record_ids"]:
            rec_to_group[str(rid)] = {"gid": g["proposed_group_id"], "gconf": g["confidence_classification"]}

    eligible = [r for r in ev_data["records"] if r["spatially_eligible_for_evidence"] and r["date_valid"]]
    ep_map: dict[tuple[str, str], dict[str, Any]] = {}
    for r in eligible:
        k = (r["event_date"], r["district"])
        if k not in ep_map:
            ep_map[k] = {"date": r["event_date"], "district": r["district"], "serials": set(), "gids": set(), "recs": 0}
        ep_map[k]["recs"] += 1
        ep_map[k]["serials"].add(r["serial"])
        ep_map[k]["gids"].add(rec_to_group[str(r["original_record_id"])]["gid"])

    # 1. Audit seasonality & temporal clustering of consolidated episodes
    audit_rows: list[dict[str, Any]] = []
    for dname in ("Ratnapura", "Kalutara"):
        d_eps = sorted([v for v in ep_map.values() if v["district"] == dname], key=lambda x: x["date"])
        d_dates = [date.fromisoformat(e["date"]) for e in d_eps]
        gaps = [(d_dates[i] - d_dates[i - 1]).days for i in range(1, len(d_dates))]
        mo_counts = Counter(dt.month for dt in d_dates)
        # Share in May + Oct-Nov (peak monsoon/inter-monsoon) vs 2000s decade
        peak_mos = sum(mo_counts[m] for m in (5, 10, 11))
        dec_2000s = sum(1 for dt in d_dates if 2000 <= dt.year <= 2009)
        unique_serials = len(set().union(*(e["serials"] for e in d_eps)))
        audit_rows.append({
            "district": dname,
            "eligible_datacards": sum(e["recs"] for e in d_eps),
            "consolidated_date_district_episodes": len(d_eps),
            "unique_serial_codes": unique_serials,
            "episodes_within_3d_of_prior": sum(1 for g in gaps if g <= 3),
            "episodes_within_7d_of_prior": sum(1 for g in gaps if g <= 7),
            "may_oct_nov_episode_pct": round(peak_mos / len(d_eps) * 100.0, 2),
            "decade_2000s_episode_pct": round(dec_2000s / len(d_eps) * 100.0, 2),
        })

    # 2. Seasonally matched + buffered background comparison with episode-level bootstrap CIs
    rng = np.random.default_rng(42)
    dist_lookup = {d["adm2_name"]: d for d in districts}
    matched_rows: list[dict[str, Any]] = []

    for prod_name, pdata in (("RNL", rnl_data), ("SAT", sat_data)):
        dates = pdata["dates"]
        date_to_idx = {dt: i for i, dt in enumerate(dates)}
        rc_map = {(int(r), int(c)): i for i, (r, c) in enumerate(zip(pdata["ly"].tolist(), pdata["lx"].tolist()))}
        mat = pdata["mat"]
        months_arr = np.array([int(dt[5:7]) for dt in dates])
        years_arr = np.array([int(dt[:4]) for dt in dates])

        for dname in ("Ratnapura", "Kalutara"):
            dys, dxs = np.where(dist_lookup[dname]["mask"])
            d_idx = np.array([rc_map[(int(r), int(c))] for r, c in zip(dys.tolist(), dxs.tolist())], dtype=np.int32)
            d_mean = np.nanmean(mat[:, d_idx], axis=1)

            ev_t = sorted([
                date_to_idx[k[0]] for k in ep_map
                if k[1] == dname and k[0] in date_to_idx and date_to_idx[k[0]] >= 14
            ])
            # Exclude +/- 3 days around any event day from the clean background pool
            excl = set()
            for ti in ev_t:
                for off in range(-3, 4):
                    excl.add(ti + off)

            bg_by_month: dict[int, list[int]] = {m: [] for m in range(1, 13)}
            bg_all: list[int] = []
            for ti in range(14, len(dates)):
                if years_arr[ti] <= 2019 and ti not in excl:
                    bg_by_month[int(months_arr[ti])].append(ti)
                    bg_all.append(ti)

            def _extract_metrics(indices: list[int]) -> dict[str, np.ndarray]:
                idx_a = np.asarray(indices, dtype=np.int32)
                return {
                    "day0_mm": d_mean[idx_a],
                    "prev_3d_mm": np.array([np.sum(d_mean[i - 3:i]) for i in indices], dtype=np.float64),
                    "prev_7d_mm": np.array([np.sum(d_mean[i - 7:i]) for i in indices], dtype=np.float64),
                    "prev_14d_mm": np.array([np.sum(d_mean[i - 14:i]) for i in indices], dtype=np.float64),
                }

            ev_m = _extract_metrics(ev_t)
            bg_unmatched_m = _extract_metrics(bg_all)
            # Seasonally matched background: sample 10x per event from the exact same calendar month (without replacement if possible)
            ev_months = [int(months_arr[i]) for i in ev_t]
            matched_bg_indices: list[int] = []
            for mo in ev_months:
                pool = bg_by_month[mo]
                chosen = rng.choice(pool, size=min(10, len(pool)), replace=False).tolist()
                matched_bg_indices.extend(chosen)
            bg_matched_m = _extract_metrics(matched_bg_indices)

            for mname in ("day0_mm", "prev_3d_mm", "prev_7d_mm", "prev_14d_mm"):
                ev_v = ev_m[mname]
                um_v = bg_unmatched_m[mname]
                sm_v = bg_matched_m[mname]
                # Episode-level bootstrap (1,000 resamples) for event_mean - matched_bg_mean & median diff
                n_ev = ev_v.size
                n_sm = sm_v.size
                boot_mean_diffs = np.empty(1000, dtype=np.float64)
                boot_med_diffs = np.empty(1000, dtype=np.float64)
                for b in range(1000):
                    eb = ev_v[rng.integers(0, n_ev, size=n_ev)]
                    sb = sm_v[rng.integers(0, n_sm, size=n_sm)]
                    boot_mean_diffs[b] = np.mean(eb) - np.mean(sb)
                    boot_med_diffs[b] = np.median(eb) - np.median(sb)

                matched_rows.append({
                    "product": prod_name,
                    "district": dname,
                    "metric": mname,
                    "event_episodes_n": int(n_ev),
                    "matched_bg_n": int(n_sm),
                    "event_mean_mm": round(float(np.mean(ev_v)), 2),
                    "event_median_mm": round(float(np.median(ev_v)), 2),
                    "unmatched_bg_mean_mm": round(float(np.mean(um_v)), 2),
                    "matched_bg_mean_mm": round(float(np.mean(sm_v)), 2),
                    "matched_bg_median_mm": round(float(np.median(sm_v)), 2),
                    "unmatched_mean_diff_mm": round(float(np.mean(ev_v) - np.mean(um_v)), 2),
                    "matched_mean_diff_mm": round(float(np.mean(ev_v) - np.mean(sm_v)), 2),
                    "matched_mean_diff_ci95_low": round(float(np.percentile(boot_mean_diffs, 2.5)), 2),
                    "matched_mean_diff_ci95_high": round(float(np.percentile(boot_mean_diffs, 97.5)), 2),
                    "matched_median_diff_mm": round(float(np.median(ev_v) - np.median(sm_v)), 2),
                    "matched_median_diff_ci95_low": round(float(np.percentile(boot_med_diffs, 2.5)), 2),
                    "matched_median_diff_ci95_high": round(float(np.percentile(boot_med_diffs, 97.5)), 2),
                })

    return audit_rows, matched_rows


def run_rnl_sat_disagreement_audit(
    rnl_data: dict[str, Any],
    sat_data: dict[str, Any],
    districts: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Compare RNL vs SAT on the exact common period (1998-2025 complete years = 10,227 days)."""
    r_idx = {dt: i for i, dt in enumerate(rnl_data["dates"])}
    s_idx = {dt: i for i, dt in enumerate(sat_data["dates"])}
    common_comp_dates = sorted([dt for dt in (set(r_idx) & set(s_idx)) if int(dt[:4]) <= 2025])
    ri = [r_idx[dt] for dt in common_comp_dates]
    si = [s_idx[dt] for dt in common_comp_dates]

    rmat = rnl_data["mat"][ri]  # (10227, 2357)
    smat = sat_data["mat"][si]
    months = np.array([int(dt[5:7]) for dt in common_comp_dates])

    # 1. Disagreement by month, season, and threshold
    period_rows: list[dict[str, Any]] = []
    scopes: list[tuple[str, np.ndarray]] = [("overall_1998_2025", np.ones(len(common_comp_dates), dtype=bool))]
    for mo in range(1, 13):
        scopes.append((f"M{mo:02d}", months == mo))
    for sname, smos in SEASONS.items():
        scopes.append((sname, np.array([int(m) in smos for m in months])))

    r_nat = np.nanmean(rmat, axis=1)
    s_nat = np.nanmean(smat, axis=1)

    for scope_name, mask in scopes:
        r_sub = rmat[mask]
        s_sub = smat[mask]
        rn = r_nat[mask]
        sn = s_nat[mask]
        diff_n = rn - sn
        for th in THRESHOLDS_MM:
            rh = r_sub >= th
            sh = s_sub >= th
            rf = float(np.mean(rh) * 100.0)
            sf = float(np.mean(sh) * 100.0)
            inter = int(np.sum(rh & sh))
            union = int(np.sum(rh | sh))
            period_rows.append({
                "scope": scope_name,
                "days": int(np.sum(mask)),
                "threshold_mm": int(th),
                "rnl_freq_pct": round(rf, 4),
                "sat_freq_pct": round(sf, 4),
                "sat_to_rnl_ratio": round(sf / rf, 3) if rf > 0 else "",
                "pixel_day_csi_jaccard": round(inter / union, 4) if union > 0 else "",
                "nat_mean_mae_mm": round(float(np.mean(np.abs(diff_n))), 3),
                "nat_mean_rmse_mm": round(float(np.sqrt(np.mean(diff_n * diff_n))), 3),
                "nat_mean_pearson_r": round(float(np.corrcoef(rn, sn)[0, 1]), 4),
            })

    # 2. Disagreement by ADM2 district (common 1998-2025)
    rc_map = {(int(r), int(c)): i for i, (r, c) in enumerate(zip(rnl_data["ly"].tolist(), rnl_data["lx"].tolist()))}
    dist_rows: list[dict[str, Any]] = []
    for dist in districts:
        dys, dxs = np.where(dist["mask"])
        d_idx = np.array([rc_map[(int(r), int(c))] for r, c in zip(dys.tolist(), dxs.tolist())], dtype=np.int32)
        rd = rmat[:, d_idx]
        sd = smat[:, d_idx]
        rd_mean = np.nanmean(rd, axis=1)
        sd_mean = np.nanmean(sd, axis=1)
        diff = rd_mean - sd_mean
        rf50 = float(np.mean(rd >= 50.0) * 100.0)
        sf50 = float(np.mean(sd >= 50.0) * 100.0)
        rf100 = float(np.mean(rd >= 100.0) * 100.0)
        sf100 = float(np.mean(sd >= 100.0) * 100.0)
        dist_rows.append({
            "adm2_pcode": dist["adm2_pcode"],
            "adm2_name": dist["adm2_name"],
            "rnl_freq_50mm_pct": round(rf50, 4),
            "sat_freq_50mm_pct": round(sf50, 4),
            "sat_minus_rnl_50mm_pct": round(sf50 - rf50, 4),
            "rnl_freq_100mm_pct": round(rf100, 4),
            "sat_freq_100mm_pct": round(sf100, 4),
            "dist_daily_mae_mm": round(float(np.mean(np.abs(diff))), 3),
            "dist_daily_rmse_mm": round(float(np.sqrt(np.mean(diff * diff))), 3),
            "dist_daily_pearson_r": round(float(np.corrcoef(rd_mean, sd_mean)[0, 1]), 4),
        })

    # 3. Rolling 1/3/7/14-day accumulation agreement (common 1998-2025)
    rolling_rows: list[dict[str, Any]] = []
    for wlen in (1, 3, 7, 14):
        rr = rmat if wlen == 1 else _rolling_sum_2d(rmat, wlen)
        sr = smat if wlen == 1 else _rolling_sum_2d(smat, wlen)
        r_nat_w = np.nanmean(rr, axis=1)
        s_nat_w = np.nanmean(sr, axis=1)
        diff_w = r_nat_w - s_nat_w
        px_diff = rr - sr
        rolling_rows.append({
            "window_days": wlen,
            "samples_days": int(rr.shape[0]),
            "nat_mean_mae_mm": round(float(np.mean(np.abs(diff_w))), 3),
            "nat_mean_rmse_mm": round(float(np.sqrt(np.mean(diff_w * diff_w))), 3),
            "nat_mean_pearson_r": round(float(np.corrcoef(r_nat_w, s_nat_w)[0, 1]), 4),
            "pixel_mae_mm": round(float(np.nanmean(np.abs(px_diff))), 3),
            "pixel_rmse_mm": round(float(np.sqrt(np.nanmean(px_diff * px_diff))), 3),
            "rnl_max_pixel_mm": round(float(np.nanmax(rr)), 2),
            "sat_max_pixel_mm": round(float(np.nanmax(sr)), 2),
        })

    return period_rows, dist_rows, rolling_rows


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
    SENS_DIR.mkdir(parents=True, exist_ok=True)
    orig_check = verify_original_outputs()
    rnl_data = load_product_matrix(RNL_NPZ)
    sat_data = load_product_matrix(SAT_NPZ)
    ox, oy = rnl_data["origin"]
    rx, ry = rnl_data["res"]
    districts = assign_adm2_pixels(ox, oy, rx, ry, rnl_data["land_mask"])

    sens_rows = run_episode_sensitivity("RNL", rnl_data) + run_episode_sensitivity("SAT", sat_data)
    audit_rows, matched_rows = run_desinventar_integrity_and_matched_bg(rnl_data, sat_data, districts)
    period_rows, dist_rows, rolling_rows = run_rnl_sat_disagreement_audit(rnl_data, sat_data, districts)

    csv_meta = {
        "episode_threshold_sensitivity": _write_csv(SENS_DIR / "episode_threshold_sensitivity.csv", sens_rows),
        "desinventar_seasonality_and_clustering_audit": _write_csv(SENS_DIR / "desinventar_seasonality_and_clustering_audit.csv", audit_rows),
        "desinventar_matched_background_audit": _write_csv(SENS_DIR / "desinventar_matched_background_audit.csv", matched_rows),
        "rnl_sat_disagreement_by_period_threshold": _write_csv(SENS_DIR / "rnl_sat_disagreement_by_period_threshold.csv", period_rows),
        "rnl_sat_disagreement_by_district": _write_csv(SENS_DIR / "rnl_sat_disagreement_by_district.csv", dist_rows),
        "rnl_sat_rolling_agreement": _write_csv(SENS_DIR / "rnl_sat_rolling_agreement.csv", rolling_rows),
    }

    manifest = {
        "manifest_id": "climateguard-national-extreme-rainfall-sensitivity-audit",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "original_outputs_verified": orig_check,
        "sensitivity_grid": {
            "thresholds_mm": list(THRESHOLDS_MM),
            "coverage_pcts": list(COVERAGE_PCTS),
            "max_gap_days": list(GAP_DAYS),
            "combinations_per_product": 48,
        },
        "bootstrap_config": {"resamples": 1000, "seed": 42, "level": "episode_level"},
        "csv_outputs": csv_meta,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"AUDIT_DONE. Wrote {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
