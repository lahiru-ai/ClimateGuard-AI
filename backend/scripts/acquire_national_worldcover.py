"""Phase 2D: National Sri Lanka ESA WorldCover 2021 v200 Acquisition & Clipping.

Reuses existing tile `N06E078` in `data/raw/worldcover_2021/` without re-downloading.
Downloads remaining tiles (`N03E078`, `N06E081`, `N09E078`) into `data/raw/worldcover_2021/`.
Mosaics and clips to Sri Lanka ADM0 (`lka_admin0.geojson`) using memory-mapped chunked
processing (low RAM footprint) and writes:
- `data/processed/national/landcover/sri_lanka_worldcover_2021.tif`
- `data/processed/national/landcover/sri_lanka_worldcover_2021_class_stats.csv`
- `data/manifests/national-worldcover-2021-manifest.json`
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import requests
import tifffile
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import compute_sha256, is_html_payload_prefix  # noqa: E402
from gis_pure_utils import read_geotiff_info_and_array, write_simple_geotiff  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "worldcover_2021"
PROC_DIR = REPO_ROOT / "data" / "processed" / "national" / "landcover"
OUT_TIF = PROC_DIR / "sri_lanka_worldcover_2021.tif"
OUT_CSV = PROC_DIR / "sri_lanka_worldcover_2021_class_stats.csv"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-worldcover-2021-manifest.json"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"

TILES = ["N03E078", "N06E078", "N06E081", "N09E078"]
MIN_LON, MIN_LAT, MAX_LON, MAX_LAT = 79.45, 5.85, 81.95, 9.90
RES_DEG = 1.0 / 12000.0
NODATA = 0

WORLDCOVER_CLASSES: dict[int, str] = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}


CHUNK_SIZE = 64 * 1024  # 64 KB per HTTP Range request
MIN_THROUGHPUT_BPS = 8000.0  # Stop safely if sustained chunk speed < 8 KB/s


def _download_single_tile_range(t: str, max_seconds: float = 180.0) -> dict[str, Any]:
    fname = f"ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
    url = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{fname}"
    dest = RAW_DIR / fname
    part = dest.with_suffix(".tif.part")

    if dest.exists() and dest.stat().st_size > 10000:
        print(f"[REUSE] {fname} ({dest.stat().st_size:,} bytes)", flush=True)
        return {
            "tile": t,
            "path": dest,
            "rel_path": dest.relative_to(REPO_ROOT).as_posix(),
            "source_url": url,
            "reused_existing": True,
            "status": "COMPLETE",
            "size_bytes": dest.stat().st_size,
            "expected_bytes": dest.stat().st_size,
            "sha256": compute_sha256(dest),
        }

    # Probe expected Content-Length via HEAD
    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-Research/1.0"})
    expected_len = None
    for attempt in range(3):
        try:
            rh = sess.head(url, timeout=20)
            rh.raise_for_status()
            cl = rh.headers.get("content-length")
            expected_len = int(cl) if cl and cl.isdigit() else None
            break
        except Exception as exc:
            if attempt == 2:
                return {
                    "tile": t,
                    "path": part if part.exists() else None,
                    "rel_path": part.relative_to(REPO_ROOT).as_posix() if part.exists() else None,
                    "source_url": url,
                    "reused_existing": False,
                    "status": "FAILED_HEAD",
                    "size_bytes": part.stat().st_size if part.exists() else 0,
                    "expected_bytes": None,
                    "error": str(exc),
                }
            time.sleep(2 ** attempt)

    if expected_len is None:
        return {
            "tile": t,
            "source_url": url,
            "status": "FAILED_NO_CONTENT_LENGTH",
            "size_bytes": part.stat().st_size if part.exists() else 0,
        }

    pos = part.stat().st_size if part.exists() else 0
    if pos > expected_len:
        return {
            "tile": t,
            "source_url": url,
            "status": "FAILED_SIZE_MISMATCH",
            "size_bytes": pos,
            "expected_bytes": expected_len,
        }

    t_start = time.monotonic()
    print(f"[RESUME/START] {fname}: {pos:,} / {expected_len:,} bytes", flush=True)

    while pos < expected_len:
        if time.monotonic() - t_start > max_seconds:
            return {
                "tile": t,
                "path": part,
                "rel_path": part.relative_to(REPO_ROOT).as_posix(),
                "source_url": url,
                "reused_existing": False,
                "status": "STOPPED_TIME_BUDGET",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "sha256_partial": compute_sha256(part),
            }

        end = min(expected_len - 1, pos + CHUNK_SIZE - 1)
        chunk_ok = False
        last_err = ""
        for attempt in range(3):
            try:
                ct0 = time.monotonic()
                resp = sess.get(url, headers={"Range": f"bytes={pos}-{end}"}, timeout=45)
                if resp.status_code != 206:
                    raise RuntimeError(f"Expected HTTP 206, got {resp.status_code}")
                data = resp.content
                expected_chunk = end - pos + 1
                if len(data) != expected_chunk:
                    raise RuntimeError(f"Range length mismatch: got {len(data)}, expected {expected_chunk}")
                if pos == 0 and is_html_payload_prefix(data):
                    raise RuntimeError("Received HTML payload instead of GeoTIFF")
                with part.open("ab") as fh:
                    fh.write(data)
                dt = max(0.001, time.monotonic() - ct0)
                bps = len(data) / dt
                pos += len(data)
                chunk_ok = True
                print(f"[{t}] {pos:,}/{expected_len:,} ({pos/expected_len*100:.1f}%) @ {bps/1024:.1f} KB/s", flush=True)
                if bps < MIN_THROUGHPUT_BPS and pos < expected_len:
                    return {
                        "tile": t,
                        "path": part,
                        "rel_path": part.relative_to(REPO_ROOT).as_posix(),
                        "source_url": url,
                        "reused_existing": False,
                        "status": "STOPPED_LOW_THROUGHPUT",
                        "size_bytes": pos,
                        "expected_bytes": expected_len,
                        "last_throughput_bps": round(bps, 1),
                        "sha256_partial": compute_sha256(part),
                    }
                break
            except Exception as exc:
                last_err = str(exc)
                time.sleep(2 ** attempt)

        if not chunk_ok:
            return {
                "tile": t,
                "path": part if part.exists() else None,
                "rel_path": part.relative_to(REPO_ROOT).as_posix() if part.exists() else None,
                "source_url": url,
                "reused_existing": False,
                "status": "STOPPED_ERROR",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "error": last_err,
                "sha256_partial": compute_sha256(part) if part.exists() else None,
            }

    part.replace(dest)
    print(f"[COMPLETE] {fname} ({dest.stat().st_size:,} bytes)", flush=True)
    return {
        "tile": t,
        "path": dest,
        "rel_path": dest.relative_to(REPO_ROOT).as_posix(),
        "source_url": url,
        "reused_existing": False,
        "status": "COMPLETE",
        "size_bytes": dest.stat().st_size,
        "expected_bytes": expected_len,
        "sha256": compute_sha256(dest),
    }


def download_tiles(max_workers: int = 2, max_seconds_per_tile: float = 180.0) -> list[dict[str, Any]]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    workers = max(1, min(2, max_workers))
    results: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        fut_map = {ex.submit(_download_single_tile_range, t, max_seconds_per_tile): t for t in TILES}
        for fut in as_completed(fut_map):
            t = fut_map[fut]
            results[t] = fut.result()
    return [results[t] for t in TILES]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--max-seconds", type=float, default=180.0)
    args = parser.parse_args()

    tiles = download_tiles(max_workers=2, max_seconds_per_tile=args.max_seconds)
    if args.download_only or any(r.get("status") != "COMPLETE" for r in tiles):
        dl_summary = [
            {k: (v.as_posix() if isinstance(v, Path) else v) for k, v in r.items()}
            for r in tiles
        ]
        acq_path = REPO_ROOT / "data" / "manifests" / "national-worldcover-acquisition-manifest.json"
        acq_path.write_text(
            json.dumps(
                {
                    "dataset_id": "esa-worldcover-2021-v200-national-sri-lanka",
                    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                    "tiles": dl_summary,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Download summary written to {acq_path.relative_to(REPO_ROOT).as_posix()}", flush=True)
        return

    PROC_DIR.mkdir(parents=True, exist_ok=True)

    width = round((MAX_LON - MIN_LON) / RES_DEG)
    height = round((MAX_LAT - MIN_LAT) / RES_DEG)
    print(f"National WorldCover grid: {width} x {height} ({width * height:,} pixels)", flush=True)

    tmp_dat = PROC_DIR / "_tmp_worldcover_mosaic.dat"
    mm = np.memmap(tmp_dat, dtype=np.uint8, mode="w+", shape=(height, width))
    mm[:] = NODATA

    for rec in tiles:
        info = read_geotiff_info_and_array(rec["path"], read_array=False)
        ox, oy = info["origin"]
        th, tw = info["shape"]
        # Check intersection with national bounds
        tile_minx = ox
        tile_maxx = ox + tw * RES_DEG
        tile_maxy = oy
        tile_miny = oy - th * RES_DEG
        win_minx = max(MIN_LON, tile_minx)
        win_maxx = min(MAX_LON, tile_maxx)
        win_miny = max(MIN_LAT, tile_miny)
        win_maxy = min(MAX_LAT, tile_maxy)
        if win_minx >= win_maxx or win_miny >= win_maxy:
            continue

        print(f"Reading intersecting window of {rec['tile']}...", flush=True)
        winfo = read_geotiff_info_and_array(
            rec["path"],
            read_array=True,
            window_bounds=(win_minx, win_miny, win_maxx, win_maxy),
        )
        arr = winfo["array"].astype(np.uint8)
        wox, woy = winfo["window"]["origin"]
        wh, ww = arr.shape
        c0 = round((wox - MIN_LON) / RES_DEG)
        r0 = round((MAX_LAT - woy) / RES_DEG)
        r1 = min(height, r0 + wh)
        c1 = min(width, c0 + ww)
        mm[r0:r1, c0:c1] = arr[: r1 - r0, : c1 - c0]
        del arr, winfo
        gc.collect()

    # Mask to Sri Lanka ADM0 in horizontal bands to keep RAM low
    print("Masking to Sri Lanka ADM0 in bands & computing class stats...", flush=True)
    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    polys_all = []
    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        polys_all.extend(polys)

    band_h = 4860  # 10 bands of 4860 rows (~145 MB each)
    land_pixels = 0
    valid_land_pixels = 0
    class_counts: dict[int, int] = {}

    for y0 in range(0, height, band_h):
        y1 = min(height, y0 + band_h)
        bh = y1 - y0
        img = Image.new("L", (width, bh), 0)
        draw = ImageDraw.Draw(img)
        for poly in polys_all:
            if not poly:
                continue
            outer = [((pt[0] - MIN_LON) / RES_DEG, (MAX_LAT - pt[1]) / RES_DEG - y0) for pt in poly[0]]
            draw.polygon(outer, fill=1)
            for hole in poly[1:]:
                hpts = [((pt[0] - MIN_LON) / RES_DEG, (MAX_LAT - pt[1]) / RES_DEG - y0) for pt in hole]
                draw.polygon(hpts, fill=0)
        mask_band = np.asarray(img, dtype=bool)
        data_band = mm[y0:y1]
        data_band[~mask_band] = NODATA

        land_pixels += int(np.sum(mask_band))
        vals = data_band[mask_band]
        u, c = np.unique(vals, return_counts=True)
        for code, cnt in zip(u.tolist(), c.tolist()):
            if code != NODATA:
                valid_land_pixels += cnt
                class_counts[code] = class_counts.get(code, 0) + cnt
        del img, mask_band, vals
        gc.collect()

    mm.flush()
    print(f"Writing {OUT_TIF.relative_to(REPO_ROOT).as_posix()} ...", flush=True)
    write_simple_geotiff(
        OUT_TIF,
        mm,
        origin_x=MIN_LON,
        origin_y=MAX_LAT,
        res_x=RES_DEG,
        res_y=RES_DEG,
        nodata=NODATA,
        epsg_code=4326,
    )
    del mm
    gc.collect()
    if tmp_dat.exists():
        tmp_dat.unlink()

    cov_pct = (valid_land_pixels / land_pixels * 100.0) if land_pixels else 0.0
    mid_lat_rad = math.radians(0.5 * (MIN_LAT + MAX_LAT))
    cell_area_km2 = ((RES_DEG * 110585.0) * (RES_DEG * 111320.0 * math.cos(mid_lat_rad))) / 1e6

    rows = []
    for code, cnt in sorted(class_counts.items(), key=lambda x: -x[1]):
        rows.append({
            "class_code": code,
            "class_name": WORLDCOVER_CLASSES.get(code, f"Unknown_{code}"),
            "pixel_count": cnt,
            "pct_of_valid": round(cnt / valid_land_pixels * 100.0, 4) if valid_land_pixels else 0.0,
            "approx_area_km2": round(cnt * cell_area_km2, 3),
        })
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    manifest = {
        "dataset_id": "esa-worldcover-2021-v200-national-sri-lanka",
        "dataset_title": "ESA WorldCover 10m 2021 v200 National Sri Lanka",
        "publisher": "European Space Agency (ESA) WorldCover Consortium",
        "official_source_url": "https://esa-worldcover.org/en/data-access",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "license": "CC BY 4.0",
        "crs": "EPSG:4326",
        "resolution": "10 m nominal (1/12000 deg)",
        "nodata": NODATA,
        "adm0_land_pixels": land_pixels,
        "adm0_valid_pixels": valid_land_pixels,
        "adm0_coverage_pct": round(cov_pct, 4),
        "raw_tiles": [
            {
                "tile": r["tile"],
                "path": r["rel_path"],
                "source_url": r["source_url"],
                "reused_existing": r["reused_existing"],
                "size_bytes": r["size_bytes"],
                "sha256": r["sha256"],
            }
            for r in tiles
        ],
        "processed_products": [
            {
                "path": OUT_TIF.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_TIF.stat().st_size,
                "sha256": compute_sha256(OUT_TIF),
            },
            {
                "path": OUT_CSV.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_CSV.stat().st_size,
                "sha256": compute_sha256(OUT_CSV),
            },
        ],
        "class_distribution": rows,
        "scientific_caveats": [
            "Satellite-derived 2021 land cover (10 m); conflates natural forest with tea/rubber agroforestry.",
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. WorldCover coverage={cov_pct:.4f}% -> {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
