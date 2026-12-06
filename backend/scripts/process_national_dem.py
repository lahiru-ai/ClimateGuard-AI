"""Phase 2 & 3: Process Sri Lanka National Copernicus DEM GLO-30 Mosaic, Slope, and Aspect.

- Reads ONLY the 12 validated source tiles recorded in `national-dem-acquisition-manifest.json`.
- Streams 1024-row bands via `_read_tiff_window_manual()` directly into tiled DEFLATE GeoTIFFs
  with zero temporary uncompressed rasters.
- Clips to Sri Lanka ADM0 (`lka_admin0.geojson`) using pixel-centre inclusion.
- Computes Horn's 3x3 slope (degrees) and aspect (degrees clockwise from North, -1.0=flat)
  with exact row-by-row WGS84 ellipsoidal metric spacing dx(phi) and dy(phi), reading 1-row
  halos across band boundaries so there are zero tile-boundary seams.
"""

from __future__ import annotations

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
ACQ_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-dem-acquisition-manifest.json"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"

OUT_DIR = REPO_ROOT / "data" / "processed" / "national" / "dem"
OUT_DEM = OUT_DIR / "sri_lanka_copernicus_glo30_dsm.tif"
OUT_SLOPE = OUT_DIR / "sri_lanka_slope_degrees.tif"
OUT_ASPECT = OUT_DIR / "sri_lanka_aspect_degrees.tif"
OUT_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-dem-processing-manifest.json"

MIN_LON, MIN_LAT, MAX_LON, MAX_LAT = 79.45, 5.85, 81.95, 9.90
RES_DEG = 1.0 / 3600.0
WIDTH = round((MAX_LON - MIN_LON) / RES_DEG)   # 9000
HEIGHT = round((MAX_LAT - MIN_LAT) / RES_DEG)  # 14580
TILE_SZ = 1024
NODATA = -9999.0

# WGS84 ellipsoid constants
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = 2.0 * WGS84_F - WGS84_F * WGS84_F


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
    if ctypes.windll.kernel32.K32GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
        return round(pmc.PeakWorkingSetSize / (1024 * 1024), 2)
    return 0.0


def load_verified_sources() -> dict[str, dict[str, Any]]:
    man = json.loads(ACQ_MANIFEST.read_text(encoding="utf-8"))
    sources: dict[str, dict[str, Any]] = {}
    for entry in man["existing_valid_tiles"] + man["acquired_tiles"]:
        p = REPO_ROOT / entry["path"]
        expected_sha = entry.get("sha256") or entry["validation"]["sha256"]
        if p.stat().st_size != entry["size_bytes"]:
            raise RuntimeError(f"Size mismatch: {p}")
        if compute_sha256(p) != expected_sha:
            raise RuntimeError(f"SHA-256 mismatch: {p}")
        info = read_geotiff_info_and_array(p, read_array=False)
        sources[entry["tile"]] = {
            "path": p,
            "rel_path": entry["path"],
            "size_bytes": entry["size_bytes"],
            "sha256": expected_sha,
            "origin": info["origin"],
            "bounds": info["bounds"],
        }
    if len(sources) != 12:
        raise RuntimeError(f"Expected 12 valid tiles, got {len(sources)}")
    return sources


def build_geotiff_extratags() -> list[tuple[int, int, int, Any, bool]]:
    geokeys = (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326)
    nd_bytes = f"{NODATA}\x00".encode("ascii")
    return [
        (33550, 12, 3, (RES_DEG, RES_DEG, 0.0), True),
        (33922, 12, 6, (0.0, 0.0, 0.0, MIN_LON, MAX_LAT, 0.0), True),
        (34735, 3, len(geokeys), geokeys, True),
        (42113, 2, len(nd_bytes), nd_bytes, True),
    ]


