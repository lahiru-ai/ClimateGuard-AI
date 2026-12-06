# ClimateGuard AI: National Dataset Acquisition Recovery Report

**Generated at:** 2026-12-05T22:20+05:30  
**Registry Manifest:** [`data/manifests/national-acquisition-recovery.json`](../../data/manifests/national-acquisition-recovery.json)

## 1. Executive Summary

Following the interruption of the national Sri Lanka geospatial dataset acquisition run, a read-only recovery audit was performed across all acquisition scripts, downloaded files, partial downloads, running processes, and Python/GIS environments. No large downloads were initiated, no partial or original source files were deleted, and all existing Kalu Ganga research datasets remain intact.

- **Completed & Validated (National):**
  - **Administrative Boundaries (ADM0–ADM4):** Pre-existing verified dataset preserved (`1` ADM0, `9` ADM1, `25` ADM2, `339` ADM3, `14,043` ADM4).
  - **HydroSHEDS National Candidate Hydrology:** Extracted from existing Asia shapefiles into [`sri_lanka_rivers.geojson`](../../data/processed/national/hydrology/sri_lanka_rivers.geojson) (`5,693` segments, `4,199,534` bytes) and [`sri_lanka_watersheds.geojson`](../../data/processed/national/hydrology/sri_lanka_watersheds.geojson) (`80` sub-basins, `643,478` bytes, `0` unclosed rings).
- **Partially Downloaded:**
  - **Copernicus DEM GLO-30:** `3` of `12` tiles valid (`N06E079`, `N06E080` pre-existing; `N05E080` newly acquired & valid); `N06E081` truncated (`1,269,760` bytes `.tif` + `1,310,720` bytes `.part`); `8` tiles not yet acquired.
  - **ISRIC SoilGrids 250m v2.0:** `26` of `150` national WCS GeoTIFF layers acquired in [`data/raw/soilgrids_national/`](../../data/raw/soilgrids_national/) (`21.82` MB total, all `26` verified valid GeoTIFFs); `124` layers remaining; `0` processed files.
  - **ESA WorldCover 2021 v200:** `1` of `4` tiles present (`N06E078`, `34,407,738` bytes, pre-existing); `3` tiles (`N03E078`, `N06E081`, `N09E078`) not yet downloaded.
  - **DesInventar:** `2` of `25` districts (`Ratnapura`, `Kalutara`) acquired prior to expansion.
- **Not Acquired (National):**
  - **CHIRPS v3.0 National (`rnl`, `sat`, `monthly`):** `0` national files in [`data/raw/chirps/`](../../data/raw/chirps/). (Kalu Ganga AOI CHIRPS in `data/raw/chirps_v3/` remains intact.)
  - **Open-Meteo National Weather Cache:** Not yet created (`data/weather.db` covers 4 Kalu Ganga stations only, stale at `2026-11-26`).

---

## 2. Running Processes & System Resources

- **Active acquisition / download processes:** `0` (`python` acquisition scripts and `curl` processes are all stopped).
- **Other Python processes:** `1` pre-existing worker (`PID 10812`, `python.exe`, `27.5 MB`, started `7:33:02 PM`, `--multiprocessing-fork`), not an active acquisition script.
- **Disk Space (Drive `D:`):** `62.87 GB` used, `137.13 GB` free.
- **System RAM:** `11.73 GB` total, `1.94 GB` free.

---

## 3. Environment Assessment

| Environment / Interpreter | Version | Key Available Packages | Limitations / Status |
| :--- | :--- | :--- | :--- |
| `C:\Python314\python.exe` (Default) | 3.14.7 | `numpy`, `tifffile`, `shapefile` (`pyshp`), `requests`, `openpyxl`, `xlrd`, `PIL` | `rasterio`, `shapely`, `pyproj`, `osgeo`, `geopandas` are **not installed**; pure-Python + `tifffile`/`pyshp`/`PIL` pipeline is used instead. |
| `D:\ClimateGuard AI\.venv\Scripts\python.exe` | 3.14.7 | Empty base venv | `numpy`, `tifffile`, `rasterio`, `shapely`, `pyproj` are **not installed** (previous `pip install` timed out on PyPI). |
| `D:\ClimateGuard AI\.venv-gis\Scripts\python.exe` | 3.12.14 | Compiled GIS wheels (`cp312-win_amd64`) | **Blocked by Windows Application Control policy**; cannot execute. |

