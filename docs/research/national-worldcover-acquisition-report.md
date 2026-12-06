# ClimateGuard AI: National ESA WorldCover 2021 v200 Acquisition Report

**Generated at:** 2026-12-05T23:37+05:30  
**Manifest:** [`data/manifests/national-worldcover-acquisition-manifest.json`](../../data/manifests/national-worldcover-acquisition-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

## 1. Executive Summary

Resumed acquisition of **ESA WorldCover 10m 2021 v200** for Sri Lanka using [acquire_national_worldcover.py](../../backend/scripts/acquire_national_worldcover.py) with chunked HTTP Range (`64 KB`, `HTTP 206`) downloading, bounded retries (3 per chunk with exponential backoff), max 2 workers, `--download-only` mode (no national mosaic created), and an `8 KB/s` low-throughput safeguard.

Because `esa-worldcover.s3.eu-central-1.amazonaws.com` throughput dropped to `6.2–10.0 KB/s` (and stalled on `N03E078`), acquisition stopped safely without infinite retries and preserved all `.part` files and the untouched `N06E078` tile.

---

## 2. Tile-by-Tile Byte-Level Progress & Integrity

| Tile | Status | Bytes on Disk | Expected Bytes | % Complete | TIFF / GeoTIFF Integrity | Sri Lanka ADM0 Share |
| :--- | :--- | ---: | ---: | ---: | :--- | ---: |
| `N06E078` | **COMPLETE (Preserved Untouched)** | `34,407,738` | `34,407,738` | `100.00%` | Valid `36000x36000` `uint8` `EPSG:4326`, NoData `0`, valid codes `[10, 30]` | **`61.107%`** |
| `N03E078` | **PARTIAL (`.part` Preserved)** | `208,468` | `2,233,905` | `9.33%` | Valid TIFF magic (`II*\x00`); stalled on resume | `0.403%` |
| `N06E081` | **PARTIAL (`.part` Preserved)** | `65,536` | `19,310,758` | `0.34%` | Valid TIFF magic (`II*\x00`); stopped at `6.2 KB/s` (`< 8 KB/s` guard) | `29.506%` |
| `N09E078` | **PARTIAL (`.part` Preserved)** | `131,072` | `92,254,923` | `0.14%` | Valid TIFF magic (`II*\x00`); `28.9 -> 10.0 KB/s`, then stalled | `8.984%` |

- **Current Verified Complete ADM0 Coverage:** **`61.107%`** (`N06E078` only).
- **Target ADM0 Coverage (All 4 Tiles):** **`100.000%`** (`61.107 + 29.506 + 8.984 + 0.403`).
- **National Mosaic Created:** `False` (deferred until all 4 tiles are complete).

---

## 3. Restrictions & Provenance Compliance

- `N06E078` (`SHA-256: a2de57f330a5a2e36014a3d0e86e8538f3b014d6ed8d7070165a2288a8e4b899`) was never modified or overwritten.
- All 3 partial `.part` files (`N03E078`, `N06E081`, `N09E078`) are preserved for future `HTTP 206` resume when network throughput improves.
- No SoilGrids, DEM, or CHIRPS downloads were initiated, and no model weights or thresholds were modified.