def generate_dem_mosaic(sources: dict[str, dict[str, Any]], polys_all: list[Any]) -> dict[str, Any]:
    tifs = {tid: tifffile.TiffFile(info["path"]) for tid, info in sources.items()}
    ntiles_y = math.ceil(HEIGHT / TILE_SZ)
    ntiles_x = math.ceil(WIDTH / TILE_SZ)

    stats = {
        "adm0_land_pixels": 0,
        "valid_pixels_inside_adm0": 0,
        "nodata_inside_adm0": 0,
        "nodata_outside_adm0": 0,
        "min_m": float("inf"),
        "max_m": float("-inf"),
        "sum_m": 0.0,
    }

    def tile_gen() -> Iterator[np.ndarray]:
        for ty in range(ntiles_y):
            y0 = ty * TILE_SZ
            y1 = min(HEIGHT, y0 + TILE_SZ)
            bh = y1 - y0
            band = np.full((bh, WIDTH), NODATA, dtype=np.float32)

            band_maxy = MAX_LAT - y0 * RES_DEG
            band_miny = MAX_LAT - y1 * RES_DEG

            for tid, info in sources.items():
                tminx, tminy, tmaxx, tmaxy = info["bounds"]
                ox, oy = info["origin"]
                ix0, ix1 = max(MIN_LON, tminx), min(MAX_LON, tmaxx)
                iy0, iy1 = max(band_miny, tminy), min(band_maxy, tmaxy)
                if ix0 >= ix1 - 1e-11 or iy0 >= iy1 - 1e-11:
                    continue
                sr0 = max(0, round((oy - iy1) / RES_DEG))
                sr1 = min(3600, round((oy - iy0) / RES_DEG))
                sc0 = max(0, round((ix0 - ox) / RES_DEG))
                sc1 = min(3600, round((ix1 - ox) / RES_DEG))
                if sr1 <= sr0 or sc1 <= sc0:
                    continue
                sub = _read_tiff_window_manual(tifs[tid], tifs[tid].pages[0], sr0, sr1, sc0, sc1).astype(np.float32)
                dr0 = round((MAX_LAT - (oy - sr0 * RES_DEG)) / RES_DEG) - y0
                dc0 = round(((ox + sc0 * RES_DEG) - MIN_LON) / RES_DEG)
                band[dr0 : dr0 + sub.shape[0], dc0 : dc0 + sub.shape[1]] = sub
                del sub

            # Pixel-centre inclusion ADM0 mask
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

            adm0_px = int(np.sum(mask_band))
            stats["adm0_land_pixels"] += adm0_px
            stats["nodata_outside_adm0"] += int(band.size - adm0_px)
            in_vals = band[mask_band]
            valid_mask = (in_vals != NODATA) & np.isfinite(in_vals)
            v = in_vals[valid_mask]
            stats["valid_pixels_inside_adm0"] += int(v.size)
            stats["nodata_inside_adm0"] += int(in_vals.size - v.size)
            if v.size > 0:
                stats["min_m"] = min(stats["min_m"], float(np.min(v)))
                stats["max_m"] = max(stats["max_m"], float(np.max(v)))
                stats["sum_m"] += float(np.sum(v, dtype=np.float64))

            del img, mask_band, in_vals, v

            for tx in range(ntiles_x):
                x0 = tx * TILE_SZ
                x1 = min(WIDTH, x0 + TILE_SZ)
                bw = x1 - x0
                if bh == TILE_SZ and bw == TILE_SZ:
                    yield np.ascontiguousarray(band[:, x0:x1])
                else:
                    tile = np.full((TILE_SZ, TILE_SZ), NODATA, dtype=np.float32)
                    tile[:bh, :bw] = band[:, x0:x1]
                    yield tile

            del band
            if (ty + 1) % 5 == 0 or ty == ntiles_y - 1:
                gc.collect()
                print(f"[DEM MOSAIC] Band {ty + 1}/{ntiles_y} | Peak RSS: {get_peak_rss_mb()} MB", flush=True)

    try:
        tifffile.imwrite(
            OUT_DEM,
            tile_gen(),
            shape=(HEIGHT, WIDTH),
            dtype=np.float32,
            tile=(TILE_SZ, TILE_SZ),
            compression="zlib",
            extratags=build_geotiff_extratags(),
        )
    finally:
        for tf in tifs.values():
            tf.close()

    stats["mean_m"] = round(stats["sum_m"] / stats["valid_pixels_inside_adm0"], 3) if stats["valid_pixels_inside_adm0"] else None
    stats["min_m"] = round(stats["min_m"], 3)
    stats["max_m"] = round(stats["max_m"], 3)
    del stats["sum_m"]
    return stats


