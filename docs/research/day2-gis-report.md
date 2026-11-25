# ClimateGuard AI — Day 2 GIS Technical Report

**Date**: 2026-11-25  
**Base Commit**: `8b6790c`  
**Status**: Complete (32/32 tests passing; awaiting approval for Day 3)  

---

## 1. Environment Verification (Task 1)

### Commands Executed & Actual Outputs
- `python --version`: `Python 3.14.7`
- `py --list`: `-V:3.14 * Python 3.14 (64-bit)`
- `git status`: `On branch master`, `nothing to commit, working tree clean` (`8b6790c`)
- Dependency check:
  - Installed: `numpy 2.5.3`, `pytest 9.2.0`
  - Missing: `geopandas`, `rasterio`, `shapely`, `pyproj`, `matplotlib`, `whitebox`

### Recommended Compatible Virtual Environment
Do **not** overwrite the existing Python 3.14 environment. For full GDAL/GeoTIFF/WhiteboxTools execution on Windows, create a dedicated Python **3.11 or 3.12** environment using Conda/Miniforge (which avoids pip/Windows AppLocker C-extension wheel issues):
```bash
conda create -n climateguard-gis python=3.12 geopandas rasterio shapely pyproj matplotlib whitebox pytest -c conda-forge
conda activate climateguard-gis
```

---

## 2. Copernicus DEM GLO-30 Investigation (Task 2)

- **Official Source**: Copernicus Data Space Ecosystem (`https://dataspace.copernicus.eu/`)
- **Geographic Coverage**: Global landmasses, distributed in 1° × 1° tiles (geocells).
- **Spatial Resolution**: 1 arc-second (~30 meters at the equator).
- **Coordinate Reference System**:
  - Horizontal: **WGS 84 (`EPSG:4326`)**
  - Vertical: **EGM2008 Geoid (`EPSG:3855`)**, elevation in meters.
  - **Note**: GLO-30 is a Digital Surface Model (DSM), not a bare-earth DTM; forest canopy (e.g., Sinharaja) and buildings can raise apparent surface elevation.
- **Tiles Covering Kalu Ganga Study Area (`6.40°N–6.95°N`, `79.90°E–80.70°E`)**:
  - `N06E079` (`Copernicus_DSM_10_N06_00_E079_00` — covers `6°N–7°N, 79°E–80°E`)
  - `N06E080` (`Copernicus_DSM_10_N06_00_E080_00` — covers `6°N–7°N, 80°E–81°E`)
- **Download Procedure**: Register a free account on `https://dataspace.copernicus.eu/` and download via Copernicus Browser or OData/STAC API (or use the AWS Open Data mirror `copernicus-dem-30m`).
- **Licensing & Attribution**: Copernicus Open Access License (free and open).
- **Workspace Status**: **No real DEM GeoTIFF files are currently downloaded in the workspace.**

---

## 3. Study Area GeoJSON Validation Report (Task 3)

Executed `StudyAreaValidator.validate_geojson_file(Path("data/geo/kalu_ganga_basin.geojson"))`:

| Property | Observed Value |
|---|---|
| **Feature Count** | `5` (1 Polygon + 4 Point markers) |
| **CRS** | `urn:ogc:def:crs:OGC:1.3:CRS84` (WGS84 lon/lat) |
| **Geometry Validity** | `true` (`0` ring-closure or self-intersection errors) |
| **Bounding Box (WGS84)** | `[79.9607, 6.42, 80.7, 6.92]` |
| **Computed Area** | `2745.38 km²` via `Spherical Excess (WGS84 mean radius 6,371,008.8 m)` |
| **is_verified_watershed** | `false` |
| **Provenance** | `APPROXIMATE_SCHEMATIC_AOI_PLACEHOLDER (Not an official HydroSHEDS or Irrigation Dept watershed boundary)` |
| **Limitations** | 16-vertex schematic polygon only; point features are approximate locality markers, not surveyed gauge GPS coordinates. |

---

## 4. Terrain Processing Pipeline (Task 4)

Implemented in [backend/src/gis/spatial_processor.py](file:///d:/ClimateGuard%20AI/backend/src/gis/spatial_processor.py):
1. **DEM Loading & Inspection** (`load_dem`, `inspect_dem`): Supports GeoTIFF via Rasterio (when installed) and ESRI ASCII Grid (`.asc`) + JSON sidecar metadata via NumPy; converts NoData to `np.nan` and reports valid/NoData pixel counts and elevation min/max/mean.
2. **Metadata & CRS Validation** (`validate_raster_metadata`): Enforces non-empty CRS, positive dimensions/cell sizes, and finite origins; converts geographic degrees (`EPSG:4326`) to local meters for derivative calculations.
3. **DEM Clipping** (`clip_dem_to_polygon`): Crops to polygon bounding window and masks exterior pixels to `np.nan`.
4. **Slope (degrees)** (`calculate_slope_degrees`): Horn's (1981) 3×3 finite-difference method, propagating `np.nan` on borders and NoData windows.
5. **Aspect (azimuth degrees)** (`calculate_aspect_degrees`): Clockwise from North `[0, 360)`, returning `-1.0` for flat cells.
6. **Topographic Wetness Index (TWI)** (`calculate_twi`): Computes $\text{TWI} = \ln(a / \tan\beta)$ and **strictly requires** a matching positive `flow_accumulation_cells` array.

---

## 5. Automated Test Results (Task 5)

Added 11 new Day 2 tests across [test_spatial_processor.py](file:///d:/ClimateGuard%20AI/backend/tests/test_spatial_processor.py) and [test_study_area_validator.py](file:///d:/ClimateGuard%20AI/backend/tests/test_study_area_validator.py).

- `python -m pytest backend/tests`: **32 passed in 0.37s**
- `python -m unittest discover -s backend/tests -v`: **Ran 32 tests in 0.055s — OK**

---

## 6. Known Limitations
1. Real Copernicus DEM GLO-30 GeoTIFF tiles (`N06E079`, `N06E080`) are not yet downloaded locally; terrain tests use explicitly labelled `SYNTHETIC` ASCII Grid rasters.
2. `rasterio`, `geopandas`, `shapely`, `pyproj`, `matplotlib`, and `whitebox` are not installed in the current Python 3.14 environment.
3. `kalu_ganga_basin.geojson` remains a schematic placeholder (`is_verified_watershed: false`) pending HydroSHEDS / Survey Department watershed ingestion.
