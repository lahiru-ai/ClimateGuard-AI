# ClimateGuard AI: National SoilGrids v2.0 & ESA WorldCover 2021 Acquisition Report

**Generated at:** 2026-12-05T22:55+05:30  
**Combined Manifest:** [`data/manifests/national-soilgrids-worldcover-manifest.json`](../../data/manifests/national-soilgrids-worldcover-manifest.json)  
**Central Acquisition Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

## 1. Executive Summary

This report documents the resumed national acquisition and processing of **ISRIC SoilGrids 250m v2.0** and **ESA WorldCover 2021 v200** for Sri Lanka (`79.45E–81.95E, 5.85N–9.90N`), preserving all pre-existing files without initiating DEM or CHIRPS downloads.

- **SoilGrids v2.0 (`PARTIALLY_AVAILABLE`):** Preserved all `26` existing valid GeoTIFFs, acquired **`6` new raw WCS GeoTIFFs** (`32/150` total), verified GeoTIFF integrity on all `32` files, and processed all `32` layers into [`data/processed/national/soil/`](../../data/processed/national/soil/) clipped to Sri Lanka ADM0 (`94.484%` national land coverage; remaining `5.516%` is SoilGrids' native urban/water/rock NoData mask). Remaining `118` layers were deferred after measuring `maps.isric.org` WCS throughput at `~2.2 KB/s` (`66,389` bytes in `30.0s`).
- **ESA WorldCover 2021 v200 (`PARTIALLY_AVAILABLE`):** Verified tile intersections against `lka_admin0.geojson` (`N03E078`, `N06E078`, `N06E081`, `N09E078`; `N09E081` has `0` ADM0 vertices) and verified `HTTP 200` on all 3 missing tile URLs. Preserved `N06E078` (`34,407,738` bytes) untouched and preserved partial `N03E078.tif.part` (`208,468` bytes). Remaining `113.8 MB` across `N03E078`, `N06E081`, and `N09E078` was deferred after measuring `esa-worldcover.s3.eu-central-1.amazonaws.com` throughput at `~6.9 KB/s` (`~4.6 hours` estimated). National mosaicking/clipping was not run because `3/4` tiles are missing.

---

## 2. ISRIC SoilGrids 250m v2.0 Results

- **Source:** `https://maps.isric.org/` (WCS 1.0.0 `GEOTIFF_INT16`, `EPSG:4326`, `0.00225 deg` / ~250 m, `CC BY 4.0`).
- **Existing Files Preserved (`26`):** `clay` (`0-5cm`, `5-15cm`, `15-30cm`, `30-60cm`, `60-100cm` partial stats) and `sand` (`0-5cm` `mean`, `Q0.05`, `Q0.95`, `uncertainty`) in `data/raw/soilgrids_national/`.
- **Newly Acquired Raw Files (`6`):**
  - `data/raw/soilgrids_national/soilgrids_clay_15-30cm_mean_lka_raw.tif`
  - `data/raw/soilgrids_national/soilgrids_clay_5-15cm_Q0.5_lka_raw.tif`
  - `data/raw/soilgrids_national/soilgrids_sand_5-15cm_mean_lka_raw.tif`
  - `data/raw/soilgrids_national/soilgrids_sand_5-15cm_Q0.05_lka_raw.tif`
  - `data/raw/soilgrids_national/soilgrids_sand_5-15cm_Q0.5_lka_raw.tif`
  - `data/raw/soilgrids_national/soilgrids_sand_5-15cm_uncertainty_lka_raw.tif`
- **NoData & Unit Preservation:**
  - `mean`, `Q0.05`, `Q0.5`, `Q0.95` layers preserve `int16` NoData `-32768`.
  - `uncertainty` layers (whose upstream MapServer WCS `GDAL_NODATA` tag reports `65535` while storing `32767` in `int16`) preserve `32767` as `int16` NoData so inland water/urban masks are never treated as valid data.
- **Processed Outputs (`32` clipped GeoTIFFs + Summary CSV):**
  - Summary table: [`data/processed/national/soil/sri_lanka_soilgrids_summary.csv`](../../data/processed/national/soil/sri_lanka_soilgrids_summary.csv)
  - Spatial coverage: `1,015,955 / 1,075,265` ADM0 land pixels (`94.484%`) across all `32` processed layers.
- **Failed / Deferred Requests:**
  - `GetCapabilities` timed out (`45s` initially), resolved with retry/fallback.
  - Individual timeouts observed on `clay_30-60cm_mean`, `sand_0-5cm_Q0.5`, `sand_5-15cm_Q0.95`; `118` remaining layers deferred due to `~2.2 KB/s` upstream WCS throughput.

---

## 3. ESA WorldCover 2021 v200 Results

- **Tile Intersection Audit (`lka_admin0.geojson`):**
  - `N03E078` (`78–81E, 3–6N`): `7,674` ADM0 vertices — **Required** (`HTTP 200`, `2,233,905` bytes).
  - `N06E078` (`78–81E, 6–9N`): `88,023` ADM0 vertices — **Preserved untouched** (`34,407,738` bytes).
  - `N06E081` (`81–84E, 6–9N`): `54,794` ADM0 vertices — **Required** (`HTTP 200`, `19,310,758` bytes).
  - `N09E078` (`78–81E, 9–12N`): `128,449` ADM0 vertices — **Required** (`HTTP 200`, `92,254,923` bytes).
  - `N09E081` (`81–84E, 9–12N`): `0` ADM0 vertices — **Not required**.
- **Files on Disk:**
  - Preserved complete: `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N06E078_Map.tif` (`34,407,738` bytes).
  - Preserved partial: `data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N03E078_Map.tif.part` (`208,468` bytes).
- **Processing Status:** `NOT_PROCESSED` (`0%` national mosaic generated; incomplete tiles cannot be mosaicked into a national product).
- **Blocker:** `esa-worldcover.s3.eu-central-1.amazonaws.com` throughput measured at `~6.9 KB/s` (`~4.6 hours` for `113.8 MB` remaining).

---

## 4. Environment & Status Distinction

- **GIS Processing Environment:** Pure-Python (`C:\Python314\python.exe` `3.14.7`) with `numpy`, `tifffile`, `PIL`, `pyshp`, and `requests` successfully executed SoilGrids clipping and GeoTIFF validation. `rasterio`, `shapely`, `pyproj`, and `osgeo` are not installed, and `.venv-gis` remains blocked by Windows Application Control policy.
- **Registry Status Distinction:** Both SoilGrids (`32/150` layers: downloaded=partial, integrity=validated, spatial=validated, processed=partial, scientifically_validated=`false`) and WorldCover (`1/4` tiles: downloaded=partial, integrity=partial, spatial=`false`, processed=`false`, scientifically_validated=`false`) are accurately recorded in [`national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json).