def _compute_band_slope_aspect(dem_tf: tifffile.TiffFile, y0: int, y1: int) -> tuple[np.ndarray, np.ndarray]:
    """Compute Horn 3x3 slope & aspect for rows [y0, y1) using 1-row halo & WGS84 ellipsoidal dx/dy."""
    bh = y1 - y0
    slope_out = np.full((bh, WIDTH), NODATA, dtype=np.float32)
    aspect_out = np.full((bh, WIDTH), NODATA, dtype=np.float32)

    ry0 = max(0, y0 - 1)
    ry1 = min(HEIGHT, y1 + 1)
    dem_sub = _read_tiff_window_manual(dem_tf, dem_tf.pages[0], ry0, ry1, 0, WIDTH)

    # Interior rows within dem_sub that have both top and bottom neighbors
    r_start = 1 if y0 > 0 else 1
    r_end = dem_sub.shape[0] - 1
    if r_end <= r_start:
        return slope_out, aspect_out

    # Global row indices corresponding to centers
    out_r0 = (ry0 + r_start) - y0
    out_r1 = (ry0 + r_end) - y0
    global_rows = np.arange(ry0 + r_start, ry0 + r_end, dtype=np.float64)

    phi = np.radians(MAX_LAT - (global_rows + 0.5) * RES_DEG)
    sin_phi = np.sin(phi)
    denom = 1.0 - WGS84_E2 * sin_phi * sin_phi
    m_rad = WGS84_A * (1.0 - WGS84_E2) / (denom ** 1.5)
    n_rad = WGS84_A / np.sqrt(denom)
    d_rad = math.radians(RES_DEG)
    dx_row = (n_rad * np.cos(phi) * d_rad)[:, None]
    dy_row = (m_rad * d_rad)[:, None]

    valid = (dem_sub != NODATA) & np.isfinite(dem_sub)
    v3x3 = valid[r_start:r_end, 1:-1] & (
        valid[r_start - 1 : r_end - 1, 0:-2] & valid[r_start - 1 : r_end - 1, 1:-1] & valid[r_start - 1 : r_end - 1, 2:]
        & valid[r_start:r_end, 0:-2] & valid[r_start:r_end, 2:]
        & valid[r_start + 1 : r_end + 1, 0:-2] & valid[r_start + 1 : r_end + 1, 1:-1] & valid[r_start + 1 : r_end + 1, 2:]
    )

    z1 = dem_sub[r_start - 1 : r_end - 1, 0:-2].astype(np.float64)
    z2 = dem_sub[r_start - 1 : r_end - 1, 1:-1].astype(np.float64)
    z3 = dem_sub[r_start - 1 : r_end - 1, 2:].astype(np.float64)
    z4 = dem_sub[r_start:r_end, 0:-2].astype(np.float64)
    z6 = dem_sub[r_start:r_end, 2:].astype(np.float64)
    z7 = dem_sub[r_start + 1 : r_end + 1, 0:-2].astype(np.float64)
    z8 = dem_sub[r_start + 1 : r_end + 1, 1:-1].astype(np.float64)
    z9 = dem_sub[r_start + 1 : r_end + 1, 2:].astype(np.float64)

    dz_dx = ((z3 + 2.0 * z6 + z9) - (z1 + 2.0 * z4 + z7)) / (8.0 * dx_row)
    dz_dy = ((z7 + 2.0 * z8 + z9) - (z1 + 2.0 * z2 + z3)) / (8.0 * dy_row)

    grad = np.hypot(dz_dx, dz_dy)
    slp = np.degrees(np.arctan(grad)).astype(np.float32)
    asp = (np.degrees(np.arctan2(-dz_dx, dz_dy)) + 360.0) % 360.0
    asp = np.where(grad < 1e-7, -1.0, asp).astype(np.float32)

    s_view = slope_out[out_r0:out_r1, 1:-1]
    a_view = aspect_out[out_r0:out_r1, 1:-1]
    s_view[v3x3] = slp[v3x3]
    a_view[v3x3] = asp[v3x3]
    return slope_out, aspect_out


