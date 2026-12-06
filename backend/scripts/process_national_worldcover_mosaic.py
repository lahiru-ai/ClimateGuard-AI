"""Generate Sri Lanka National ESA WorldCover 2021 v200 Mosaic (Windowed).

Uses the 4 verified source tiles (N03E078 PC, N06E078 AWS, N06E081 PC, N09E078 PC),
rechecks their file sizes and SHA-256 hashes, mosaics in 1024-row bands via
`_read_tiff_window_manual()` (never loading full 36000x36000 tiles into RAM),
clips to Sri Lanka ADM0 (`lka_admin0.geojson`) using pixel-centre inclusion,
and streams directly to a tiled, DEFLATE-compressed GeoTIFF with zero temporary
uncompressed rasters.
"""

from __future__ import annotations

import csv
import ctypes
import gc
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import numpy as np
import tifffile
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import compute_sha256  # noqa: E402
from gis_pure_utils import _read_tiff_window_manual, read_geotiff_info_and_array  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "worldcover_2021"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"
PREFLIGHT_PATH = REPO_ROOT / "data" / "manifests" / "national-worldcover-mosaic-preflight.json"

OUT_DIR = REPO_ROOT / "data" / "processed" / "national" / "worldcover"
OUT_TIF = OUT_DIR / "sri_lanka_worldcover_2021_v200.tif"
OUT_CSV = OUT_DIR / "sri_lanka_worldcover_class_statistics.csv"
OUT_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-worldcover-processing-manifest.json"

MIN_LON, MIN_LAT, MAX_LON, MAX_LAT = 79.45, 5.85, 81.95, 9.90
RES_DEG = 1.0 / 12000.0
WIDTH = round((MAX_LON - MIN_LON) / RES_DEG)   # 30000
HEIGHT = round((MAX_LAT - MIN_LAT) / RES_DEG)  # 48600
TILE_SZ = 1024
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


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def get_peak_rss_mb() -> float:
    pmc = _PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(pmc)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
        return round(pmc.PeakWorkingSetSize / (1024 * 1024), 2)
    return 0.0


def verify_source_tiles() -> dict[str, dict[str, Any]]:
    preflight = json.loads(PREFLIGHT_PATH.read_text(encoding="utf-8"))
    verified: dict[str, dict[str, Any]] = {}
    for tile_id, expected in preflight["source_tiles"].items():
        p = REPO_ROOT / expected["path"]
        if not p.exists():
            raise FileNotFoundError(f"Missing source tile: {p}")
        sz = p.stat().st_size
        if sz != expected["size_bytes"]:
            raise RuntimeError(f"Size mismatch for {tile_id}: {sz} != {expected['size_bytes']}")
        sha = compute_sha256(p)
        if sha != expected["sha256"]:
            raise RuntimeError(f"SHA-256 mismatch for {tile_id}: {sha} != {expected['sha256']}")
        verified[tile_id] = {
            "path": p,
            "rel_path": expected["path"],
            "size_bytes": sz,
            "sha256": sha,
            "bounds": expected["bounds"],
            "origin": expected["origin"],
        }
        print(f"[VERIFIED SOURCE] {tile_id}: {sz:,} B, SHA-256 OK", flush=True)
    return verified


