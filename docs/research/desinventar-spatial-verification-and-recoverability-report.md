# DesInventar Historical Event Spatial Verification and Geographic Recoverability Report

**Report Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Study Area:** Kalu Ganga Basin Candidate Boundary (`HydroBASINS L08 MAIN_BAS=4080049010`, Ratnapura & Kalutara Districts)  
**Verification Module:** [`desinventar_spatial_verification.py`](file:///d:/ClimateGuard%20AI/backend/src/features/desinventar_spatial_verification.py)  
**Output Dataset:** [`desinventar_spatial_verified_research_dataset.json`](file:///d:/ClimateGuard%20AI/data/processed/desinventar/desinventar_spatial_verified_research_dataset.json)  
**QA Suite:** [`test_desinventar_spatial_verification.py`](file:///d:/ClimateGuard%20AI/backend/tests/test_desinventar_spatial_verification.py)

---

## 1. Executive Summary

All **`2,300`** DesInventar hydro-meteorological records (`1,650` Ratnapura, `650` Kalutara; `1974-10-01` to `2019-12-31`) were audited against Sri Lankan Survey Department / HDX COD-AB ADM3 (`53` DSDs) and ADM4 (`1,337` GN divisions across Ratnapura & Kalutara) boundaries and the candidate HydroBASINS L08 watershed without fabricating coordinates or overwriting original source attributes.

Key recoverability findings:
- Only **`6`** records (`0.26%`) have `VERIFIED_COORDINATES` inside the candidate Kalu Ganga basin (`7` more have coordinates outside).
- **`1,014`** records (`44.09%`) are recoverable to a unique exact **ADM4 Grama Niladhari (GN) division polygon** (`VERIFIED_ADMINISTRATIVE_LOCALITY`) inside or intersecting the candidate basin — representing **administrative polygon attribution**, **not** exact disaster-event point coordinates.
- **`290`** records (`12.61%`) are `VERIFIED_OUTSIDE_CANDIDATE_BASIN` (`7` point coordinates + `283` exact ADM4 GN polygons completely outside the candidate basin).
- **`373`** records (`16.22%`) are `AMBIGUOUS_LOCALITY` (multi-GN strings, directional subdivisions, transliteration/fuzzy candidates requiring manual adjudication).
- **`134`** records (`5.83%`) are `UNRESOLVED_LOCALITY`, and **`483`** records (`21.00%`) are `ADMINISTRATIVE_ONLY` (no locality/GN text).

---

## 2. Source Audit & Administrative Boundary Alignment

### 2.1 Existing Record Attributes (`2,300` Rows)
- **Districts (`adm2`):** `Ratnapura` (`1,650`), `Kalutara` (`650`).
- **Divisions (`adm3`):** `31` named DSDs + `28` rows with missing `division` (`27` without coordinates; `1` with coordinates).
  - Exact ADM3 matches: `399` administrative-only rows; `4` known transliteration differences (`Mathugama`↔`Matugama`, `Walallavita`↔`Walallawita`, `Kahawatta`↔`Kahawattha`, `Opanayaka`↔`Opanayake`) resolved deterministically (`57` administrative-only rows, plus GN lookups inside those DSDs).
- **Localities (`adm4`):** `1,808` rows carry `location` text (`990` unique strings, commonly suffixed with `(GN)` or comma-separated multi-GN lists); `492` rows lack `location` text.
- **Coordinates & Duplicates:** `13` rows have `valid_sri_lanka` coordinates (`2,287` missing); `6` rows (`3` groups) carry `duplicate_review_flag=True`.

### 2.2 DSD Boundary Crossing Analysis (`32` Ratnapura & Kalutara DSDs)
- **Completely Contained in Candidate Basin (`9` DSDs):** `Kalutara: Bulathsinhala, Madurawala, Millaniya`; `Ratnapura: Ayagama, Elapatha, Kahawattha, Kiriella, Nivithigala, Pelmadulla`.
- **Crossing Candidate Basin Boundary (`18` DSDs):** `Kalutara: Agalawatta, Bandaragama, Dodangoda, Horana, Ingiriya, Kalutara, Matugama, Palindanuwara, Panadura, Walallawita`; `Ratnapura: Balangoda, Eheliyagoda, Godakawela, Kalawana, Kuruvita, Opanayake, Ratnapura, Weligepola`.
- **Completely Outside Candidate Basin (`5` DSDs):** `Kalutara: Beruwala`; `Ratnapura: Embilipitiya, Imbulpe, Kalthota, Kolonna`.

---

## 3. Geographic Confidence Classification Summary

| Confidence Classification | Record Count | % of Total | Definition & Scientific Interpretation |
|---|---:|---:|---|
| **`VERIFIED_COORDINATES`** | **`6`** | `0.26%` | Valid Sri Lanka source coordinates falling inside candidate HydroBASINS L08 (`4080049010`). |
| **`VERIFIED_ADMINISTRATIVE_LOCALITY`** | **`1,014`** | `44.09%` | Unique exact normalized ADM4 GN polygon match inside/intersecting candidate basin. **Polygon != exact event point.** |
| **`VERIFIED_OUTSIDE_CANDIDATE_BASIN`** | **`290`** | `12.61%` | `7` valid point coordinates + `283` exact ADM4 GN polygons completely outside candidate basin (`OUTSIDE_CANDIDATE_BASIN`). |
| **`AMBIGUOUS_LOCALITY`** | **`373`** | `16.22%` | Multi-locality strings (`120`), fuzzy candidates (`163`), directional subdivisions (`57`), or transliteration candidates (`33`) — never auto-verified. |
| **`UNRESOLVED_LOCALITY`** | **`134`** | `5.83%` | Locality text present, but no exact, transliteration, or fuzzy ADM4 match found. |
| **`ADMINISTRATIVE_ONLY`** | **`483`** | `21.00%` | No locality/GN text and no coordinates (District/DSD only). |
| **Total** | **`2,300`** | **`100.00%`** | `100%` of original source attributes preserved in `source_attributes`. |

### Candidate Basin Intersection Breakdown
- `CONTAINED_IN_CANDIDATE_BASIN`: **`1,185`**
- `INTERSECTS_CANDIDATE_BASIN_BOUNDARY`: **`706`** (event's precise position relative to the watershed divide remains uncertain)
- `OUTSIDE_CANDIDATE_BASIN`: **`368`** (`283` ADM4 + `85` outside-basin DSD administrative-only)
- `UNKNOWN`: **`28`** (missing DSD or unmatched)
- `POINT_INSIDE_CANDIDATE_BASIN`: **`6`**
- `POINT_OUTSIDE_CANDIDATE_BASIN`: **`7`**

---

## 4. Match Method Breakdown

| Match Method | Count | Notes |
|---|---:|---|
| `exact_adm4_within_dsd` | `1,297` | `1,014` inside/intersecting + `283` outside candidate basin |
| `exact_adm3` | `399` | Administrative-only records matched to exact DSD |
| `fuzzy_candidate_requires_review` | `163` | Held as `AMBIGUOUS_LOCALITY` |
| `no_adm4_match` | `134` | `UNRESOLVED_LOCALITY` |
| `multi_locality_string` | `120` | Comma/slash/ampersand multi-GN records (`AMBIGUOUS_LOCALITY`) |
| `directional_subdivision_ambiguous` | `57` | e.g., `Asgangula` matching `North`/`South` (`AMBIGUOUS_LOCALITY`) |
| `normalized_transliteration_adm3` | `57` | Administrative-only DSD transliterations (`Mathugama`, `Kahawatta`, etc.) |
| `transliteration_candidate_requires_review` | `33` | Held as `AMBIGUOUS_LOCALITY` |
| `missing_division` | `27` | District-only records without DSD or locality |
| `existing_source_coordinates` | `13` | `6` inside + `7` outside candidate basin |

---

## 5. Quality Assurance Results

Executed `python -m pytest tests/test_desinventar_spatial_verification.py -v`: **`5 passed in 6.86s`**:
- `test_total_record_count_and_no_fabricated_coordinates` — **PASSED** (`2,300` rows, only `13` original coordinate pairs)
- `test_exact_administrative_matches_and_polygon_caveat` — **PASSED** (`1,014` `VERIFIED_ADMINISTRATIVE_LOCALITY`, polygon caveat preserved)
- `test_transliteration_and_ambiguous_matches_never_auto_verified` — **PASSED** (`373` `AMBIGUOUS_LOCALITY`)
- `test_duplicate_records_and_missing_locality_names` — **PASSED** (`6` duplicate-flagged rows, `483` `ADMINISTRATIVE_ONLY`)
- `test_crossing_dsds_and_outside_basin_records` — **PASSED** (`18` crossing DSDs, `290` outside-basin records, `6` verified inside-basin points)

---

## 6. Geographic Limitations & Institutional Data Recommendations

1. **Polygon Support vs. Point Hazard Validation:** Even with `1,014` exact ADM4 GN matches, GN polygons (`~1–15 km²`) cannot validate point-scale (`30 m` DEM) landslide failure sites or localized flash-flood depths; they support **GN/DSD-level exposure screening only**.
2. **Boundary Uncertainty:** `706` records fall in administrative units that intersect the candidate HydroBASINS boundary (`18` of `32` DSDs cross the divide). An authoritative **Survey Department / Irrigation Department Kalu Ganga watershed boundary** is required to resolve divide-straddling GNs.
3. **Institutional Data Requests:**
   - **DMC:** Request raw `desinventar.lk` export (`2020–2026` + any internal GPS coordinates) and resolve the `373` `AMBIGUOUS_LOCALITY` / `134` `UNRESOLVED_LOCALITY` records with District Disaster Management Coordinating Units (DDMCU Ratnapura & Kalutara).
   - **NBRO:** Request GPS-surveyed landslide failure points and `1:10,000` / `1:50,000` landslide hazard zonation polygons for pixel-level landslide validation.
   - **Survey / Irrigation Departments:** Request authoritative Kalu Ganga watershed and river centerline shapefiles to replace candidate HydroBASINS/HydroRIVERS layers.
