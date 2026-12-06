"""
Prepare clipped Copernicus DEM GLO-30 mosaic for the Kalu Ganga Basin AOI.
Run using the Python 3.12 GIS environment:
  .\\.venv-gis\\Scripts\\python.exe backend\\scripts\\prepare_kalu_ganga_dem.py
"""

from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

from backend.config import GEO_DIR, KALU_GANGA_BBOX, KEY_MONITORING_STATIONS

DEM_DIR = GEO_DIR / "dem"
TILE_PATHS = [
    DEM_DIR / "Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif",
    DEM_DIR / "Copernicus_DSM_COG_10_N06_00_E080_00_DEM.tif",
]
OUT_TIF = DEM_DIR / "kalu_ganga_copernicus_glo30_clipped.tif"
OUT_ASC = DEM_DIR / "kalu_ganga_copernicus_glo30_clipped.asc"


def main() -> None:
    datasets = []
    for p in TILE_PATHS:
        if not p.exists():
            raise FileNotFoundError(f"Missing Copernicus DEM tile: {p}")
        src = rasterio.open(p)
        arr = src.read(1)
        print(
            f"TILE {p.name}: crs={src.crs}, res={src.res}, bounds={src.bounds}, "
            f"shape={src.shape}, nodata={src.nodata}, dtype={src.dtypes[0]}, "
            f"min={float(np.nanmin(arr)):.2f}m, max={float(np.nanmax(arr)):.2f}m"
        )
        datasets.append(src)

    mosaic, out_transform = merge(
        datasets,
        bounds=(
            KALU_GANGA_BBOX.min_lon,
            KALU_GANGA_BBOX.min_lat,
            KALU_GANGA_BBOX.max_lon,
            KALU_GANGA_BBOX.max_lat,
        ),
        nodata=-9999.0,
    )
    for src in datasets:
        src.close()

    band = mosaic[0].astype(np.float32)
    valid_mask = band != -9999.0
    print(
        f"CLIPPED MOSAIC: shape={band.shape}, valid_pixels={int(np.sum(valid_mask))}, "
        f"nodata_pixels={int(np.sum(~valid_mask))}, "
        f"min={float(np.min(band[valid_mask])):.2f}m, max={float(np.max(band[valid_mask])):.2f}m"
    )

    profile = {
        "driver": "GTiff",
        "height": band.shape[0],
        "width": band.shape[1],
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": out_transform,
        "nodata": -9999.0,
        "compress": "deflate",
    }
    with rasterio.open(OUT_TIF, "w", **profile) as dst:
        dst.write(band, 1)

    # Also write ESRI ASCII Grid + .meta.json sidecar for pure-NumPy backend compatibility
    cell_x = abs(float(out_transform.a))
    cell_y = abs(float(out_transform.e))
    origin_x = float(out_transform.c)
    origin_y = float(out_transform.f)
    height, width = band.shape
    yllcorner = origin_y - height * cell_y

    header = (
        f"ncols         {width}\n"
        f"nrows         {height}\n"
        f"xllcorner     {origin_x}\n"
        f"yllcorner     {yllcorner}\n"
        f"cellsize      {cell_x}\n"
        f"NODATA_value  -9999.0\n"
    )
    with open(OUT_ASC, "w", encoding="utf-8") as f:
        f.write(header)
        np.savetxt(f, band, fmt="%.3f")

    meta_sidecar = {
        "crs": "EPSG:4326",
        "width": width,
        "height": height,
        "cell_size_x": cell_x,
        "cell_size_y": cell_y,
        "origin_x": origin_x,
        "origin_y": origin_y,
        "nodata": -9999.0,
        "dtype": "float32",
        "data_source": "Copernicus DEM GLO-30 (ESA / Airbus, EGM2008, clipped to Kalu Ganga AOI)",
        "is_synthetic": False,
        "bounds": [origin_x, yllcorner, origin_x + width * cell_x, origin_y],
    }
    with open(OUT_ASC.with_suffix(".asc.meta.json"), "w", encoding="utf-8") as mf:
        json.dump(meta_sidecar, mf, indent=2)

    print(f"SAVED: {OUT_TIF.name} ({OUT_TIF.stat().st_size} bytes), {OUT_ASC.name} ({OUT_ASC.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
