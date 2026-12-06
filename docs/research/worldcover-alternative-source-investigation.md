# ClimateGuard AI: ESA WorldCover 2021 v200 Alternative Source Investigation

**Generated at:** 2026-12-05T23:50+05:30  
**Comparison Manifest:** [`data/manifests/worldcover-source-comparison.json`](../../data/manifests/worldcover-source-comparison.json)

## 1. Executive Summary

We investigated alternative authoritative distribution endpoints for **ESA WorldCover 10m 2021 v200** (`N03E078`, `N06E078`, `N06E081`, `N09E078`) using `HEAD` and `64 KB` HTTP Range (`bytes=0-65535`) probes only, without downloading complete tiles or modifying any existing files.

- **Best Verified Alternative Mirror:** **Microsoft Planetary Computer STAC / Azure Blob Storage** (`https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover` + anonymous SAS token endpoint `/api/sas/v1/token/esa-worldcover`).
  - Serves the exact same `v200` 2021 3°×3° COG tiles with **identical `Content-Length`** (`2,233,905`, `34,407,738`, `19,310,758`, `92,254,923` bytes), **`HTTP 206 Partial Content`** support, and **100% matching `64 KB` prefix `SHA-256` hashes** across all 4 tiles (`N03E078`, `N06E078`, `N06E081`, `N09E078`).
  - Measured `64 KB` probe speeds: `64.4 KB/s` (`N06E078`), `23.3 KB/s` (`N03E078`), `3.5 KB/s` (`N06E081`), `1.4 KB/s` (`N09E078`) — confirming that while Planetary Computer is a verified, accessible mirror, the underlying bottleneck is the current local/regional internet link.

---

## 2. Source Comparison Table

| Source Endpoint | Product & Naming | Auth / Access | HTTP Range (`206`) | Expected Sizes Match? | 64 KB Prefix SHA-256 Match? | Suitability for Sri Lanka |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AWS Open Data (Virtual-Hosted)** `esa-worldcover.s3.eu-central-1.amazonaws.com` | `v200/2021/map/ESA_WorldCover_10m_2021_v200_<TILE>_Map.tif` | Public, no auth | Yes (`bytes`) | Baseline | Baseline | **Primary** (currently throttled `6.2–10.0 KB/s`) |
| **AWS Open Data (Path-Style)** `s3.eu-central-1.amazonaws.com/esa-worldcover` | Same | Public, no auth | Yes (`bytes`) | Yes (`2,233,905` B) | Same S3 origin | Same origin as virtual-hosted |
| **Microsoft Planetary Computer (Azure Blob)** | `ESA_WorldCover_10m_2021_v200_<TILE>` STAC `map` asset | Public + free anonymous SAS token | Yes (`206`) | **Yes (4/4 exact)** | **Yes (4/4 exact)** | **Best verified mirror** (supports `HTTP 206` & COG windows) |
| **Zenodo Record `7254221`** (`10.5281/zenodo.7254221`) | `60deg_macrotile_*.zip` (`18` archives, `~124 GB` total) | Public, no auth | N/A (ZIP) | Macro-tile ZIPs only | Not comparable (ZIP) | **Unsuitable** (requires multi-GB 60°×60° ZIPs) |
| **VITO Terrascope** (`services.terrascope.be`) | `ESA_WORLDCOVER_10M_2021_V200` | **HTTP 401** (registration required) | Not tested | Not verified | Not verified | **Blocked** (requires auth) |
| **ESA Portal** (`worldcover2021.esa.int`) | `data/archive/...` | Timed out (`15s` connect timeout) | Not tested | Not verified | Not verified | **Unavailable** (timeout) |

---

## 3. Byte-Level Prefix Identity & Partial Resume Guidance

All 4 tiles on Planetary Computer matched our local AWS-origin files in both `Content-Length` and `SHA-256(bytes[0:65536])`:

- **`N03E078` (`2,233,905` B):** `9f470f23e1dc469476fbb9829d3577c6972c5f24ee007197749aa9996e82da8d` — **Match**
- **`N06E078` (`34,407,738` B):** `44f13e72188b58cebacbf72d62a9c3d740a827bf985930dc90c08c053b0fb154` — **Match**
- **`N06E081` (`19,310,758` B):** `1efdab63c67426dee789d40868199d0e34b6e3c9bbe3cdd870d22a35d686b020` — **Match**
- **`N09E078` (`92,254,923` B):** `6d2fb52e6759d397655f3ef554f3a4817860fe909680ca0dd3be778e254d3f5f` — **Match**

> [!NOTE]
> Because Planetary Computer STAC metadata does not publish full-file SHA-256 digests, full-file byte identity beyond the first `64 KB` is not proven until completion. To avoid risking corruption of existing AWS `.part` files, either resume the existing `.part` files from AWS when throughput recovers, **or** download from Planetary Computer to separate `*.pc.tif.part` filenames and validate the decoded `36000x36000` GeoTIFF before replacing.

---

## 4. Recommended Commands for Future Controlled Acquisition

1. **Resume existing AWS `.part` files when network throughput > 8 KB/s:**
```powershell
$env:PYTHONPATH="."
python backend/scripts/acquire_national_worldcover.py --download-only --max-seconds 600
```

2. **Alternative: Fetch fresh signed URL from Planetary Computer STAC & download to `*.pc.tif.part`:**
```powershell
python -c "
import requests
tok = requests.get('https://planetarycomputer.microsoft.com/api/sas/v1/token/esa-worldcover', timeout=15).json()['token']
stac = requests.get('https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover/items?bbox=79.45,5.85,81.95,9.90&datetime=2021-01-01T00:00:00Z/2021-12-31T23:59:59Z', timeout=20).json()
for f in stac['features']:
    print(f['id'], f['assets']['map']['href'] + '?' + tok)
"
```
Then pass the signed URL to `curl.exe -4 -C - -o data/raw/worldcover_2021/<TILE>.pc.tif.part "<SIGNED_URL>"`, validate with `read_geotiff_info_and_array()`, and only then run `acquire_national_worldcover.py` to build the national mosaic.
