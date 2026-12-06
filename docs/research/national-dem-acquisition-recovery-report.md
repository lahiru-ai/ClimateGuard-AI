# ClimateGuard AI: National Copernicus DEM GLO-30 Acquisition Recovery Report

**Generated at:** 2026-12-06T10:19+05:30  
**Recovery Manifest:** [`data/manifests/national-dem-acquisition-recovery.json`](../../data/manifests/national-dem-acquisition-recovery.json)

---

## 1. Status Distinction

- **Source Integrity:** `PARTIAL` — `3` of `12` tiles are complete and decoded (`N06E079`, `N06E080`, `N05E080`; `51,862,606` bytes total); `1` tile (`N06E081`) is truncated (`1,269,760` B `.tif` + `1,310,720` B `.part` preserved separately); `8` tiles are missing (`218,429,133` B / `208.31 MB` remaining across the `9` incomplete/missing tiles).
- **Geographic Coverage:** `PARTIAL` — Only Southern & Kalu Ganga tiles (`N05E080`, `N06E079`, `N06E080`) are valid on disk; central, eastern, and northern Sri Lanka (`N06E081` through `N09E080`) are missing.
- **Scientific Validation:** `NOT_VALIDATED` — National mosaic, slope, and aspect have not been generated; Copernicus GLO-30 is a DSM (canopy/buildings included, EGM2008 meters), not a bare-earth DTM.

---

## 2. Existing Local DEM Verification

| Tile | File | Status | Size (Bytes) | Shape / CRS | Elevation Range (m, EGM2008) |
| :--- | :--- | :--- | ---: | :--- | :--- |
| `N06_00_E079_00` | `data/geo/dem/...N06_00_E079_00_DEM.tif` | `VALID_COMPLETE` | `2,995,555` | `3600×3600` / `EPSG:4326` | `-9.875` to `92.404` |
| `N06_00_E080_00` | `data/geo/dem/...N06_00_E080_00_DEM.tif` | `VALID_COMPLETE` | `47,653,237` | `3600×3600` / `EPSG:4326` | `-21.441` to `2510.300` |
| `N05_00_E080_00` | `data/raw/dem/copernicus_glo30/...N05_00_E080_00_DEM.tif` | `VALID_COMPLETE` | `1,213,814` | `3600×3600` / `EPSG:4326` | `-2.708` to `154.115` |
| `N06_00_E081_00` | `data/raw/dem/copernicus_glo30/...N06_00_E081_00_DEM.tif` | `TRUNCATED_INVALID` | `1,269,760` | Stream error `-5` | — |
| `N06_00_E081_00` | `data/raw/dem/copernicus_glo30/...N06_00_E081_00_DEM.tif.part` | `PARTIAL_PRESERVED` | `1,310,720` | Preserved for audit | — |

---

## 3. Missing Tiles Required for Sri Lanka ADM0 (`9` Remaining = `208.31 MB`)

- `N06_00_E081_00`: `27,972,443` B (replace truncated)
- `N07_00_E079_00`: `10,303,928` B
- `N07_00_E080_00`: `48,214,379` B
- `N07_00_E081_00`: `36,719,490` B
- `N08_00_E079_00`: `7,163,593` B
- `N08_00_E080_00`: `47,178,963` B
- `N08_00_E081_00`: `13,938,291` B
- `N09_00_E079_00`: `4,583,187` B
- `N09_00_E080_00`: `22,354,859` B

---

## 4. Authoritative Source Comparison (`HEAD` + `64 KB` Range Probes)

- **AWS Open Data (`copernicus-dem-30m.s3.amazonaws.com`):**
  - `N06_00_E081_00`: `HTTP 200`, `27,972,443` B, `Accept-Ranges: bytes`, `HTTP 206` at **`83.10 KB/s`**, `64 KB` prefix `SHA-256 = 0b1b2e0e471630291b3a44e38a8a157787e1e4a9898d022669f299fbe3c682a7` (**exact match** with local truncated `N06_00_E081_00_DEM.tif`).
- **Microsoft Planetary Computer (`cop-dem-glo-30` STAC + SAS):**
  - All `12` Sri Lanka items resolved in `1.32 s`, `15-min` SAS TTL.
  - `N06_00_E081_00`: `HTTP 200`, `27,972,083` B (`360` B smaller COG header), `HTTP 206` at **`86.64 KB/s`**, `64 KB` prefix `SHA-256 = bd60ad40625f49fc980c36c4b73e60169c25d457894368230de5fde3c5e963ab`.
  - **Byte-Identity Rule:** Because Planetary Computer re-wrote the COG header (`360` B difference), **never** mix Planetary Computer bytes into AWS `.part` files; use separate `*.pc.tif.part` / `*.pc.tif` filenames if using Planetary Computer.

---

## 5. Resource Estimates & Safe Acquisition Plan

- **Download Budget:** `208.31 MB` remaining (`~44.4 min` at `80 KB/s`).
- **Processing Budget (`14,580 × 9,000` `float32`, `500.56 MB` uncompressed):**
  - Stream `1024`-row bands via `_read_tiff_window_manual()` directly into tiled DEFLATE GeoTIFFs (`0` temporary uncompressed files, **`< 150 MB` peak RAM**).
  - Estimated outputs: DEM `120–180 MB`, Slope `140–200 MB`, Aspect `140–200 MB`.
- **Recommended Acquisition Strategy:**
  - Use `128 KB` HTTP Range chunks, `max_workers = 2`, bounded retries (`3` per chunk with exponential backoff), `3.0 KB/s` low-throughput guard, and expiry-aware SAS token reuse (if using Planetary Computer) or `128 KB` Range resume on AWS S3.
  - Validate every completed `3600 × 3600` `float32` `EPSG:4326` tile before marking it `VALID_COMPLETE` and before running any national mosaic.
