# ClimateGuard AI: National WorldCover Mosaic Preflight Report

**Generated at:** 2026-12-06T07:24+05:30  
**Preflight Manifest:** [`data/manifests/national-worldcover-mosaic-preflight.json`](../../data/manifests/national-worldcover-mosaic-preflight.json)  
**Preflight Decision:** **GO** (Windowed Pure-Python COG Processing)

---

## 1. Source Inventory Verification

All four intersecting **ESA WorldCover 10m 2021 v200** GeoTIFFs were inspected read-only and verified against their acquisition manifests:

| Tile | File | Size (Bytes) | SHA-256 Match | Shape | CRS | Dtype / NoData | Bounds (WGS84) |
| :--- | :--- | ---: | :---: | :---: | :---: | :---: | :--- |
| `N03E078` | `...N03E078_Map.pc.tif` | `2,233,905` | `True` | `36000×36000` | `EPSG:4326` | `uint8` / `0.0` | `[78.0, 3.0, 81.0, 6.0]` |
| `N06E078` | `...N06E078_Map.tif` | `34,407,738` | `True` | `36000×36000` | `EPSG:4326` | `uint8` / `0.0` | `[78.0, 6.0, 81.0, 9.0]` |
| `N06E081` | `...N06E081_Map.pc.tif` | `19,310,758` | `True` | `36000×36000` | `EPSG:4326` | `uint8` / `0.0` | `[81.0, 6.0, 84.0, 9.0]` |
| `N09E078` | `...N09E078_Map.pc.tif` | `92,254,923` | `True` | `36000×36000` | `EPSG:4326` | `uint8` / `0.0` | `[78.0, 9.0, 81.0, 12.0]` |

All 4 tiles use `ADOBE_DEFLATE` compression and `1024 × 1024` internal COG tiling.

---

## 2. Spatial Compatibility

- **Identical Pixel Grid:** All 4 tiles share `EPSG:4326`, exact `1/12000` deg (`8.333333333333333e-05` deg) pixel spacing, and `1024 × 1024` tile alignment.
- **Exact Boundary Alignment:** Adjacent tile edges (`6.0°N`, `9.0°N`, `81.0°E`) abut with zero overlaps and zero gaps.
- **No Reprojection or Resampling:** Output grid preserves `EPSG:4326` and native `1/12000` deg spacing, preserving discrete categorical WorldCover codes (`10..100`) without interpolation.
- **National ADM0 Validity:** `lka_admin0.geojson` contains `1` MultiPolygon (`391` parts, `0` unclosed rings), `100%` covered by the 4 tiles.

---

## 3. GIS Environment Audit

- **GDAL CLI (`gdalinfo`, `gdalwarp`, `gdalbuildvrt`, `gdal_merge.py`):** Not installed.
- **QGIS:** Not installed.
- **Python `osgeo`, `rasterio`, `pyproj`, `shapely`:** Not installed (`.venv-gis` remains blocked by Windows Application Control policy and was not bypassed).
- **Supported Runtime (`C:\Python314\python.exe` `3.14.7`):** `numpy`, `tifffile`, and `PIL` (`Pillow`) are available. Verified via read-only test that `_read_tiff_window_manual()` in `gis_pure_utils.py` decodes `1024 × 1024` `ADOBE_DEFLATE` COG windows directly (`(100, 100) uint8` decoded in `< 1s`) without loading full `36000 × 36000` tiles into RAM.

---

## 4. Resource Assessment (Windowed Processing Required)

- **System Resources:** `136.93 GB` free disk on `D:`; `11.73 GB` total RAM / **`1.15 GB` free RAM**.
- **Why Windowed Processing is Mandatory:** Loading even one full `36000 × 36000` `uint8` tile (`1.296 GB`) or the full national grid (`30000 × 48600 = 1.458 GB`) in RAM would exceed `1.15 GB` free RAM.
- **Windowed Pipeline Budget:**
  - Read intersecting COG windows tile-by-tile using `_read_tiff_window_manual()` (never `page.asarray()`).
  - Stage mosaic in a `1.458 GB` `np.memmap` file on `D:`.
  - Apply ADM0 mask in `10` horizontal bands (`4,860 × 30,000 = 145.8 MB` per band).
  - **Estimated Peak RAM:** `< 350 MB`
  - **Estimated Temp Disk:** `1.46 GB` (deleted after `zlib` GeoTIFF write)
  - **Estimated Output Size:** `100–160 MB` (DEFLATE-compressed)
  - **Estimated Processing Time:** `45–90 seconds`

---

## 5. Proposed Output Specification (Not Yet Created)

- **National Mosaic:** `data/processed/national/worldcover/sri_lanka_worldcover_2021_v200.tif` (`30000 × 48600`, `uint8`, `NoData=0`, `EPSG:4326`, bounds `[79.45, 5.85, 81.95, 9.90]`, `zlib` DEFLATE)
- **Class Statistics:** `data/processed/national/worldcover/sri_lanka_worldcover_class_statistics.csv`
- **Processing Manifest:** `data/manifests/national-worldcover-processing-manifest.json`

## 6. Preflight Decision: **GO**

All source integrity, spatial grid alignment, ADM0 validity, disk/RAM budget, and windowed COG decoding checks passed. Mosaic generation may proceed using the windowed `np.memmap` + `_read_tiff_window_manual()` pipeline.
