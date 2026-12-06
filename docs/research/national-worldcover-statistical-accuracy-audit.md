# ClimateGuard AI: National WorldCover Statistical Accuracy Audit

**Generated at:** 2026-12-06T07:58+05:30  
**Mosaic Audited:** [`data/processed/national/worldcover/sri_lanka_worldcover_2021_v200.tif`](../../data/processed/national/worldcover/sri_lanka_worldcover_2021_v200.tif) (untouched)  
**Original CSV:** [`data/processed/national/worldcover/sri_lanka_worldcover_class_statistics.csv`](../../data/processed/national/worldcover/sri_lanka_worldcover_class_statistics.csv) (preserved)  
**Verified CSV:** [`data/processed/national/worldcover/sri_lanka_worldcover_class_statistics_verified.csv`](../../data/processed/national/worldcover/sri_lanka_worldcover_class_statistics_verified.csv)  
**Audit JSON:** [`data/manifests/national-worldcover-statistical-audit.json`](../../data/manifests/national-worldcover-statistical-audit.json)

---

## 1. Pixel-Count Validation vs. Physical Area Validation

We explicitly separate **pixel-count validation** (exact discrete raster counting) from **physical area validation** (continuous ellipsoidal surface integration):

### A. Pixel-Count Validation (`PASSED — 100% Exact`)
- **Total Grid Pixels:** `1,458,000,000` (`48,600 × 30,000`).
- **Valid Classified Pixels (Inside ADM0):** **`779,523,093`** (`100.0000%` of ADM0 land pixels).
- **NoData Pixels (`0`, Outside ADM0):** **`678,476,907`** (excluded from all class percentages and areas).
- **Class Count Verification:** Independent full-grid windowed counting reproduced every single class count in `sri_lanka_worldcover_class_statistics.csv` **100% identically** (`0` discrepancy).
- **Percentages:** Sum of 4-decimal rounded percentages = `99.9999%` (`100.0000%` within rounding).
- **Official ESA WorldCover 2021 v200 Legend Coverage:** `9` of `11` classes observed (`10, 20, 30, 40, 50, 60, 80, 90, 95`); `70` (Snow and ice) and `100` (Moss and lichen) are absent (`0` pixels, physically expected in Sri Lanka).

### B. Physical Area Validation (`REFINED — +9.077 km² / +0.0137%`)
- The original CSV did **not** assume a constant `100 m²` per pixel; it already used latitude-corrected `cos(lat)` per `1024`-row band with fixed `110,585.0 m/deg` (lat) and `111,320.0 m/deg` (lon), yielding **`66,042.579 km²`**.
- Our independent audit computed **exact row-by-row WGS84 ellipsoidal differential area** (`dA(φ) = M(φ) · N(φ) · cos(φ) · Δφ · Δλ` for all `48,600` rows), yielding **`66,051.656 km²`** (`+9.077 km²` or `+0.0137%` higher than the band-midpoint approximation).
- Accordingly, [`sri_lanka_worldcover_class_statistics_verified.csv`](../../data/processed/national/worldcover/sri_lanka_worldcover_class_statistics_verified.csv) provides the exact row-by-row WGS84 ellipsoidal areas while preserving the original CSV untouched.

---

## 2. Verified Class Statistics Table

| Code | Class Name | Valid Pixels | % Valid | Ellipsoidal Area (km²) | Original Approx. (km²) | Diff (km²) |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| `10` | Tree cover | `561,485,683` | `72.0294%` | `47,587.297` | `47,581.060` | `+6.237` |
| `30` | Grassland | `91,855,162` | `11.7835%` | `7,779.594` | `7,778.422` | `+1.172` |
| `40` | Cropland | `90,699,218` | `11.6352%` | `7,680.583` | `7,679.395` | `+1.188` |
| `80` | Permanent water bodies | `17,270,246` | `2.2155%` | `1,462.304` | `1,462.073` | `+0.231` |
| `50` | Built-up | `9,440,946` | `1.2111%` | `800.384` | `800.285` | `+0.099` |
| `60` | Bare / sparse vegetation | `2,966,289` | `0.3805%` | `250.765` | `250.716` | `+0.049` |
| `90` | Herbaceous wetland | `2,490,738` | `0.3195%` | `210.587` | `210.545` | `+0.042` |
| `95` | Mangroves | `1,669,292` | `0.2141%` | `141.146` | `141.118` | `+0.028` |
| `20` | Shrubland | `1,645,519` | `0.2111%` | `138.996` | `138.965` | `+0.031` |
| **Total** | **All Valid Classes** | **`779,523,093`** | **`99.9999%`** | **`66,051.656`** | **`66,042.579`** | **`+9.077`** |

---

## 3. Comparison with Independent Sri Lanka ADM0 Area

- **Independent ADM0 Polygon Area (UTM Zone 44N, `EPSG:32644`):** **`65,995.001 km²`** (`391` polygon parts in `lka_admin0.geojson`).
- **Difference vs. Classified Ellipsoidal Area (`66,051.656 km²`):** **`+56.655 km²` (`+0.086%`)**.
- **Explanation:**
  1. **UTM Zone 44N Scale Factor (`k₀ = 0.9996`):** Near central meridian `81°E`, UTM Zone 44N applies a `0.9996` linear scale factor, shrinking planar area by `1 - 0.9996² ≈ 0.080%` (`~52.8 km²`). Dividing `65,995.001 / 0.99920016` gives `~66,047.8 km²`.
  2. **Pixel-Centre Discretization (`~9.2 m` Coastline):** Rasterizing `391` coastal/island polygon parts at `1/12000` deg accounts for the remaining `~3.8 km²` (`0.006%`) boundary residual.
