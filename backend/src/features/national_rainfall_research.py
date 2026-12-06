"""Descriptive exploratory analysis of Sri Lanka national CHIRPS v3.0 RNL and SAT daily rainfall.

Analyzes RNL (1981-2026) and SAT (1998-2026) strictly separately:
- Temporal analysis (complete years 1981-2025 / 1998-2025 for full-year stats; 2026 marked incomplete)
- Rolling extremes (Rx1day, Rx3day, Rx7day, Rx14day) without zero-filling missing dates
- 25-district ADM2 spatial summaries via exact pixel-centre point-in-polygon assignment
- Climatology & heavy-rainfall (>=50 mm/day) GeoTIFF maps
- Common-period (1998-2026) RNL vs SAT comparison (Pearson r, bias, MAE, RMSE, spatial disagreement)
"""

from __future__ import annotations

import calendar
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))
from acquisition_utils import compute_sha256  # noqa: E402
from gis_pure_utils import point_in_geometry, write_simple_geotiff  # noqa: E402

RNL_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_rnl_daily" / "chirps_v3_rnl_daily_lka_adm0.npz"
SAT_NPZ = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "chirps_v3_sat_daily" / "chirps_v3_sat_daily_lka_adm0.npz"
ADM2_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin2.geojson"

OUT_DIR = REPO_ROOT / "data" / "processed" / "national" / "rainfall" / "analysis"
MAPS_DIR = OUT_DIR / "maps"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-rainfall-analysis-manifest.json"

NODATA = -9999.0
SEASONS = {
    "NE_Monsoon_DJF": {12, 1, 2},
    "First_InterMonsoon_MAM": {3, 4, 5},
    "SW_Monsoon_JJAS": {6, 7, 8, 9},
    "Second_InterMonsoon_ON": {10, 11},
}


def _rolling_sum_valid(series: np.ndarray, window: int) -> np.ndarray:
    """Compute rolling sum where all `window` consecutive days are finite (never fills NaN as 0)."""
    if series.size < window:
        return np.array([], dtype=np.float64)
    cs = np.empty(series.size + 1, dtype=np.float64)
    cs[0] = 0.0
    np.cumsum(np.where(np.isfinite(series), series, 0.0), out=cs[1:])
    nan_cs = np.empty(series.size + 1, dtype=np.int32)
    nan_cs[0] = 0
    np.cumsum((~np.isfinite(series)).astype(np.int32), out=nan_cs[1:])
    sums = cs[window:] - cs[:-window]
    bad = nan_cs[window:] - nan_cs[:-window]
    return sums[bad == 0]


def _points_in_ring_np(px: np.ndarray, py: np.ndarray, ring: list[list[float]]) -> np.ndarray:
    """Vectorized ray-casting point-in-ring test for 1D arrays px, py."""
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
    crossings = cond_y & (qx < x_int)
    out[in_bbox] = (np.sum(crossings, axis=1) % 2) == 1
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
            px = lon_all[rem_idx]
            py = lat_all[rem_idx]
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


