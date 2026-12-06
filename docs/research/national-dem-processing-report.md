# ClimateGuard AI: Sri Lanka National Copernicus DEM GLO-30 Processing Report

**Generated at:** 2026-12-06T10:39+05:30  
**Processing Script:** [`backend/scripts/process_national_dem.py`](../../backend/scripts/process_national_dem.py)  
**Processing Manifest:** [`data/manifests/national-dem-processing-manifest.json`](../../data/manifests/national-dem-processing-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

---

## 1. Executive Summary

Created and independently audited the national Sri Lanka **Copernicus DEM GLO-30** Digital Surface Model (DSM) mosaic and terrain derivatives (slope and aspect) from the `12` SHA-256-verified source tiles (`3` pre-existing AWS tiles + `9` Planetary Computer tiles) in `59.16 s` with **`0` temporary uncompressed rasters** on disk.

> [!IMPORTANT]
> **Copernicus GLO-30 is a Digital Surface Model (DSM)** referenced to **EGM2008** (meters), including vegetation canopy and building heights — it is **not** a bare-earth Digital Terrain Model (DTM). Flow accumulation, drainage networks, and TWI were intentionally not generated and are not claimed as hydrology-validated.

---

## 2. Output Products Created

| Product | Path | Size (Bytes) | SHA-256 | Grid / Format |
| :--- | :--- | ---: | :--- | :--- |
| **National DSM** | [`data/processed/national/dem/sri_lanka_copernicus_glo30_dsm.tif`](../../data/processed/national/dem/sri_lanka_copernicus_glo30_dsm.tif) | `240,355,753` | `fea6fa89351f1e5a0b14e77ade4858c14b3c5a2542ad0418b81ab164669aebf7` | `14580×9000`, `float32`, `EPSG:4326`, `1/3600°`, `NoData=-9999.0`, tiled `1024×1024` `ADOBE_DEFLATE` |
| **Slope (deg)** | [`data/processed/national/dem/sri_lanka_slope_degrees.tif`](../../data/processed/national/dem/sri_lanka_slope_degrees.tif) | `247,765,922` | `ddec5890ea2e4499e6fe5be14ed32bb2e66cf1cba359ace9055e9437b7744ec6` | Same grid & layout; units: degrees `[0.0, 90.0]` |
| **Aspect (deg)** | [`data/processed/national/dem/sri_lanka_aspect_degrees.tif`](../../data/processed/national/dem/sri_lanka_aspect_degrees.tif) | `245,747,428` | `b33afcf1adae85eb092dfacc7ba69d450dcef79cbcd4b6844c4c3ce8360c178a` | Same grid & layout; clockwise from North `[0, 360)`, `-1.0 = flat` |

---

## 3. Processing, Slope & Aspect Methodology

- **Windowed Mosaic & ADM0 Clipping:** Streamed `1024`-row bands via `_read_tiff_window_manual()` directly into the tiled DEFLATE GeoTIFF without loading full `3600×3600` tiles or creating temporary uncompressed files. Clipped to `lka_admin0.geojson` using **pixel-centre inclusion** (`NoData = -9999.0` outside ADM0).
- **Slope & Aspect (Horn 3×3 with WGS84 Ellipsoidal Metric Spacing):**
  - Read `1024`-row bands with a `1`-row top/bottom halo across band boundaries so there are **zero tile-boundary seams**.
  - Computed exact row-by-row WGS84 ellipsoidal metric spacing: $\Delta x(\phi) = N(\phi)\cos(\phi)\Delta\lambda$ and $\Delta y(\phi) = M(\phi)\Delta\phi$ (never treating degrees as equal metric distances).
  - **Edge & NoData Handling:** All `9` cells in the 3×3 neighborhood must be valid (`!= -9999.0`); coastal/boundary cells lacking a complete 3×3 valid neighborhood are preserved as `NoData = -9999.0`.
  - **Flat Areas:** Where gradient `< 1e-7`, slope is `0.0°` and aspect is `-1.0` (`1,295,227` flat pixels).

---

## 4. Independent QA & Statistics Summary

- **National DSM Coverage (`lka_admin0.geojson`):** **`70,193,121 / 70,193,121` ADM0 land pixels (`100.0000%`)** valid (`0` NoData inside ADM0; `61,026,879` NoData outside ADM0). Elevation range: **`-21.441 m` to `2523.122 m`**, mean **`174.529 m`** (EGM2008).
- **Source-to-Mosaic Pixel Conservation:** Verified exact `float32` pixel-for-pixel agreement across sampled land windows in **all `12` source tiles**.
- **Slope & Aspect Coverage:** **`70,075,389`** valid pixels (`99.832%` of ADM0 land pixels; the `117,732` boundary pixels without a full 3×3 inland neighborhood are cleanly `NoData = -9999.0`). Slope range: **`0.0°` to `74.37°`**, mean **`6.151°`**. Ocean windows verified `100%` `NoData = -9999.0`.
- **Preserved Files:** All `12` valid raw tiles and both truncated `N06E081` files remain untouched.
- **Registry Status:** `PROCESSED_RESEARCH_DATASET` (`source_acquired = true`, `source_integrity_validated = true`, `spatial_coverage_validated = true`, `national_dem_processed = true`, `scientifically_validated = false`).
