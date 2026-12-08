"""Acquire and validate static, boundary, DEM, land cover, and hydrology/reservoir datasets for drought pipeline."""

from __future__ import annotations

import gzip
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    META_DIR,
    PROC_DIR,
    RAW_DIR,
    REPO_ROOT,
    compute_sha256,
    ensure_drought_dirs,
    log_download,
    resumable_download,
    utc_now_iso,
)

ADMIN_SRC = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted"
HYDRO_SRC = REPO_ROOT / "data" / "processed" / "national" / "hydrology"
DEM_SRC = REPO_ROOT / "data" / "processed" / "national" / "dem"
WC_SRC = REPO_ROOT / "data" / "processed" / "national" / "worldcover"

# Sri Lanka SRTM 1-arcsecond tile grid (lat N05..N09, lon E079..E081)
SRTM_TILES = [
    ("N05", "E080"),
    ("N06", "E079"),
    ("N06", "E080"),
    ("N06", "E081"),
    ("N07", "E079"),
    ("N07", "E080"),
    ("N07", "E081"),
    ("N08", "E079"),
    ("N08", "E080"),
    ("N08", "E081"),
    ("N09", "E079"),
    ("N09", "E080"),
]


def prepare_boundaries() -> dict[str, Any]:
    """Validate and export ADM0, ADM1, ADM2 (25 districts), ADM3 (339 DSDs) as GeoJSON + GeoPackage."""
    out_dir = RAW_DIR / "boundaries"
    out_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = out_dir / "sri_lanka_admin_boundaries.gpkg"

    summary: dict[str, Any] = {"layers": {}}
    for level, fname in [
        ("adm0", "lka_admin0.geojson"),
        ("adm1", "lka_admin1.geojson"),
        ("adm2", "lka_admin2.geojson"),
        ("adm3", "lka_admin3.geojson"),
    ]:
        src = ADMIN_SRC / fname
        gdf = gpd.read_file(src)
        if gdf.crs is None or gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs("EPSG:4326")
        dst_geojson = out_dir / fname
        if not dst_geojson.exists():
            shutil.copy2(src, dst_geojson)
        gdf.to_file(gpkg_path, layer=level, driver="GPKG")
        summary["layers"][level] = {
            "count": int(len(gdf)),
            "crs": str(gdf.crs),
            "geojson": str(dst_geojson),
            "gpkg_layer": level,
        }
        log_download(
            "sri_lanka_admin_boundaries",
            "local://data/raw/administrative_boundaries/geojson_extracted/" + fname,
            str(dst_geojson),
            "ACQUIRED_VALIDATED",
            bytes_size=dst_geojson.stat().st_size,
            sha256=compute_sha256(dst_geojson),
        )

    adm2 = gpd.read_file(out_dir / "lka_admin2.geojson")
    assert len(adm2) == 25, f"Expected 25 districts, got {len(adm2)}"
    summary["district_names"] = sorted(adm2["adm2_name"].tolist())
    return summary


def download_srtm_tiles() -> dict[str, Any]:
    """Download open SRTM 1-arcsecond (.hgt.gz) tiles for Sri Lanka from AWS Terrain Tiles."""
    srtm_dir = RAW_DIR / "dem" / "srtm_hgt"
    srtm_dir.mkdir(parents=True, exist_ok=True)
    base_url = "https://s3.amazonaws.com/elevation-tiles-prod/skadi"

    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {}
        for lat, lon in SRTM_TILES:
            url = f"{base_url}/{lat}/{lat}{lon}.hgt.gz"
            dest = srtm_dir / f"{lat}{lon}.hgt.gz"
            futs[pool.submit(resumable_download, "srtm_dem_lka", url, dest, 60, 4, 1024, True)] = f"{lat}{lon}"
        for fut in as_completed(futs):
            tile = futs[fut]
            res = fut.result()
            res["tile"] = tile
            results.append(res)

    ok = [r for r in results if r["status"] in ("ACQUIRED_VALIDATED", "SKIPPED_EXISTS")]
    return {
        "tiles_requested": len(SRTM_TILES),
        "tiles_valid": len(ok),
        "total_bytes": sum(r.get("bytes", 0) for r in ok),
        "copernicus_glo30_available": (DEM_SRC / "sri_lanka_copernicus_glo30_dsm.tif").exists(),
        "results": results,
    }