---

## 4. Script & Dataset Reconciliation

| Dataset ID | Status | Actual Files & Sizes | Partial / Incomplete Files | Failed / Blocked Endpoints |
| :--- | :--- | :--- | :--- | :--- |
| `lka-adm-boundaries-national` | `VALIDATED_SPATIAL_COVERAGE` | Existing HDX COD-AB ADM0–ADM4 preserved | None | None |
| `hydrosheds-national-sri-lanka-candidate` | `VALIDATED_SPATIAL_COVERAGE` | `sri_lanka_rivers.geojson` (`4,199,534` B, SHA-256 `c92346aa...`), `sri_lanka_watersheds.geojson` (`643,478` B, SHA-256 `cb0d0cb3...`) | None | None (candidate unofficial model) |
| `copernicus-dem-glo30-national-sri-lanka` | `PARTIALLY_DOWNLOADED` | `N06E079` (`2,995,555` B, pre-existing), `N06E080` (`47,653,237` B, pre-existing), `N05E080` (`1,213,814` B, SHA-256 `4f8276c4...`, valid `3600x3600` GeoTIFF) | `Copernicus_DSM_COG_10_N06_00_E081_00_DEM.tif` (`1,269,760` B, truncated stream error `-5`), `.tif.part` (`1,310,720` B) | `copernicus-dem-30m.s3.amazonaws.com` (WinError 10054 / stalled large transfers); `opentopography.s3.sdsc.edu` (ReadTimeout 15s); `portal.opentopography.org` (HTTP 401) |
| `isric-soilgrids-v2-national-sri-lanka` | `PARTIALLY_DOWNLOADED` | `26` raw WCS GeoTIFFs in `data/raw/soilgrids_national/` (`21.82` MB total, all `26` valid); `0` processed files | `124` of `150` layers not yet fetched | Interrupted by server restart (no upstream error on `maps.isric.org`) |
| `esa-worldcover-2021-v200-national-sri-lanka` | `PARTIALLY_DOWNLOADED` | `ESA_WorldCover_10m_2021_v200_N06E078_Map.tif` (`34,407,738` B, pre-existing) | `3` tiles (`N03E078`, `N06E081`, `N09E078`) not yet downloaded | `esa-worldcover.s3.eu-central-1.amazonaws.com` had transient WinError 10054 during probe |
| `chirps-v3-0-national-sri-lanka` | `NOT_ACQUIRED` | `0` national files | None | Timed out at 300s / stopped on server restart |
| `desinventar-national-sri-lanka` | `PARTIALLY_DOWNLOADED` | Ratnapura & Kalutara (`2/25` districts) preserved | `23` districts not yet acquired | `desinventar.lk:8081` HTTP 500 for 2021–2026 |
| `open-meteo-national-weather-cache` | `NOT_ACQUIRED` | `data/weather.db` (`430,080` B, 4 Kalu Ganga stations only) | National reference locations not cached | None |

---

## 5. Recommended Next Acquisition Steps (When Resumed)

1. **ISRIC SoilGrids (`acquire_national_soilgrids.py`):** Highest reliability — resume from the `26` cached raw files to fetch the remaining `124` WCS layers and generate `data/processed/national/soil/`.
2. **ESA WorldCover 2021 (`acquire_national_worldcover.py`):** Download the `3` remaining tiles (`N03E078`, `N06E081`, `N09E078`) with retry/backoff and run the low-RAM band-memmap clipper (`145 MB` peak per band).
3. **Copernicus DEM GLO-30 (`acquire_national_dem.py`):** Remove/replace the truncated `Copernicus_DSM_COG_10_N06_00_E081_00_DEM.tif` (`1.27 MB` vs `27.97 MB` expected) or resume from `.part` using chunked HTTP Range requests (`2–4 MB` per range request) to avoid single-stream S3 connection resets (`WinError 10054`).
4. **CHIRPS v3.0 National (`acquire_national_chirps.py`):** Run year-by-year or product-by-product (`monthly`, then `rnl`, then `sat`) so each stage completes well within timeout and checkpoints `.npz` files per year.
5. **DesInventar Remaining 23 Districts & Open-Meteo National Cache:** Acquire remaining 23 districts from `www.desinventar.net` and build the national 25-district Open-Meteo cache.
