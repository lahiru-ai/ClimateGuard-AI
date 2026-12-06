"""Phase 3, 4 & 5: Process, QA, and Summarize National CHIRPS v3.0 Daily Rainfall (RNL & SAT).

Strictly separates RNL (ERA5-disaggregated) and SAT (IMERG-disaggregated) products,
clips to Sri Lanka ADM0 (`lka_admin0.geojson`) via pixel-centre inclusion, preserves
mm/day units and -9999.0 NoData (never converting missing to zero), runs independent QA,
and computes descriptive climatology, annual, seasonal, and overlap-period summaries.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import check_temporal_continuity, compute_sha256  # noqa: E402
from gis_pure_utils import write_simple_geotiff  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_BASE = REPO_ROOT / "data" / "raw" / "chirps"
PROC_BASE = REPO_ROOT / "data" / "processed" / "national" / "rainfall"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-chirps-acquisition-manifest.json"

NODATA = -9999.0

SEASONS = {
    "NE_Monsoon_DJF": {12, 1, 2},
    "First_InterMonsoon_MAM": {3, 4, 5},
    "SW_Monsoon_JJAS": {6, 7, 8, 9},
    "Second_InterMonsoon_ON": {10, 11},
}


def build_adm0_mask(width: int, height: int, ox: float, oy: float, rx: float, ry: float) -> np.ndarray:
    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(img)
    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        for poly in polys:
            if not poly:
                continue
            outer = [((pt[0] - ox) / rx - 0.5, (oy - pt[1]) / ry - 0.5) for pt in poly[0]]
            draw.polygon(outer, fill=1)
            for hole in poly[1:]:
                hpts = [((pt[0] - ox) / rx - 0.5, (oy - pt[1]) / ry - 0.5) for pt in hole]
                draw.polygon(hpts, fill=0)
    return np.asarray(img, dtype=bool)


def process_product(product: str) -> dict[str, Any]:
    assert product in ("rnl", "sat")
    raw_dir = RAW_BASE / f"daily_{product}_lka"
    out_dir = PROC_BASE / f"chirps_v3_{product}_daily"
    out_dir.mkdir(parents=True, exist_ok=True)

    npz_files = sorted(raw_dir.glob(f"chirps_v3_daily_{product}_*_lka.npz"))
    if not npz_files:
        raise FileNotFoundError(f"No raw {product} npz files in {raw_dir}")

    first = np.load(npz_files[0], allow_pickle=False)
    ox, oy = float(first["origin"][0]), float(first["origin"][1])
    rx, ry = float(first["res"][0]), float(first["res"][1])
    nd = float(first["nodata"][0])
    _, h, w = first["data"].shape
    land_mask = build_adm0_mask(w, h, ox, oy, rx, ry)
    land_px = int(np.sum(land_mask))

    all_dates: list[str] = []
    seen_dates: set[str] = set()
    dup_dates: list[str] = []
    daily_rows: list[dict[str, Any]] = []
    clipped_stacks: list[np.ndarray] = []
    raw_file_records: list[dict[str, Any]] = []

    negative_invalid_count = 0
    missing_day_cells = 0

    monthly_sum = np.zeros((12, h, w), dtype=np.float64)
    monthly_cnt = np.zeros((12, h, w), dtype=np.int32)
    annual_acc: dict[int, list[float]] = defaultdict(list)
    seasonal_acc: dict[str, list[float]] = defaultdict(list)
    month_nat_acc: dict[int, list[float]] = defaultdict(list)

    for fp in npz_files:
        raw_file_records.append({
            "path": fp.relative_to(REPO_ROOT).as_posix(),
            "size_bytes": fp.stat().st_size,
            "sha256": compute_sha256(fp),
        })
        d = np.load(fp, allow_pickle=False)
        arr = d["data"].astype(np.float32)
        ds = d["dates"].tolist()

        # Clip outside ADM0 to NODATA
        clipped = np.where(land_mask[None, :, :], arr, np.float32(NODATA))
        clipped_stacks.append(clipped)

        for i, dstr in enumerate(ds):
            if dstr in seen_dates:
                dup_dates.append(dstr)
            seen_dates.add(dstr)
            all_dates.append(dstr)

            sl = clipped[i][land_mask]
            neg_bad = int(np.sum((sl < 0.0) & (sl != nd) & np.isfinite(sl)))
            negative_invalid_count += neg_bad
            v = sl[(sl != nd) & np.isfinite(sl) & (sl >= 0.0)]
            missing_day_cells += int(sl.size - v.size)

            yr = int(dstr[:4])
            mo = int(dstr[5:7])
            if v.size == 0:
                daily_rows.append({"date": dstr, "mean_mm": "", "max_mm": "", "min_mm": "", "valid_pixels": 0})
            else:
                m_val = float(np.mean(v))
                daily_rows.append({
                    "date": dstr,
                    "mean_mm": round(m_val, 3),
                    "max_mm": round(float(np.max(v)), 3),
                    "min_mm": round(float(np.min(v)), 3),
                    "valid_pixels": int(v.size),
                })
                annual_acc[yr].append(m_val)
                month_nat_acc[mo].append(m_val)
                for sname, mos in SEASONS.items():
                    if mo in mos:
                        seasonal_acc[sname].append(m_val)

            day_grid = clipped[i]
            valid_g = land_mask & (day_grid != nd) & np.isfinite(day_grid) & (day_grid >= 0.0)
            monthly_sum[mo - 1][valid_g] += day_grid[valid_g]
            monthly_cnt[mo - 1][valid_g] += 1

    # Save clipped national NPZ
    full_stack = np.concatenate(clipped_stacks, axis=0)
    out_npz = out_dir / f"chirps_v3_{product}_daily_lka_adm0.npz"
    np.savez_compressed(
        out_npz,
        data=full_stack,
        dates=np.array(all_dates),
        origin=np.array([ox, oy], dtype=np.float64),
        res=np.array([rx, ry], dtype=np.float64),
        nodata=np.array([NODATA], dtype=np.float32),
    )

    # Save national daily CSV
    out_csv = out_dir / f"chirps_v3_{product}_daily_lka.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "mean_mm", "max_mm", "min_mm", "valid_pixels"])
        writer.writeheader()
        writer.writerows(daily_rows)

    # Write 12-month climatology mean daily rainfall GeoTIFF (12-band or mean annual mm/day)
    mean_daily_grid = np.full((h, w), NODATA, dtype=np.float32)
    tot_sum = np.sum(monthly_sum, axis=0)
    tot_cnt = np.sum(monthly_cnt, axis=0)
    valid_tot = land_mask & (tot_cnt > 0)
    mean_daily_grid[valid_tot] = (tot_sum[valid_tot] / tot_cnt[valid_tot]).astype(np.float32)
    clim_tif = out_dir / f"chirps_v3_{product}_mean_daily_lka.tif"
    write_simple_geotiff(clim_tif, mean_daily_grid, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=NODATA, epsg_code=4326)

    continuity = check_temporal_continuity(sorted(all_dates))
    valid_land_px = int(np.sum(valid_tot))

    monthly_clim = [
        {
            "month": m,
            "mean_daily_mm": round(float(np.mean(month_nat_acc[m])), 3) if month_nat_acc[m] else None,
            "days_sampled": len(month_nat_acc[m]),
        }
        for m in range(1, 13)
    ]
    annual_summary = [
        {
            "year": yr,
            "days": len(vals),
            "mean_daily_mm": round(float(np.mean(vals)), 3),
            "annual_total_mean_mm": round(float(np.sum(vals)), 2),
        }
        for yr, vals in sorted(annual_acc.items())
    ]
    seasonal_summary = {
        sname: {
            "days_sampled": len(vals),
            "mean_daily_mm": round(float(np.mean(vals)), 3) if vals else None,
        }
        for sname, vals in seasonal_acc.items()
    }

    return {
        "product": product,
        "years_count": len(npz_files),
        "total_days": len(all_dates),
        "date_min": min(all_dates),
        "date_max": max(all_dates),
        "duplicate_dates_count": len(dup_dates),
        "continuity": continuity,
        "grid": {"shape": [h, w], "origin": [ox, oy], "res": [rx, ry], "crs": "EPSG:4326", "nodata": NODATA},
        "spatial_coverage": {
            "adm0_land_pixels": land_px,
            "valid_land_pixels": valid_land_px,
            "coverage_pct": round(valid_land_px / land_px * 100.0, 3) if land_px else 0.0,
        },
        "qa": {
            "negative_invalid_values": negative_invalid_count,
            "missing_day_cells_inside_adm0": missing_day_cells,
        },
        "monthly_climatology": monthly_clim,
        "seasonal_summary": seasonal_summary,
        "annual_summary": annual_summary,
        "raw_files": raw_file_records,
        "processed_outputs": {
            "npz": {"path": out_npz.relative_to(REPO_ROOT).as_posix(), "size_bytes": out_npz.stat().st_size, "sha256": compute_sha256(out_npz)},
            "csv": {"path": out_csv.relative_to(REPO_ROOT).as_posix(), "size_bytes": out_csv.stat().st_size, "sha256": compute_sha256(out_csv)},
            "mean_daily_tif": {"path": clim_tif.relative_to(REPO_ROOT).as_posix(), "size_bytes": clim_tif.stat().st_size, "sha256": compute_sha256(clim_tif)},
        },
        "_daily_map": {r["date"]: r["mean_mm"] for r in daily_rows if r["mean_mm"] != ""},
    }


def compare_overlap(rnl_map: dict[str, float], sat_map: dict[str, float]) -> dict[str, Any]:
    common = sorted(set(rnl_map.keys()) & set(sat_map.keys()))
    if not common:
        return {"overlap_days": 0}
    a = np.array([rnl_map[d] for d in common], dtype=np.float64)
    b = np.array([sat_map[d] for d in common], dtype=np.float64)
    diff = a - b
    corr = float(np.corrcoef(a, b)[0, 1]) if len(common) > 1 else None
    return {
        "overlap_days": len(common),
        "overlap_start": common[0],
        "overlap_end": common[-1],
        "rnl_mean_mm_day": round(float(np.mean(a)), 3),
        "sat_mean_mm_day": round(float(np.mean(b)), 3),
        "mean_bias_rnl_minus_sat_mm": round(float(np.mean(diff)), 3),
        "mae_mm": round(float(np.mean(np.abs(diff))), 3),
        "rmse_mm": round(float(np.sqrt(np.mean(diff * diff))), 3),
        "pearson_r": round(corr, 4) if corr is not None else None,
    }


def main() -> None:
    rnl_res = process_product("rnl")
    sat_res = process_product("sat")
    overlap = compare_overlap(rnl_res.pop("_daily_map"), sat_res.pop("_daily_map"))

    manifest = {
        "manifest_id": "climateguard-national-chirps-v3-acquisition",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "publisher": "Climate Hazards Center (CHC), UC Santa Barbara",
        "source_url": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/",
        "license": "Public domain / CC0-equivalent",
        "crs": "EPSG:4326",
        "resolution": "0.05 deg (~5.5 km)",
        "units": "mm/day",
        "rnl": rnl_res,
        "sat": sat_res,
        "overlap_comparison": overlap,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. Wrote {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