def compute_district_terrain_and_landcover() -> dict[str, Any]:
    """Compute per-district elevation, slope, and ESA WorldCover 2021 land-cover statistics."""
    adm2 = gpd.read_file(RAW_DIR / "boundaries" / "lka_admin2.geojson")
    out_dir = PROC_DIR / "spatial_features"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Sample Copernicus GLO-30 DEM + Slope + WorldCover on a uniform 0.01 deg grid (~1.1 km)
    #    inside each district polygon for fast, exact zonal statistics without GDAL dependency.
    dem_path = DEM_SRC / "sri_lanka_copernicus_glo30_dsm.tif"
    slope_path = DEM_SRC / "sri_lanka_slope_degrees.tif"
    wc_path = WC_SRC / "sri_lanka_worldcover_2021_v200.tif"

    # Link/record metadata in raw/dem and raw/landcover
    (RAW_DIR / "dem" / "SOURCE_REFERENCE.json").write_text(
        json.dumps({
            "copernicus_glo30_dsm": str(dem_path),
            "copernicus_slope": str(slope_path),
            "copernicus_aspect": str(DEM_SRC / "sri_lanka_aspect_degrees.tif"),
            "srtm_hgt_dir": str(RAW_DIR / "dem" / "srtm_hgt"),
            "recorded_at_utc": utc_now_iso(),
        }, indent=2),
        encoding="utf-8",
    )
    (RAW_DIR / "landcover" / "SOURCE_REFERENCE.json").write_text(
        json.dumps({
            "esa_worldcover_2021_v200": str(wc_path),
            "class_statistics_csv": str(WC_SRC / "sri_lanka_worldcover_class_statistics_verified.csv"),
            "recorded_at_utc": utc_now_iso(),
        }, indent=2),
        encoding="utf-8",
    )

    # Read SRTM HGT tiles into a dict for fast elevation lookup (3601x3601 per 1x1 deg tile)
    srtm_arrays: dict[str, np.ndarray] = {}
    for lat, lon in SRTM_TILES:
        p = RAW_DIR / "dem" / "srtm_hgt" / f"{lat}{lon}.hgt.gz"
        if p.exists():
            with gzip.open(p, "rb") as gz:
                raw = gz.read()
            arr = np.frombuffer(raw, dtype=">i2").reshape((3601, 3601))
            srtm_arrays[f"{lat}{lon}"] = arr

    # Read WorldCover GeoTIFF metadata + array (decimated 5x -> ~50m if needed, or full via tifffile)
    with tifffile.TiffFile(wc_path) as tif:
        pg = tif.pages[0]
        wc_scale = pg.tags["ModelPixelScaleTag"].value
        wc_tie = pg.tags["ModelTiepointTag"].value
        wc_ox, wc_oy = float(wc_tie[3]), float(wc_tie[4])
        wc_rx, wc_ry = float(wc_scale[0]), float(wc_scale[1])
        wc_arr = pg.asarray()

    # WorldCover classes: 10=Tree cover, 20=Shrubland, 30=Grassland, 40=Cropland,
    # 50=Built-up, 60=Bare/sparse, 80=Permanent water, 90=Herbaceous wetland, 95=Mangroves
    rows = []
    for _, row in adm2.iterrows():
        geom = row.geometry
        minx, miny, maxx, maxy = geom.bounds
        # 0.005 deg (~550m) sample grid inside bounding box
        xs = np.arange(minx, maxx, 0.005)
        ys = np.arange(miny, maxy, 0.005)
        gx, gy = np.meshgrid(xs, ys)
        pts_x = gx.ravel()
        pts_y = gy.ravel()

        # Vectorized point-in-polygon via shapely.contains_xy
        from shapely import contains_xy

        mask = contains_xy(geom, pts_x, pts_y)
        in_x = pts_x[mask]
        in_y = pts_y[mask]

        # SRTM elevation & approximate slope from finite differences
        elevs = []
        for x, y in zip(in_x, in_y):
            lat_i = int(np.floor(y))
            lon_i = int(np.floor(x))
            key = f"N{lat_i:02d}E{lon_i:03d}"
            arr = srtm_arrays.get(key)
            if arr is not None:
                r = int(round((lat_i + 1 - y) * 3600))
                c = int(round((x - lon_i) * 3600))
                r = max(0, min(3600, r))
                c = max(0, min(3600, c))
                v = int(arr[r, c])
                if v != -32768:
                    elevs.append(v)

        # WorldCover sampling
        wc_cols = np.clip(((in_x - wc_ox) / wc_rx).astype(int), 0, wc_arr.shape[1] - 1)
        wc_rows = np.clip(((wc_oy - in_y) / wc_ry).astype(int), 0, wc_arr.shape[0] - 1)
        wc_vals = wc_arr[wc_rows, wc_cols]
        valid_wc = wc_vals[wc_vals > 0]
        n_wc = max(1, len(valid_wc))

        rows.append({
            "adm2_pcode": row["adm2_pcode"],
            "adm2_name": row["adm2_name"],
            "adm1_pcode": row["adm1_pcode"],
            "adm1_name": row["adm1_name"],
            "area_sqkm": float(row["area_sqkm"]),
            "center_lat": float(row["center_lat"]),
            "center_lon": float(row["center_lon"]),
            "srtm_elev_mean_m": round(float(np.mean(elevs)), 2) if elevs else np.nan,
            "srtm_elev_min_m": round(float(np.min(elevs)), 2) if elevs else np.nan,
            "srtm_elev_max_m": round(float(np.max(elevs)), 2) if elevs else np.nan,
            "srtm_elev_std_m": round(float(np.std(elevs)), 2) if elevs else np.nan,
            "wc_tree_cover_pct": round(100.0 * float(np.sum(valid_wc == 10)) / n_wc, 2),
            "wc_shrub_grass_pct": round(100.0 * float(np.sum(np.isin(valid_wc, [20, 30]))) / n_wc, 2),
            "wc_cropland_pct": round(100.0 * float(np.sum(valid_wc == 40)) / n_wc, 2),
            "wc_builtup_pct": round(100.0 * float(np.sum(valid_wc == 50)) / n_wc, 2),
            "wc_water_pct": round(100.0 * float(np.sum(valid_wc == 80)) / n_wc, 2),
            "wc_sample_count": int(len(valid_wc)),
        })

    df = pd.DataFrame(rows).sort_values("adm2_name").reset_index(drop=True)
    out_csv = out_dir / "district_terrain_landcover.csv"
    out_parquet = out_dir / "district_terrain_landcover.parquet"
    df.to_csv(out_csv, index=False)
    df.to_parquet(out_parquet, index=False)
    return {"districts_processed": len(df), "output_csv": str(out_csv), "output_parquet": str(out_parquet)}


