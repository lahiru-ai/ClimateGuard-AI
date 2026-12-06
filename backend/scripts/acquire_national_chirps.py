"""Phase 2C: National Sri Lanka CHIRPS v3.0 Acquisition & Validation.

Extracts national Sri Lanka coverage (79.45E-81.95E, 5.85N-9.90N, 0.05 deg grid)
via HTTP Range requests against UCSB CHIRPS v3.0 Cloud-Optimized GeoTIFFs (COGs):
- Monthly global (1981-present)
- Daily Final RNL (ERA5-disaggregated, 1981-present)
- Daily Final SAT (IMERG-Late-V07-disaggregated, 1998-present)

Preserves RNL and SAT as strictly separate products, preserves original units (mm)
and NoData (-9999.0), validates temporal continuity, and writes national subsets
to `data/raw/chirps/` and validated summaries to `data/processed/national/chirps/`.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import requests
import tifffile
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import check_temporal_continuity, compute_sha256  # noqa: E402
from gis_pure_utils import _lzw_decompress_tiff, write_simple_geotiff  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "chirps"
PROC_DIR = REPO_ROOT / "data" / "processed" / "national" / "chirps"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-chirps-v3-manifest.json"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"

CHIRPS_BASE = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0"
LKA_BOUNDS = (79.45, 5.85, 81.95, 9.90)

_tls = threading.local()


def _sess() -> requests.Session:
    s = getattr(_tls, "s", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": "ClimateGuardAI-ResearchAcquisition/1.0"})
        _tls.s = s
    return s


def _list_links(url: str) -> list[str]:
    for attempt in range(4):
        try:
            r = _sess().get(url, timeout=45)
            r.raise_for_status()
            return [
                lnk for lnk in re.findall(r'href="([^"]+)"', r.text)
                if lnk != "../" and not lnk.startswith("?") and not lnk.startswith("/")
            ]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.0 * (attempt + 1))
    return []


def _extract_cog_lka_window(url: str) -> dict[str, Any]:
    """Fetch COG header + tile(s) covering Sri Lanka via HTTP Range requests."""
    sess = _sess()
    last_err: Exception | None = None
    for attempt in range(6):
        try:
            rh = sess.get(url, headers={"Range": "bytes=0-16383"}, timeout=30)
            if rh.status_code in (429, 503):
                ra = rh.headers.get("Retry-After")
                wait_s = float(ra) if ra and ra.isdigit() else min(60.0, 2.0 ** (attempt + 1))
                time.sleep(wait_s)
                raise RuntimeError(f"Header range status={rh.status_code}")
            if rh.status_code != 206 or rh.content[:2] not in (b"II", b"MM"):
                raise RuntimeError(f"Header range status={rh.status_code}")
            with tifffile.TiffFile(io.BytesIO(rh.content)) as tif:
                pg = tif.pages[0]
                scale = pg.tags["ModelPixelScaleTag"].value
                tie = pg.tags["ModelTiepointTag"].value
                ox, oy = float(tie[3]), float(tie[4])
                rx, ry = float(scale[0]), float(scale[1])
                tw, tl = int(pg.tilewidth), int(pg.tilelength)
                w, h = int(pg.imagewidth), int(pg.imagelength)
                nodata_tag = pg.tags.get("GDAL_NODATA")
                nodata = float(str(nodata_tag.value).strip().rstrip("\x00")) if nodata_tag else -9999.0

                minx, miny, maxx, maxy = LKA_BOUNDS
                c0 = max(0, int((minx - ox) / rx))
                c1 = min(w, int(np.ceil((maxx - ox) / rx)))
                r0 = max(0, int((oy - maxy) / ry))
                r1 = min(h, int(np.ceil((oy - miny) / ry)))

                nx = (w + tw - 1) // tw
                tys = list(range(r0 // tl, (r1 - 1) // tl + 1))
                txs = list(range(c0 // tw, (c1 - 1) // tw + 1))
                comp = int(pg.compression.value)

                out = np.empty((r1 - r0, c1 - c0), dtype=np.float32)
                for ty in tys:
                    for tx in txs:
                        t_idx = ty * nx + tx
                        off, bc = int(pg.dataoffsets[t_idx]), int(pg.databytecounts[t_idx])
                        rd = sess.get(url, headers={"Range": f"bytes={off}-{off + bc - 1}"}, timeout=30)
                        if rd.status_code in (429, 503):
                            ra = rd.headers.get("Retry-After")
                            wait_s = float(ra) if ra and ra.isdigit() else min(60.0, 2.0 ** (attempt + 1))
                            time.sleep(wait_s)
                            raise RuntimeError(f"Tile range status={rd.status_code}")
                        if rd.status_code != 206 or len(rd.content) != bc:
                            raise RuntimeError(f"Tile range status={rd.status_code}")
                        if comp in (8, 32946):
                            import zlib
                            raw = zlib.decompress(rd.content)
                        elif comp == 5:
                            raw = _lzw_decompress_tiff(rd.content)
                        else:
                            raise RuntimeError(f"Unsupported compression {comp}")
                        tile = np.frombuffer(raw, dtype="<f4").reshape(tl, tw)
                        ys = max(r0, ty * tl)
                        ye = min(r1, (ty + 1) * tl)
                        xs = max(c0, tx * tw)
                        xe = min(c1, (tx + 1) * tw)
                        out[ys - r0 : ye - r0, xs - c0 : xe - c0] = tile[ys - ty * tl : ye - ty * tl, xs - tx * tw : xe - tx * tw]

            return {
                "array": out,
                "origin_x": ox + c0 * rx,
                "origin_y": oy - r0 * ry,
                "res_x": rx,
                "res_y": ry,
                "nodata": nodata,
            }
        except Exception as exc:
            last_err = exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Failed COG extraction {url}: {last_err}")


def acquire_monthly(max_workers: int = 16) -> dict[str, Any]:
    out_dir = RAW_DIR / "monthly_lka"
    out_dir.mkdir(parents=True, exist_ok=True)
    npz_path = out_dir / "chirps_v3_monthly_lka.npz"

    cogs_url = f"{CHIRPS_BASE}/monthly/global/cogs/"
    items = sorted([x for x in _list_links(cogs_url) if x.endswith(".cog") or x.endswith(".tif")])
    if npz_path.exists() and npz_path.stat().st_size > 10000:
        d = np.load(npz_path, allow_pickle=False)
        if len(d["dates"]) == len(items):
            print(f"[CACHED] Monthly LKA ({len(items)} months)", flush=True)
            return {
                "path": npz_path.relative_to(REPO_ROOT).as_posix(),
                "count": len(items),
                "dates": d["dates"].tolist(),
                "origin": d["origin"].tolist(),
                "res": d["res"].tolist(),
                "nodata": float(d["nodata"][0]),
                "shape": list(d["data"].shape),
            }

    print(f"Downloading {len(items)} CHIRPS v3.0 monthly LKA subsets...", flush=True)
    results: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        fut_map = {}
        for fname in items:
            m = re.search(r"(\d{4})\.(\d{2})", fname)
            if not m:
                continue
            ym = f"{m.group(1)}-{m.group(2)}"
            fut_map[ex.submit(_extract_cog_lka_window, f"{cogs_url}{fname}")] = ym
        for fut in as_completed(fut_map):
            ym = fut_map[fut]
            results[ym] = fut.result()

    dates = sorted(results.keys())
    stack = np.stack([results[k]["array"] for k in dates], axis=0).astype(np.float32)
    ref = results[dates[0]]
    np.savez_compressed(
        npz_path,
        data=stack,
        dates=np.array(dates),
        origin=np.array([ref["origin_x"], ref["origin_y"]], dtype=np.float64),
        res=np.array([ref["res_x"], ref["res_y"]], dtype=np.float64),
        nodata=np.array([ref["nodata"]], dtype=np.float32),
    )
    print(f"[OK] Monthly LKA saved: {stack.shape}", flush=True)
    return {
        "path": npz_path.relative_to(REPO_ROOT).as_posix(),
        "count": len(dates),
        "dates": dates,
        "origin": [ref["origin_x"], ref["origin_y"]],
        "res": [ref["res_x"], ref["res_y"]],
        "nodata": float(ref["nodata"]),
        "shape": list(stack.shape),
    }


def acquire_daily_product(product: str, max_workers: int = 4, target_years: list[str] | None = None) -> dict[str, Any]:
    assert product in ("rnl", "sat")
    out_dir = RAW_DIR / f"daily_{product}_lka"
    out_dir.mkdir(parents=True, exist_ok=True)
    base_url = f"{CHIRPS_BASE}/daily/final/{product}/cogs/"
    year_dirs = sorted([y.rstrip("/") for y in _list_links(base_url) if re.match(r"^\d{4}/$", y)])
    if target_years:
        year_dirs = [y for y in year_dirs if y in target_years]

    all_dates: list[str] = []
    year_files: list[dict[str, Any]] = []
    ref_meta: dict[str, Any] = {}

    for yr in year_dirs:
        yr_npz = out_dir / f"chirps_v3_daily_{product}_{yr}_lka.npz"
        yr_url = f"{base_url}{yr}/"
        files = sorted([f for f in _list_links(yr_url) if f.endswith(".cog") or f.endswith(".tif")])
        if not files:
            continue

        if yr_npz.exists() and yr_npz.stat().st_size > 5000:
            d = np.load(yr_npz, allow_pickle=False)
            if len(d["dates"]) == len(files):
                ds = d["dates"].tolist()
                all_dates.extend(ds)
                if not ref_meta:
                    ref_meta = {
                        "origin": d["origin"].tolist(),
                        "res": d["res"].tolist(),
                        "nodata": float(d["nodata"][0]),
                    }
                year_files.append({
                    "year": yr,
                    "path": yr_npz.relative_to(REPO_ROOT).as_posix(),
                    "days": len(ds),
                    "size_bytes": yr_npz.stat().st_size,
                    "sha256": compute_sha256(yr_npz),
                })
                continue

        print(f"[{product.upper()}] {yr}: fetching {len(files)} days...", flush=True)
        day_res: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            fut_map = {}
            for fn in files:
                m = re.search(r"(\d{4})\.(\d{2})\.(\d{2})", fn)
                if not m:
                    continue
                dstr = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
                fut_map[ex.submit(_extract_cog_lka_window, f"{yr_url}{fn}")] = dstr
            for fut in as_completed(fut_map):
                dstr = fut_map[fut]
                day_res[dstr] = fut.result()

        ds = sorted(day_res.keys())
        stack = np.stack([day_res[k]["array"] for k in ds], axis=0).astype(np.float32)
        ref = day_res[ds[0]]
        if not ref_meta:
            ref_meta = {
                "origin": [ref["origin_x"], ref["origin_y"]],
                "res": [ref["res_x"], ref["res_y"]],
                "nodata": float(ref["nodata"]),
            }
        np.savez_compressed(
            yr_npz,
            data=stack,
            dates=np.array(ds),
            origin=np.array([ref["origin_x"], ref["origin_y"]], dtype=np.float64),
            res=np.array([ref["res_x"], ref["res_y"]], dtype=np.float64),
            nodata=np.array([ref["nodata"]], dtype=np.float32),
        )
        all_dates.extend(ds)
        year_files.append({
            "year": yr,
            "path": yr_npz.relative_to(REPO_ROOT).as_posix(),
            "days": len(ds),
            "size_bytes": yr_npz.stat().st_size,
            "sha256": compute_sha256(yr_npz),
        })

    # Temporal continuity validation
    continuity = check_temporal_continuity(sorted(all_dates)) if all_dates else {}
    return {
        "product": product,
        "years_count": len(year_files),
        "total_days": len(all_dates),
        "date_min": min(all_dates) if all_dates else None,
        "date_max": max(all_dates) if all_dates else None,
        "continuity": continuity,
        "grid": ref_meta,
        "year_files": year_files,
    }


def build_adm0_mask(width: int, height: int, ox: float, oy: float, rx: float, ry: float) -> np.ndarray:
    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(img)

    def to_px(pt: list[float]) -> tuple[float, float]:
        return ((pt[0] - ox) / rx, (oy - pt[1]) / ry)

    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        for poly in polys:
            if not poly:
                continue
            draw.polygon([to_px(p) for p in poly[0]], fill=1)
            for hole in poly[1:]:
                draw.polygon([to_px(p) for p in hole], fill=0)
    return np.asarray(img, dtype=bool)


def process_national_summaries(monthly_info: dict[str, Any], rnl_info: dict[str, Any], sat_info: dict[str, Any]) -> dict[str, Any]:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    # Use monthly grid to build ADM0 mask
    m_npz = np.load(REPO_ROOT / monthly_info["path"], allow_pickle=False)
    m_data = m_npz["data"]  # (T, H, W)
    ox, oy = float(m_npz["origin"][0]), float(m_npz["origin"][1])
    rx, ry = float(m_npz["res"][0]), float(m_npz["res"][1])
    nd = float(m_npz["nodata"][0])
    _, h, w = m_data.shape
    land_mask = build_adm0_mask(w, h, ox, oy, rx, ry)
    land_px = int(np.sum(land_mask))

    # Check spatial coverage on monthly stack
    valid_land_px = int(np.sum(land_mask & (m_data[0] != nd) & np.isfinite(m_data[0])))
    cov_pct = (valid_land_px / land_px * 100.0) if land_px else 0.0

    # Write national mean monthly climatology GeoTIFF (mm/month)
    valid_m = np.where((m_data != nd) & np.isfinite(m_data), m_data, np.nan)
    mean_monthly = np.nanmean(valid_m, axis=0).astype(np.float32)
    mean_monthly = np.where(land_mask & np.isfinite(mean_monthly), mean_monthly, -9999.0).astype(np.float32)
    clim_tif = PROC_DIR / "chirps_v3_monthly_mean_lka.tif"
    write_simple_geotiff(clim_tif, mean_monthly, origin_x=ox, origin_y=oy, res_x=rx, res_y=ry, nodata=-9999.0, epsg_code=4326)

    # Export separate national daily mean/max CSVs for RNL and SAT
    daily_summaries = {}
    for prod, info in [("rnl", rnl_info), ("sat", sat_info)]:
        csv_p = PROC_DIR / f"chirps_v3_daily_{prod}_national_series.csv"
        rows = []
        for yf in info["year_files"]:
            d = np.load(REPO_ROOT / yf["path"], allow_pickle=False)
            arr = d["data"]
            ds = d["dates"].tolist()
            for i, dstr in enumerate(ds):
                sl = arr[i][land_mask]
                v = sl[(sl != nd) & np.isfinite(sl)]
                if v.size == 0:
                    rows.append({"date": dstr, "mean_mm": "", "max_mm": "", "valid_pixels": 0})
                else:
                    rows.append({
                        "date": dstr,
                        "mean_mm": round(float(np.mean(v)), 3),
                        "max_mm": round(float(np.max(v)), 3),
                        "valid_pixels": int(v.size),
                    })
        with csv_p.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["date", "mean_mm", "max_mm", "valid_pixels"])
            writer.writeheader()
            writer.writerows(rows)
        daily_summaries[prod] = {
            "csv_path": csv_p.relative_to(REPO_ROOT).as_posix(),
            "rows": len(rows),
            "sha256": compute_sha256(csv_p),
        }

    return {
        "grid_shape": [h, w],
        "adm0_land_pixels": land_px,
        "adm0_valid_pixels": valid_land_px,
        "adm0_coverage_pct": round(cov_pct, 3),
        "monthly_climatology_tif": clim_tif.relative_to(REPO_ROOT).as_posix(),
        "daily_national_series": daily_summaries,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--product", choices=["rnl", "sat", "monthly", "all"], default="all")
    parser.add_argument("--years", nargs="*", default=None)
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()

    monthly_info = acquire_monthly(max_workers=args.workers) if args.product in ("monthly", "all") else {}
    rnl_info = acquire_daily_product("rnl", max_workers=args.workers, target_years=args.years) if args.product in ("rnl", "all") else {}
    sat_info = acquire_daily_product("sat", max_workers=args.workers, target_years=args.years) if args.product in ("sat", "all") else {}
    if args.download_only or args.product != "all":
        print(f"Acquisition finished for product={args.product}", flush=True)
        return
    proc_summary = process_national_summaries(monthly_info, rnl_info, sat_info)

    manifest = {
        "dataset_id": "chirps-v3-0-national-sri-lanka",
        "dataset_title": "CHIRPS v3.0 National Sri Lanka (Monthly, Daily RNL, Daily SAT)",
        "publisher": "Climate Hazards Center (CHC), UC Santa Barbara",
        "official_source_url": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "license": "Public domain / CC0-equivalent",
        "crs": "EPSG:4326",
        "resolution": "0.05 deg (~5.5 km)",
        "units": "mm",
        "nodata": -9999.0,
        "monthly": monthly_info,
        "daily_rnl": {k: v for k, v in rnl_info.items() if k != "year_files"} | {"year_files_count": len(rnl_info["year_files"])},
        "daily_sat": {k: v for k, v in sat_info.items() if k != "year_files"} | {"year_files_count": len(sat_info["year_files"])},
        "processed_summary": proc_summary,
        "scientific_caveats": [
            "RNL (ERA5-disaggregated) and SAT (IMERG-disaggregated) are preserved as strictly separate products.",
            "Satellite/reanalysis precipitation estimate, NOT physical rain-gauge station observations.",
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. CHIRPS v3 national manifest written to {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