def analyze_product(
    product: str,
    npz_path: Path,
    districts: list[dict[str, Any]],
) -> dict[str, Any]:
    d = np.load(npz_path, allow_pickle=False)
    arr = d["data"].astype(np.float32)  # (T, H, W)
    dates = d["dates"].tolist()
    ox, oy = float(d["origin"][0]), float(d["origin"][1])
    rx, ry = float(d["res"][0]), float(d["res"][1])
    nd = float(d["nodata"][0])
    t_len, h, w = arr.shape

    valid_3d = (arr != nd) & np.isfinite(arr) & (arr >= 0.0)
    land_mask = np.any(valid_3d, axis=0)
    arr_nan = np.where(valid_3d, arr, np.nan)

    # National daily mean series (mm/day) across valid land pixels
    nat_daily_mean = np.nanmean(arr_nan[:, land_mask], axis=1)
    nat_daily_max_px = np.nanmax(arr_nan[:, land_mask], axis=1)

    years = np.array([int(s[:4]) for s in dates])
    months = np.array([int(s[5:7]) for s in dates])

    # Annual summary
    annual_rows: list[dict[str, Any]] = []
    complete_annual_totals: list[float] = []
    for yr in sorted(set(years.tolist())):
        ymask = years == yr
        expected_days = 366 if calendar.isleap(yr) else 365
        obs_days = int(np.sum(ymask))
        is_complete = obs_days == expected_days
        y_series = nat_daily_mean[ymask]
        y_px_max = nat_daily_max_px[ymask]

        mean_d = float(np.nanmean(y_series))
        acc_mm = float(np.nansum(y_series))
        wet1 = int(np.sum(y_series >= 1.0))
        heavy50_px = int(np.sum(y_px_max >= 50.0))

        rx1 = float(np.nanmax(y_series))
        r3 = _rolling_sum_valid(y_series, 3)
        r7 = _rolling_sum_valid(y_series, 7)
        r14 = _rolling_sum_valid(y_series, 14)

        annual_rows.append({
            "product": product.upper(),
            "year": yr,
            "days_observed": obs_days,
            "expected_days": expected_days,
            "is_complete_year": is_complete,
            "mean_daily_mm": round(mean_d, 3),
            "annual_accumulated_mm": round(acc_mm, 2),
            "wet_days_ge_1mm": wet1,
            "wet_day_freq_1mm_pct": round(wet1 / obs_days * 100.0, 2),
            "days_any_pixel_ge_50mm": heavy50_px,
            "rx1day_national_mean_mm": round(rx1, 3),
            "rx3day_national_mean_mm": round(float(np.max(r3)), 3) if r3.size else "",
            "rx7day_national_mean_mm": round(float(np.max(r7)), 3) if r7.size else "",
            "rx14day_national_mean_mm": round(float(np.max(r14)), 3) if r14.size else "",
        })
        if is_complete:
            complete_annual_totals.append(acc_mm)

    # Complete-year mask (excludes incomplete 2026)
    complete_years_set = {r["year"] for r in annual_rows if r["is_complete_year"]}
    comp_mask = np.array([y in complete_years_set for y in years])
    comp_series = nat_daily_mean[comp_mask]
    comp_years = years[comp_mask]
    comp_months = months[comp_mask]

    # Monthly climatology (complete years only)
    monthly_rows: list[dict[str, Any]] = []
    for mo in range(1, 13):
        mmask = comp_mask & (months == mo)
        m_series = nat_daily_mean[mmask]
        m_totals = [float(np.nansum(nat_daily_mean[mmask & (years == yr)])) for yr in sorted(complete_years_set)]
        monthly_rows.append({
            "product": product.upper(),
            "month": mo,
            "complete_years": len(complete_years_set),
            "days_sampled": int(np.sum(mmask)),
            "mean_daily_mm": round(float(np.nanmean(m_series)), 3),
            "mean_monthly_total_mm": round(float(np.mean(m_totals)), 2),
            "wet_day_freq_1mm_pct": round(float(np.sum(m_series >= 1.0) / m_series.size * 100.0), 2),
            "heavy_day_freq_10mm_pct": round(float(np.sum(m_series >= 10.0) / m_series.size * 100.0), 2),
        })

    # Extreme & variability summary (complete years)
    r3_all = _rolling_sum_valid(comp_series, 3)
    r7_all = _rolling_sum_valid(comp_series, 7)
    r14_all = _rolling_sum_valid(comp_series, 14)
    ann_mean_mm = float(np.mean(complete_annual_totals))
    ann_sd_mm = float(np.std(complete_annual_totals, ddof=1))
    extreme_row = {
        "product": product.upper(),
        "complete_years_range": f"{min(complete_years_set)}-{max(complete_years_set)}",
        "complete_years_count": len(complete_years_set),
        "mean_annual_mm": round(ann_mean_mm, 2),
        "interannual_sd_mm": round(ann_sd_mm, 2),
        "interannual_cv_pct": round(ann_sd_mm / ann_mean_mm * 100.0, 2),
        "wet_day_ge_1mm_pct": round(float(np.sum(comp_series >= 1.0) / comp_series.size * 100.0), 2),
        "moderate_day_ge_10mm_pct": round(float(np.sum(comp_series >= 10.0) / comp_series.size * 100.0), 2),
        "heavy_pixel_ge_50mm_pct": round(float(np.mean(arr_nan[comp_mask][:, land_mask] >= 50.0) * 100.0), 3),
        "very_heavy_pixel_ge_100mm_pct": round(float(np.mean(arr_nan[comp_mask][:, land_mask] >= 100.0) * 100.0), 4),
        "rx1day_national_mean_mm": round(float(np.nanmax(comp_series)), 3),
        "rx3day_national_mean_mm": round(float(np.max(r3_all)), 3),
        "rx7day_national_mean_mm": round(float(np.max(r7_all)), 3),
        "rx14day_national_mean_mm": round(float(np.max(r14_all)), 3),
        "max_single_pixel_1day_mm": round(float(np.nanmax(arr_nan[comp_mask][:, land_mask])), 2),
    }

    # District-level summaries (complete years)
    district_rows: list[dict[str, Any]] = []
    for dist in districts:
        dmask = dist["mask"]
        d_daily = np.nanmean(arr_nan[comp_mask][:, dmask], axis=1)
        d_ann = [float(np.nansum(d_daily[comp_years == yr])) for yr in sorted(complete_years_set)]
        d_mean_ann = float(np.mean(d_ann))
        d_sd_ann = float(np.std(d_ann, ddof=1))
        d_px_vals = arr_nan[comp_mask][:, dmask]
        district_rows.append({
            "product": product.upper(),
            "adm2_pcode": dist["adm2_pcode"],
            "adm2_name": dist["adm2_name"],
            "valid_pixels": dist["pixel_count"],
            "mean_daily_mm": round(float(np.nanmean(d_daily)), 3),
            "mean_annual_mm": round(d_mean_ann, 2),
            "interannual_sd_mm": round(d_sd_ann, 2),
            "interannual_cv_pct": round(d_sd_ann / d_mean_ann * 100.0, 2),
            "wet_day_freq_1mm_pct": round(float(np.sum(d_daily >= 1.0) / d_daily.size * 100.0), 2),
            "heavy_pixel_freq_50mm_pct": round(float(np.nanmean(d_px_vals >= 50.0) * 100.0), 3),
            "max_1day_pixel_mm": round(float(np.nanmax(d_px_vals)), 2),
        })

    # Climatology & heavy-rain frequency GeoTIFF maps (complete years)
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    mean_ann_grid = np.full((h, w), NODATA, dtype=np.float32)
    heavy_freq_grid = np.full((h, w), NODATA, dtype=np.float32)
    n_comp_yrs = float(len(complete_years_set))
    ann_sum_px = np.nansum(arr_nan[comp_mask], axis=0) / n_comp_yrs
    heavy_pct_px = np.nanmean(arr_nan[comp_mask] >= 50.0, axis=0) * 100.0
    mean_ann_grid[land_mask] = ann_sum_px[land_mask].astype(np.float32)
    heavy_freq_grid[land_mask] = heavy_pct_px[land_mask].astype(np.float32)

    yr_tag = f"{min(complete_years_set)}_{max(complete_years_set)}"
    ann_tif = MAPS_DIR / f"{product}_mean_annual_mm_{yr_tag}.tif"
    hvy_tif = MAPS_DIR / f"{product}_heavy_rain_freq_50mm_pct_{yr_tag}.tif"
    write_simple_geotiff(ann_tif, mean_ann_grid, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=NODATA, epsg_code=4326)
    write_simple_geotiff(hvy_tif, heavy_freq_grid, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=NODATA, epsg_code=4326)

    return {
        "annual_rows": annual_rows,
        "monthly_rows": monthly_rows,
        "extreme_row": extreme_row,
        "district_rows": district_rows,
        "maps": [ann_tif, hvy_tif],
        "dates": dates,
        "nat_daily_mean": nat_daily_mean,
        "arr_nan": arr_nan,
        "land_mask": land_mask,
        "grid": (ox, oy, rx, ry),
    }