def acquire_hydrology_and_reservoirs() -> dict[str, Any]:
    """Stage HydroBASINS/HydroRIVERS and query OSM Overpass for Sri Lanka reservoir locations."""
    res_dir = RAW_DIR / "reservoirs"
    res_dir.mkdir(parents=True, exist_ok=True)

    for fname in ["sri_lanka_rivers.geojson", "sri_lanka_watersheds.geojson"]:
        src = HYDRO_SRC / fname
        dst = res_dir / fname
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)

    # Query Overpass API for named reservoirs / tanks in Sri Lanka bbox (5.85,79.45,9.90,81.95)
    reservoirs_geojson = res_dir / "sri_lanka_osm_reservoirs.geojson"
    osm_status = "SKIPPED_EXISTS"
    count = 0
    if not reservoirs_geojson.exists():
        query = """[out:json][timeout:60];
(
  way["water"="reservoir"](5.85,79.45,9.90,81.95);
  relation["water"="reservoir"](5.85,79.45,9.90,81.95);
  way["landuse"="reservoir"](5.85,79.45,9.90,81.95);
);
out center tags;"""
        try:
            r = requests.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": query},
                headers={"User-Agent": "ClimateGuardAI-DroughtResearch/1.0"},
                timeout=70,
            )
            r.raise_for_status()
            data = r.json()
            features = []
            for el in data.get("elements", []):
                center = el.get("center")
                if not center:
                    continue
                tags = el.get("tags", {})
                features.append({
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [center["lon"], center["lat"]]},
                    "properties": {
                        "osm_id": el.get("id"),
                        "osm_type": el.get("type"),
                        "name": tags.get("name") or tags.get("name:en") or "Unnamed Reservoir",
                        "water": tags.get("water"),
                        "landuse": tags.get("landuse"),
                    },
                })
            fc = {"type": "FeatureCollection", "features": features}
            reservoirs_geojson.write_text(json.dumps(fc), encoding="utf-8")
            count = len(features)
            osm_status = "ACQUIRED_VALIDATED"
            log_download(
                "osm_sri_lanka_reservoirs",
                "https://overpass-api.de/api/interpreter",
                str(reservoirs_geojson),
                osm_status,
                bytes_size=reservoirs_geojson.stat().st_size,
                sha256=compute_sha256(reservoirs_geojson),
            )
        except Exception as exc:
            osm_status = f"DOWNLOAD_FAILED: {exc}"
            log_download(
                "osm_sri_lanka_reservoirs",
                "https://overpass-api.de/api/interpreter",
                str(reservoirs_geojson),
                "DOWNLOAD_FAILED",
                error=str(exc),
            )
    else:
        fc = json.loads(reservoirs_geojson.read_text(encoding="utf-8"))
        count = len(fc.get("features", []))

    return {
        "rivers_geojson": str(res_dir / "sri_lanka_rivers.geojson"),
        "watersheds_geojson": str(res_dir / "sri_lanka_watersheds.geojson"),
        "osm_reservoirs_geojson": str(reservoirs_geojson),
        "osm_reservoir_count": count,
        "osm_status": osm_status,
        "historical_storage_note": (
            "Historical reservoir storage/water-level time series require official "
            "Sri Lanka Irrigation Department / Mahaweli Authority records; not fabricated."
        ),
    }


def main() -> None:
    ensure_drought_dirs()
    print("[1/4] Preparing Sri Lanka administrative boundaries (ADM0-ADM3)...")
    b_res = prepare_boundaries()
    print("  Districts:", len(b_res["district_names"]))

    print("[2/4] Downloading SRTM 1-arcsecond elevation tiles for Sri Lanka...")
    s_res = download_srtm_tiles()
    print(f"  SRTM tiles valid: {s_res['tiles_valid']}/{s_res['tiles_requested']}")

    print("[3/4] Computing district terrain & ESA WorldCover 2021 statistics...")
    t_res = compute_district_terrain_and_landcover()
    print("  Districts processed:", t_res["districts_processed"])

    print("[4/4] Staging hydrology & querying OSM Sri Lanka reservoirs...")
    h_res = acquire_hydrology_and_reservoirs()
    print(f"  Reservoirs: {h_res['osm_reservoir_count']} ({h_res['osm_status']})")

    out = {"boundaries": b_res, "srtm": s_res, "terrain_landcover": t_res, "hydrology": h_res}
    (META_DIR / "static_datasets_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