def generate_terrain_derivatives() -> dict[str, Any]:
    ntiles_y = math.ceil(HEIGHT / TILE_SZ)
    ntiles_x = math.ceil(WIDTH / TILE_SZ)
    t_stats = {
        "slope_valid_pixels": 0,
        "slope_min_deg": float("inf"),
        "slope_max_deg": float("-inf"),
        "slope_sum_deg": 0.0,
        "aspect_valid_pixels": 0,
        "aspect_flat_pixels": 0,
    }

    with tifffile.TiffFile(OUT_DEM) as dem_tf:
        def slope_gen() -> Iterator[np.ndarray]:
            for ty in range(ntiles_y):
                y0, y1 = ty * TILE_SZ, min(HEIGHT, (ty + 1) * TILE_SZ)
                bh = y1 - y0
                slp, asp = _compute_band_slope_aspect(dem_tf, y0, y1)
                sv = slp[(slp != NODATA) & np.isfinite(slp)]
                t_stats["slope_valid_pixels"] += int(sv.size)
                if sv.size > 0:
                    t_stats["slope_min_deg"] = min(t_stats["slope_min_deg"], float(np.min(sv)))
                    t_stats["slope_max_deg"] = max(t_stats["slope_max_deg"], float(np.max(sv)))
                    t_stats["slope_sum_deg"] += float(np.sum(sv, dtype=np.float64))
                for tx in range(ntiles_x):
                    x0, x1 = tx * TILE_SZ, min(WIDTH, (tx + 1) * TILE_SZ)
                    bw = x1 - x0
                    if bh == TILE_SZ and bw == TILE_SZ:
                        yield np.ascontiguousarray(slp[:, x0:x1])
                    else:
                        tile = np.full((TILE_SZ, TILE_SZ), NODATA, dtype=np.float32)
                        tile[:bh, :bw] = slp[:, x0:x1]
                        yield tile
                del slp, asp, sv
                if (ty + 1) % 5 == 0 or ty == ntiles_y - 1:
                    gc.collect()
                    print(f"[SLOPE] Band {ty + 1}/{ntiles_y} | Peak RSS: {get_peak_rss_mb()} MB", flush=True)

        tifffile.imwrite(
            OUT_SLOPE,
            slope_gen(),
            shape=(HEIGHT, WIDTH),
            dtype=np.float32,
            tile=(TILE_SZ, TILE_SZ),
            compression="zlib",
            extratags=build_geotiff_extratags(),
        )

        def aspect_gen() -> Iterator[np.ndarray]:
            for ty in range(ntiles_y):
                y0, y1 = ty * TILE_SZ, min(HEIGHT, (ty + 1) * TILE_SZ)
                bh = y1 - y0
                slp, asp = _compute_band_slope_aspect(dem_tf, y0, y1)
                av = asp[(asp != NODATA) & np.isfinite(asp)]
                t_stats["aspect_valid_pixels"] += int(av.size)
                t_stats["aspect_flat_pixels"] += int(np.sum(av == -1.0))
                for tx in range(ntiles_x):
                    x0, x1 = tx * TILE_SZ, min(WIDTH, (tx + 1) * TILE_SZ)
                    bw = x1 - x0
                    if bh == TILE_SZ and bw == TILE_SZ:
                        yield np.ascontiguousarray(asp[:, x0:x1])
                    else:
                        tile = np.full((TILE_SZ, TILE_SZ), NODATA, dtype=np.float32)
                        tile[:bh, :bw] = asp[:, x0:x1]
                        yield tile
                del slp, asp, av
                if (ty + 1) % 5 == 0 or ty == ntiles_y - 1:
                    gc.collect()
                    print(f"[ASPECT] Band {ty + 1}/{ntiles_y} | Peak RSS: {get_peak_rss_mb()} MB", flush=True)

        tifffile.imwrite(
            OUT_ASPECT,
            aspect_gen(),
            shape=(HEIGHT, WIDTH),
            dtype=np.float32,
            tile=(TILE_SZ, TILE_SZ),
            compression="zlib",
            extratags=build_geotiff_extratags(),
        )

    t_stats["slope_mean_deg"] = round(t_stats["slope_sum_deg"] / t_stats["slope_valid_pixels"], 3) if t_stats["slope_valid_pixels"] else None
    t_stats["slope_min_deg"] = round(t_stats["slope_min_deg"], 3)
    t_stats["slope_max_deg"] = round(t_stats["slope_max_deg"], 3)
    del t_stats["slope_sum_deg"]
    return t_stats


