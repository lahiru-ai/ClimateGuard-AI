# ClimateGuard AI: National Copernicus DEM GLO-30 Acquisition Report

**Generated at:** 2026-12-06T10:35+05:30  
**Acquisition Script:** [`backend/scripts/acquire_national_dem.py`](../../backend/scripts/acquire_national_dem.py)  
**Acquisition Manifest:** [`data/manifests/national-dem-acquisition-manifest.json`](../../data/manifests/national-dem-acquisition-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

---

## 1. Executive Summary

Completed controlled acquisition and validation of all **9 outstanding Copernicus DEM GLO-30 tiles** (`218,425,903` bytes / `208.31 MB` total) from **Microsoft Planetary Computer** (`cop-dem-glo-30`, `128 KB` HTTP Range chunks, `max_workers=2`, `2` SAS token fetches) into separate `*.pc.tif` files.

- **All `12/12` tiles covering Sri Lanka ADM0 (`100.0%`)** are now acquired and validated (`3` pre-existing valid AWS tiles + `9` newly acquired Planetary Computer tiles).
- **Preserved Files Untouched:** All `3` pre-existing valid tiles (`N06E079`, `N06E080`, `N05E080`) and both original truncated `N06E081` files (`Copernicus_DSM_COG_10_N06_00_E081_00_DEM.tif` `1,269,760` B + `.tif.part` `1,310,720` B) remain untouched.
- **No Mosaic / Derivatives Created:** National DEM mosaicking, clipping, slope, and aspect have not been run yet.

---

## 2. Newly Acquired & Validated Tiles (`9/9` Complete — Planetary Computer)

All 9 tiles passed size verification, GeoTIFF decoding, `3600 × 3600` shape, `float32` dtype, `EPSG:4326` CRS, `EGM2008` vertical datum (meters), plausible elevation range, and full-file SHA-256 verification:

| Tile | File | Size (Bytes) | Avg Speed | Elev Min–Max (m) | SHA-256 (Prefix) |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `N06_00_E081_00` | `...N06_00_E081_00_DEM.pc.tif` | `27,972,083` | `344.43 KB/s` | `-3.729` to `2034.032` | `2392d0a7741d...` |
| `N07_00_E079_00` | `...N07_00_E079_00_DEM.pc.tif` | `10,303,568` | `173.60 KB/s` | `-7.186` to `94.031` | `cafc8ab8fc0a...` |
| `N07_00_E080_00` | `...N07_00_E080_00_DEM.pc.tif` | `48,214,034` | `267.20 KB/s` | `7.071` to `2523.122` | `3a3a3660c8e3...` |
| `N07_00_E081_00` | `...N07_00_E081_00_DEM.pc.tif` | `36,719,130` | `255.55 KB/s` | `-9.798` to `1566.499` | `82d8b6a7a879...` |
| `N08_00_E079_00` | `...N08_00_E079_00_DEM.pc.tif` | `7,163,233` | — | `-4.465` to `105.355` | `b604679f24df...` |
| `N08_00_E080_00` | `...N08_00_E080_00_DEM.pc.tif` | `47,178,603` | — | `-0.639` to `757.348` | `1309abc1a4ed...` |
| `N08_00_E081_00` | `...N08_00_E081_00_DEM.pc.tif` | `13,937,931` | — | `-7.045` to `233.909` | `57adff3068a7...` |
| `N09_00_E079_00` | `...N09_00_E079_00_DEM.pc.tif` | `4,582,827` | — | `-6.010` to `29.699` | `1531a6b3c891...` |
| `N09_00_E080_00` | `...N09_00_E080_00_DEM.pc.tif` | `22,354,499` | — | `-4.792` to `114.747` | `e727e9f730eb...` |

---

## 3. Preserved Pre-Existing Files (Verified Untouched)

- `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif` (`2,995,555` B, `VALID_COMPLETE`, `-9.875` to `92.404 m`)
- `data/geo/dem/Copernicus_DSM_COG_10_N06_00_E080_00_DEM.tif` (`47,653,237` B, `VALID_COMPLETE`, `-21.441` to `2510.300 m`)
- `data/raw/dem/copernicus_glo30/Copernicus_DSM_COG_10_N05_00_E080_00_DEM.tif` (`1,213,814` B, `VALID_COMPLETE`, `-2.708` to `154.115 m`)
- `data/raw/dem/copernicus_glo30/Copernicus_DSM_COG_10_N06_00_E081_00_DEM.tif` (`1,269,760` B, `TRUNCATED_INVALID` preserved)
- `data/raw/dem/copernicus_glo30/Copernicus_DSM_COG_10_N06_00_E081_00_DEM.tif.part` (`1,310,720` B, `PARTIAL` preserved)

---

## 4. Registry Status

Updated `copernicus-dem-glo30-national-sri-lanka` in [`national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json) to:
- `acquisition_status`: `VALIDATED_SPATIAL_COVERAGE`
- `downloaded`: `True`, `integrity_validated`: `True`, `spatially_validated`: `True`, `processed`: `False`, `scientifically_validated`: `False`
