# ClimateGuard AI: Sri Lanka National WorldCover 2021 v200 Processing Report

**Generated at:** 2026-12-06T07:42+05:30  
**Processing Script:** [`backend/scripts/process_national_worldcover_mosaic.py`](../../backend/scripts/process_national_worldcover_mosaic.py)  
**Processing Manifest:** [`data/manifests/national-worldcover-processing-manifest.json`](../../data/manifests/national-worldcover-processing-manifest.json)  
**Central Registry:** [`data/manifests/national-dataset-acquisition-registry.json`](../../data/manifests/national-dataset-acquisition-registry.json)

---

## 1. Executive Summary

Generated the national Sri Lanka **ESA WorldCover 10m 2021 v200** mosaic (`48,600 × 30,000` pixels, `EPSG:4326`, `1/12000` deg resolution, `uint8`, `NoData = 0`) from the four SHA-256-verified source tiles (`N03E078` PC, `N06E078` AWS, `N06E081` PC, `N09E078` PC).

- **Output GeoTIFF:** [`data/processed/national/worldcover/sri_lanka_worldcover_2021_v200.tif`](../../data/processed/national/worldcover/sri_lanka_worldcover_2021_v200.tif) (`35,825,580` bytes, `SHA-256: fb1024e5ab8d87b6f8e96a7594d8f2aaed09068348915a25c998ef910eebf9a8`, tiled `1024 × 1024`, `ADOBE_DEFLATE` compressed — not claimed as COG).
- **Class Statistics CSV:** [`data/processed/national/worldcover/sri_lanka_worldcover_class_statistics.csv`](../../data/processed/national/worldcover/sri_lanka_worldcover_class_statistics.csv) (`631` bytes, `SHA-256: 2e95d05e5e736ca59c67c794d2b1f02f8508cafc3ea04bbbc5c9ba72a34690f5`).
- **Processing Performance:** Completed in `35.26 s` with **`0` temporary uncompressed rasters** created on disk, streaming `1024`-row bands (`~30.7 MB` per band) directly into the tiled GeoTIFF.
- **National Coverage:** **`779,523,093 / 779,523,093` ADM0 land pixels (`100.0000%`)** classified (`0` NoData inside ADM0; `678,476,907` NoData pixels outside ADM0).

---

## 2. Processing & Clipping Methodology

- **Windowed Decoding:** Used `_read_tiff_window_manual()` in `gis_pure_utils.py` to decode intersecting `1024 × 1024` COG tiles band-by-band (`1024` rows), never loading full `36000 × 36000` source tiles into RAM.
- **No Resampling:** Preserved the exact native `EPSG:4326` `1/12000` deg grid and discrete categorical codes (`10..100`).
- **ADM0 Clipping (Pixel-Centre Inclusion):** Polygon coordinates from `lka_admin0.geojson` were mapped to pixel-centre coordinates `(lon - 79.45) / (1/12000) - 0.5`, `(9.90 - lat) / (1/12000) - 0.5` per `1024`-row band; pixels outside ADM0 were set to `0` (`NoData`).
- **Area Calculation:** Computed using latitude-corrected WGS84 ellipsoidal cell area per `1024`-row band; `NoData` (`0`) is excluded from all class percentages and areas.

---

## 3. National Land Cover Class Statistics (Sri Lanka ADM0)

| Code | Class Name | Valid Pixel Count | % of Valid | Approx. Area (km²) |
| ---: | :--- | ---: | ---: | ---: |
| `10` | Tree cover | `561,485,683` | `72.0294%` | `47,581.060` |
| `30` | Grassland | `91,855,162` | `11.7835%` | `7,778.422` |
| `40` | Cropland | `90,699,218` | `11.6352%` | `7,679.395` |
| `80` | Permanent water bodies | `17,270,246` | `2.2155%` | `1,462.073` |
| `50` | Built-up | `9,440,946` | `1.2111%` | `800.285` |
| `60` | Bare / sparse vegetation | `2,966,289` | `0.3805%` | `250.716` |
| `90` | Herbaceous wetland | `2,490,738` | `0.3195%` | `210.545` |
| `95` | Mangroves | `1,669,292` | `0.2141%` | `141.118` |
| `20` | Shrubland | `1,645,519` | `0.2111%` | `138.965` |
| **Total** | **Valid Classified (ADM0)** | **`779,523,093`** | **`100.0000%`** | **`66,042.579`** |

*(Outside-ADM0 `NoData = 0`: `678,476,907` pixels; inside-ADM0 `NoData = 0`: `0` pixels.)*

---

## 4. Independent Post-Processing Validation

All independent checks passed:
1. **Metadata & Layout:** `48600 × 30000`, `uint8`, `EPSG:4326`, origin `(79.45, 9.90)`, resolution `1/12000` deg, `NoData = 0.0`, `tile_shape = [1024, 1024]`, `ADOBE_DEFLATE`.
2. **Tile Seam & Pixel Conservation:** `240 × 240` windows straddling `6.0°N` (`N03E078`/`N06E078`), `81.0°E` (`N06E078`/`N06E081`), and `9.0°N` (`N06E078`/`N09E078`) matched raw source tiles pixel-for-pixel.
3. **Ocean NoData Clipping:** Ocean windows outside ADM0 verified `100%` `NoData = 0`.
4. **Independent Full-Grid Class Count:** Full-grid windowed pass (`48 × 30` tiles) reproduced every single class count in `sri_lanka_worldcover_class_statistics.csv` identically.
5. **Registry Statuses Updated:** `source_acquired = true`, `source_integrity_validated = true`, `spatial_coverage_validated = true`, `national_mosaic_processed = true`, `scientifically_validated = false` (assessed with 2021 satellite/agroforestry caveats; not yet integrated into risk models).