def main() -> None:
    t0 = time.monotonic()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sources = load_verified_sources()

    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    polys_all = []
    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys_all.extend(coords if geom.get("type") == "MultiPolygon" else [coords])

    dem_stats = generate_dem_mosaic(sources, polys_all)
    terrain_stats = generate_terrain_derivatives()
    elapsed_s = round(time.monotonic() - t0, 2)
    peak_rss_mb = get_peak_rss_mb()

    manifest = {
        "manifest_id": "climateguard-national-dem-processing",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_tiles_count": len(sources),
        "source_tiles": {k: {"path": v["rel_path"], "size_bytes": v["size_bytes"], "sha256": v["sha256"]} for k, v in sources.items()},
        "processing_method": {
            "runtime": f"Python {sys.version.split()[0]}",
            "windowed_reader": "_read_tiff_window_manual (1024-row bands)",
            "adm0_clipping": "Pixel-centre inclusion against lka_admin0.geojson",
            "slope_aspect_method": "Horn 3x3 finite difference with row-exact WGS84 ellipsoidal dx(phi), dy(phi) and 1-row band halos; 3x3 valid neighbor requirement",
            "temp_uncompressed_rasters_created": 0,
        },
        "performance": {
            "elapsed_seconds": elapsed_s,
            "peak_rss_mb": peak_rss_mb,
        },
        "outputs": {
            "dsm_tif": {
                "path": OUT_DEM.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_DEM.stat().st_size,
                "sha256": compute_sha256(OUT_DEM),
                "shape": [HEIGHT, WIDTH],
                "dtype": "float32",
                "crs": "EPSG:4326",
                "vertical_datum": "EGM2008 (meters)",
                "nodata": NODATA,
            },
            "slope_tif": {
                "path": OUT_SLOPE.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_SLOPE.stat().st_size,
                "sha256": compute_sha256(OUT_SLOPE),
                "units": "degrees",
            },
            "aspect_tif": {
                "path": OUT_ASPECT.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_ASPECT.stat().st_size,
                "sha256": compute_sha256(OUT_ASPECT),
                "units": "degrees clockwise from North (-1.0 = flat)",
            },
        },
        "dem_stats": dem_stats,
        "terrain_stats": terrain_stats,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE in {elapsed_s}s | Peak RSS: {peak_rss_mb} MB | Manifest: {OUT_MANIFEST.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