def main() -> None:
    t0 = time.monotonic()
    sources = verify_source_tiles()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    polys_all = []
    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        polys_all.extend(polys)

    # Open all 4 source TIFF handles (metadata only, zero array allocation)
    tifs = {tid: tifffile.TiffFile(info["path"]) for tid, info in sources.items()}

    stats_acc = {
        "adm0_land_pixels": 0,
        "valid_classified_pixels": 0,
        "nodata_inside_adm0": 0,
        "nodata_outside_adm0": 0,
        "class_counts": {},
        "class_area_km2": {},
    }

    ntiles_y = math.ceil(HEIGHT / TILE_SZ)
    ntiles_x = math.ceil(WIDTH / TILE_SZ)

    def tile_generator() -> Iterator[np.ndarray]:
        for ty in range(ntiles_y):
            y0 = ty * TILE_SZ
            y1 = min(HEIGHT, y0 + TILE_SZ)
            bh = y1 - y0
            band = np.zeros((bh, WIDTH), dtype=np.uint8)

            band_maxy = MAX_LAT - y0 * RES_DEG
            band_miny = MAX_LAT - y1 * RES_DEG

            for tid, info in sources.items():
                tminx, tminy, tmaxx, tmaxy = info["bounds"]
                ox, oy = info["origin"]
                ix0 = max(MIN_LON, tminx)
                ix1 = min(MAX_LON, tmaxx)
                iy0 = max(band_miny, tminy)
                iy1 = min(band_maxy, tmaxy)
                if ix0 >= ix1 - 1e-11 or iy0 >= iy1 - 1e-11:
                    continue

                sr0 = max(0, round((oy - iy1) / RES_DEG))
                sr1 = min(36000, round((oy - iy0) / RES_DEG))
                sc0 = max(0, round((ix0 - ox) / RES_DEG))
                sc1 = min(36000, round((ix1 - ox) / RES_DEG))
                if sr1 <= sr0 or sc1 <= sc0:
                    continue

                sub = _read_tiff_window_manual(tifs[tid], tifs[tid].pages[0], sr0, sr1, sc0, sc1)
                dr0 = round((MAX_LAT - (oy - sr0 * RES_DEG)) / RES_DEG) - y0
                dc0 = round(((ox + sc0 * RES_DEG) - MIN_LON) / RES_DEG)
                dr1 = dr0 + sub.shape[0]
                dc1 = dc0 + sub.shape[1]
                band[dr0:dr1, dc0:dc1] = sub
                del sub

            # Pixel-centre inclusion ADM0 mask for this 1024-row band
            img = Image.new("L", (WIDTH, bh), 0)
            draw = ImageDraw.Draw(img)
            for poly in polys_all:
                if not poly:
                    continue
                outer = [((pt[0] - MIN_LON) / RES_DEG - 0.5, (MAX_LAT - pt[1]) / RES_DEG - 0.5 - y0) for pt in poly[0]]
                draw.polygon(outer, fill=1)
                for hole in poly[1:]:
                    hpts = [((pt[0] - MIN_LON) / RES_DEG - 0.5, (MAX_LAT - pt[1]) / RES_DEG - 0.5 - y0) for pt in hole]
                    draw.polygon(hpts, fill=0)
            mask_band = np.asarray(img, dtype=bool)
            band[~mask_band] = NODATA

            # Accumulate exact class counts & latitude-corrected geodesic area
            adm0_px = int(np.sum(mask_band))
            stats_acc["adm0_land_pixels"] += adm0_px
            stats_acc["nodata_outside_adm0"] += int(band.size - adm0_px)

            band_mid_lat = 0.5 * (band_maxy + band_miny)
            cell_km2 = ((RES_DEG * 110585.0) * (RES_DEG * 111320.0 * math.cos(math.radians(band_mid_lat)))) / 1e6

            vals = band[mask_band]
            u, c = np.unique(vals, return_counts=True)
            for code, cnt in zip(u.tolist(), c.tolist()):
                if code == NODATA:
                    stats_acc["nodata_inside_adm0"] += cnt
                else:
                    stats_acc["valid_classified_pixels"] += cnt
                    stats_acc["class_counts"][code] = stats_acc["class_counts"].get(code, 0) + cnt
                    stats_acc["class_area_km2"][code] = stats_acc["class_area_km2"].get(code, 0.0) + cnt * cell_km2

            del img, mask_band, vals

            # Yield (1024, 1024) tiles across this band
            for tx in range(ntiles_x):
                x0 = tx * TILE_SZ
                x1 = min(WIDTH, x0 + TILE_SZ)
                bw = x1 - x0
                if bh == TILE_SZ and bw == TILE_SZ:
                    yield np.ascontiguousarray(band[:, x0:x1])
                else:
                    tile = np.zeros((TILE_SZ, TILE_SZ), dtype=np.uint8)
                    tile[:bh, :bw] = band[:, x0:x1]
                    yield tile

            del band
            if (ty + 1) % 8 == 0 or ty == ntiles_y - 1:
                gc.collect()
                print(f"[MOSAIC] Band {ty + 1}/{ntiles_y} | Peak RSS: {get_peak_rss_mb()} MB", flush=True)

    geokeys = (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326)
    nd_bytes = f"{NODATA}\x00".encode("ascii")
    extratags = [
        (33550, 12, 3, (RES_DEG, RES_DEG, 0.0), True),
        (33922, 12, 6, (0.0, 0.0, 0.0, MIN_LON, MAX_LAT, 0.0), True),
        (34735, 3, len(geokeys), geokeys, True),
        (42113, 2, len(nd_bytes), nd_bytes, True),
    ]

    try:
        tifffile.imwrite(
            OUT_TIF,
            tile_generator(),
            shape=(HEIGHT, WIDTH),
            dtype=np.uint8,
            tile=(TILE_SZ, TILE_SZ),
            compression="zlib",
            extratags=extratags,
        )
    finally:
        for tf in tifs.values():
            tf.close()

    elapsed_s = round(time.monotonic() - t0, 2)
    peak_ram_mb = get_peak_rss_mb()

    # Write class statistics CSV
    valid_total = stats_acc["valid_classified_pixels"]
    total_nodata = stats_acc["nodata_inside_adm0"] + stats_acc["nodata_outside_adm0"]
    rows = []
    for code, cnt in sorted(stats_acc["class_counts"].items(), key=lambda x: -x[1]):
        rows.append({
            "class_code": code,
            "class_name": WORLDCOVER_CLASSES.get(code, f"Unknown_{code}"),
            "valid_pixel_count": cnt,
            "pct_of_valid_classified": round(cnt / valid_total * 100.0, 4) if valid_total else 0.0,
            "approx_area_km2": round(stats_acc["class_area_km2"][code], 3),
            "nodata_pixel_count_total_grid": total_nodata,
            "nodata_pixel_count_inside_adm0": stats_acc["nodata_inside_adm0"],
        })
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    out_sha = compute_sha256(OUT_TIF)
    csv_sha = compute_sha256(OUT_CSV)
    print(
        f"DONE in {elapsed_s}s | Peak RSS: {peak_ram_mb} MB | Output: {OUT_TIF.stat().st_size:,} B | "
        f"ADM0 valid: {valid_total:,}/{stats_acc['adm0_land_pixels']:,} "
        f"({valid_total / stats_acc['adm0_land_pixels'] * 100:.4f}%)",
        flush=True,
    )

    manifest = {
        "manifest_id": "climateguard-national-worldcover-processing",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_tiles": {k: {"path": v["rel_path"], "size_bytes": v["size_bytes"], "sha256": v["sha256"]} for k, v in sources.items()},
        "processing_method": {
            "runtime": f"Python {sys.version.split()[0]}",
            "windowed_reader": "_read_tiff_window_manual (1024-row bands)",
            "adm0_clipping_method": "Pixel-centre inclusion against lka_admin0.geojson",
            "resampling": "None (exact 1/12000 deg grid preserved, no interpolation)",
            "output_layout": "Tiled (1024x1024), DEFLATE (zlib) compressed GeoTIFF (not claimed as COG)",
            "temp_uncompressed_rasters_created": 0,
        },
        "performance": {
            "elapsed_seconds": elapsed_s,
            "peak_rss_mb": peak_ram_mb,
        },
        "outputs": {
            "mosaic_tif": {
                "path": OUT_TIF.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_TIF.stat().st_size,
                "sha256": out_sha,
                "shape": [HEIGHT, WIDTH],
                "dtype": "uint8",
                "crs": "EPSG:4326",
                "bounds_wgs84": [MIN_LON, MIN_LAT, MAX_LON, MAX_LAT],
                "resolution_deg": RES_DEG,
                "nodata": NODATA,
                "tile_shape": [TILE_SZ, TILE_SZ],
                "compression": "ADOBE_DEFLATE",
            },
            "class_statistics_csv": {
                "path": OUT_CSV.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_CSV.stat().st_size,
                "sha256": csv_sha,
            },
        },
        "coverage_summary": {
            "total_grid_pixels": HEIGHT * WIDTH,
            "adm0_land_pixels": stats_acc["adm0_land_pixels"],
            "valid_classified_pixels": valid_total,
            "nodata_inside_adm0": stats_acc["nodata_inside_adm0"],
            "nodata_outside_adm0": stats_acc["nodata_outside_adm0"],
            "adm0_valid_coverage_pct": round(valid_total / stats_acc["adm0_land_pixels"] * 100.0, 4),
            "area_calculation_note": "Latitude-corrected WGS84 ellipsoidal cell area per 1024-row band; NoData excluded from area.",
        },
        "class_statistics": rows,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