def compare_rnl_sat(rnl: dict[str, Any], sat: dict[str, Any]) -> tuple[list[dict[str, Any]], Path]:
    r_idx = {d: i for i, d in enumerate(rnl["dates"])}
    s_idx = {d: i for i, d in enumerate(sat["dates"])}
    common_dates = sorted(set(r_idx.keys()) & set(s_idx.keys()))
    ri = [r_idx[d] for d in common_dates]
    si = [s_idx[d] for d in common_dates]

    a = rnl["nat_daily_mean"][ri]
    b = sat["nat_daily_mean"][si]

    def metrics(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
        diff = x - y
        return {
            "days": int(x.size),
            "rnl_mean_mm_day": round(float(np.mean(x)), 3),
            "sat_mean_mm_day": round(float(np.mean(y)), 3),
            "mean_bias_rnl_minus_sat_mm": round(float(np.mean(diff)), 3),
            "mae_mm": round(float(np.mean(np.abs(diff))), 3),
            "rmse_mm": round(float(np.sqrt(np.mean(diff * diff))), 3),
            "pearson_r": round(float(np.corrcoef(x, y)[0, 1]), 4) if x.size > 1 else None,
        }

    rows: list[dict[str, Any]] = [{"scope": "overall_common_period", "period": f"{common_dates[0]}..{common_dates[-1]}", **metrics(a, b)}]
    c_months = np.array([int(d[5:7]) for d in common_dates])
    c_years = np.array([int(d[:4]) for d in common_dates])
    for sname, mos in SEASONS.items():
        sm = np.array([m in mos for m in c_months])
        rows.append({"scope": "seasonal", "period": sname, **metrics(a[sm], b[sm])})
    for yr in sorted(set(c_years.tolist())):
        ym = c_years == yr
        rows.append({"scope": "annual", "period": str(yr), **metrics(a[ym], b[ym])})

    # Spatial disagreement map (RNL - SAT mean daily bias per pixel)
    ox, oy, rx, ry = rnl["grid"]
    lm = rnl["land_mask"]
    h, w = lm.shape
    bias_grid = np.full((h, w), NODATA, dtype=np.float32)
    diff_3d = rnl["arr_nan"][ri] - sat["arr_nan"][si]
    mean_diff = np.nanmean(diff_3d, axis=0)
    bias_grid[lm] = mean_diff[lm].astype(np.float32)
    bias_tif = MAPS_DIR / "rnl_minus_sat_mean_bias_mm_day_1998_2026.tif"
    write_simple_geotiff(bias_tif, bias_grid, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=NODATA, epsg_code=4326)
    return rows, bias_tif


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return {"path": path.relative_to(REPO_ROOT).as_posix(), "rows": len(rows), "size_bytes": path.stat().st_size, "sha256": compute_sha256(path)}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rnl_d = np.load(RNL_NPZ, allow_pickle=False)
    ox, oy = float(rnl_d["origin"][0]), float(rnl_d["origin"][1])
    rx, ry = float(rnl_d["res"][0]), float(rnl_d["res"][1])
    valid_mask = np.any((rnl_d["data"] != float(rnl_d["nodata"][0])) & np.isfinite(rnl_d["data"]), axis=0)
    del rnl_d

    districts = assign_adm2_pixels(ox, oy, rx, ry, valid_mask)
    rnl_res = analyze_product("rnl", RNL_NPZ, districts)
    sat_res = analyze_product("sat", SAT_NPZ, districts)
    comp_rows, bias_tif = compare_rnl_sat(rnl_res, sat_res)

    csv_meta = {
        "annual_rainfall_summary": _write_csv(OUT_DIR / "annual_rainfall_summary.csv", rnl_res["annual_rows"] + sat_res["annual_rows"]),
        "monthly_climatology": _write_csv(OUT_DIR / "monthly_climatology.csv", rnl_res["monthly_rows"] + sat_res["monthly_rows"]),
        "district_rainfall_summary": _write_csv(OUT_DIR / "district_rainfall_summary.csv", rnl_res["district_rows"] + sat_res["district_rows"]),
        "extreme_rainfall_summary": _write_csv(OUT_DIR / "extreme_rainfall_summary.csv", [rnl_res["extreme_row"], sat_res["extreme_row"]]),
        "rnl_sat_comparison": _write_csv(OUT_DIR / "rnl_sat_comparison.csv", comp_rows),
    }

    map_meta = [
        {"path": mp.relative_to(REPO_ROOT).as_posix(), "size_bytes": mp.stat().st_size, "sha256": compute_sha256(mp)}
        for mp in (rnl_res["maps"] + sat_res["maps"] + [bias_tif])
    ]

    manifest = {
        "manifest_id": "climateguard-national-rainfall-analysis",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "district_assignment_method": "Exact pixel-centre point-in-polygon against lka_admin2.geojson (25 districts, mutually exclusive)",
        "complete_years_rule": "Full calendar years only (1981-2025 RNL, 1998-2025 SAT); 2026 (Jan-Oct) excluded from full-year summaries",
        "csv_outputs": csv_meta,
        "map_outputs": map_meta,
        "extreme_summary": {"rnl": rnl_res["extreme_row"], "sat": sat_res["extreme_row"]},
        "overall_comparison": comp_rows[0],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. Wrote {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
