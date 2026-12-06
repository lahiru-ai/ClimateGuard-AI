# ClimateGuard AI: Planetary Computer WorldCover Downloader Optimization Report

**Generated at:** 2026-12-06T00:18+05:30  
**Optimized Script:** [`backend/scripts/acquire_worldcover_planetary_computer.py`](../../backend/scripts/acquire_worldcover_planetary_computer.py)  
**Optimization Manifest:** [`data/manifests/worldcover-downloader-optimization.json`](../../data/manifests/worldcover-downloader-optimization.json)

## 1. Bottleneck & Timing Measurements

Controlled in-memory probes (no `.part` files modified) against Planetary Computer STAC/SAS and `ai4edataeuwest.blob.core.windows.net` yielded:

- **STAC Query Latency:** `8,360.8 ms` (`8.36 s`) per run when uncached.
- **SAS Token Fetch Latency & TTL:** `483.1 ms`, with `msft:expiry` = **15 minutes** (previous script never refreshed the token, risking `HTTP 403` on runs > 15 min).
- **SHA-256 Hashing Overhead (92 MB):** `46.7 ms` (`0.047 s`, negligible).
- **Range Chunk Size Probes (`N03E078` at offset `655,360`):**
  - `128 KB` (`131,072` B): **`HTTP 206` in `11.658 s` (`10.98 KB/s`)** — reliable.
  - `256 KB` (`262,144` B): **`ReadTimeoutError` at `60 s`** — too large for current `~11–19 KB/s` throughput.
  - `512 KB`: Not recommended (exceeds `60 s` socket timeout).

---

## 2. Optimizations Implemented

1. **Cached STAC Href Resolution (`resolve_tile_hrefs`):** Reuses verified `ai4edataeuwest.blob.core.windows.net` asset URLs from [`worldcover-source-comparison.json`](../../data/manifests/worldcover-source-comparison.json) in `0` network calls (saving `8.36 s` per resume), with automatic STAC fallback.
2. **Expiry-Aware `SasTokenManager`:** Thread-safe token cache that parses `msft:expiry` and reuses the token across all tiles/chunks until `120 s` before expiry (or refreshes immediately on `HTTP 403`).
3. **Optimal `128 KB` Range Chunks:** Retained `128 KB` default (configurable via `--chunk-kb`) after `256 KB` timed out at `60 s`.
4. **Strict Integrity & Failure Safety:** Validates `HTTP 206`, `Content-Range: bytes <pos>-<end>/`, exact chunk length, `fh.flush()` per chunk, and `pos == expected_len` before promoting `*.pc.tif.part` -> `*.pc.tif`.
5. **Timing Instrumentation:** Records `network_s`, `disk_write_s`, `hash_s`, and `retries` per tile.

---

## 3. Verified Invariants

- **STAC Cache:** `0` network calls when `worldcover-source-comparison.json` is present.
- **SAS Reuse:** `1` token fetch for repeated calls within TTL.
- **Failed Chunk Safety:** Simulated chunk failure returned `STOPPED_ERROR`, preserved `.part` at `100` bytes, and did not create `.pc.tif`.
- **Exact Resume Offsets Preserved Untouched:**
  - `N03E078.pc.tif.part`: `655,360 / 2,233,905` bytes
  - `N06E081.pc.tif.part`: `786,432 / 19,310,758` bytes
  - `N09E078.pc.tif.part`: `1,572,864 / 92,254,923` bytes

---

## 4. Recommended Acquisition Time Budgets (at ~15 KB/s)

- **`N03E078` (`1,578,545` B remaining):** `--max-seconds 180` (~2 min)
- **`N06E081` (`18,524,326` B remaining):** `--max-seconds 1500` (~25 min)
- **`N09E078` (`90,682,059` B remaining):** `--max-seconds 6600` (~110 min, with automatic SAS token refresh every ~13 min)
