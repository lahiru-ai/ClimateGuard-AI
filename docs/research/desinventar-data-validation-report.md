# DesInventar Historical Disaster Data Validation Report (Dataset A)

## 1. Acquisition Summary & Host Verification
- **Primary Operational Source Acquired:** UNDRR / LA RED DesInventar Sendai (`https://www.desinventar.net/DesInventar/profiletab.jsp?countrycode=lka&continue=y`), Sri Lanka database (`lka`, 130,134 national DataCards, metadata range `1965–2020`).
- **National DMC Portal Check (`http://www.desinventar.lk:8081/DesInventar/`):** Tested live (`main.jsp` returned HTTP 200 showing `144,175 DataCards` through `2026`), however both `geoserver.jsp` and `results.jsp` returned **HTTP 500** (`com.mysql.jdbc.exceptions.jdbc4.CommunicationsException: No operations allowed after connection closed` after ~123,370 s idle wait_timeout). Therefore automated extraction paused for `2021–2026` on `.lk:8081`, and verified `1965–2020` extraction was completed via official UNDRR `desinventar.net`.
- **Exporter Integrity Discovery:** DesInventar's TSV endpoint (`report_spreadsheet.jsp`) coerces SQL `NULL` numeric cells (including unrecorded `Deaths`, `Latitude`, `Longitude`, and `Rainfall`) to `0`. This pipeline exclusively uses `report_excel.jsp` (`.xls` BIFF8), verified to preserve genuinely empty cells (`XL_CELL_EMPTY`) distinctly from recorded zeros.
- **Acquisition Status:** `ACQUIRED_WITH_LIMITATIONS` (verified Ratnapura & Kalutara DSD coverage through 2020; post-2020 gap pending DMC `.lk:8081` database reconnection or direct DMC/NBRO CSV release).

## 2. Pilot Verification
A controlled pilot for **Ratnapura DSD (`lka009001012`)** and **Kalutara DSD (`lka001003021`)** (`2016–2020`) was executed first into [`data/raw/desinventar/pilot/`](file:///d:/ClimateGuard%20AI/data/raw/desinventar/pilot/pilot_validation_summary.json) before bulk district queries. Export row counts matched `results.jsp` reported hit counts 1:1, empty vs explicit zero cells remained separate, and `YYYY/MM/DD` dates normalized cleanly to ISO-8601.

## 3. Filtered Full Export Completeness (Ratnapura & Kalutara)
All queries target Ratnapura (`lka009001`, 17 DSDs) and Kalutara (`lka001003`, 14 DSDs) across hydro-meteorological hazard categories. Every chunk matched `results.jsp` total hit count with **zero truncation**:

| District | Hazard | Reported Hits (`results.jsp`) | Exported Rows (`.xls`) | Exact Match | Raw File |
|---|---|---:|---:|---|---|
| Ratnapura | FLOOD | 1008 | 1008 | YES | `desinventar_ratnapura_flood_1965_2026.xls` |
| Ratnapura | LANDSLIDE | 255 | 255 | YES | `desinventar_ratnapura_landslide_1965_2026.xls` |
| Ratnapura | FLASH FLOOD | 0 | 0 | YES | `N/A (0 hits)` |
| Ratnapura | HEAVY RAINS | 369 | 369 | YES | `desinventar_ratnapura_heavy_rains_1965_2026.xls` |
| Ratnapura | URBAN FLOOD | 10 | 10 | YES | `desinventar_ratnapura_urban_flood_1965_2026.xls` |
| Ratnapura | CYCLONE & FLOOD | 0 | 0 | YES | `N/A (0 hits)` |
| Ratnapura | LAND SUBSIDENCE | 8 | 8 | YES | `desinventar_ratnapura_land_subsidence_1965_2026.xls` |
| Kalutara | FLOOD | 562 | 562 | YES | `desinventar_kalutara_flood_1965_2026.xls` |
| Kalutara | LANDSLIDE | 71 | 71 | YES | `desinventar_kalutara_landslide_1965_2026.xls` |
| Kalutara | FLASH FLOOD | 0 | 0 | YES | `N/A (0 hits)` |
| Kalutara | HEAVY RAINS | 8 | 8 | YES | `desinventar_kalutara_heavy_rains_1965_2026.xls` |
| Kalutara | URBAN FLOOD | 6 | 6 | YES | `desinventar_kalutara_urban_flood_1965_2026.xls` |
| Kalutara | CYCLONE & FLOOD | 0 | 0 | YES | `N/A (0 hits)` |
| Kalutara | LAND SUBSIDENCE | 3 | 3 | YES | `desinventar_kalutara_land_subsidence_1965_2026.xls` |

- **Total Extracted Event Records:** **2300**
- **Observed ISO Date Span:** `1974-10-01` to `2019-12-31` (2300 valid ISO dates)
- **By District:** `{'Ratnapura': 1650, 'Kalutara': 650}`
- **By Event:** `{'FLOOD': 1570, 'LANDSLIDE': 326, 'HEAVY RAINS': 377, 'URBAN FLOOD': 16, 'LAND SUBSIDENCE': 11}`
- **Duplicate Review (Non-Destructive):** `3` potential duplicate groups (`6` rows) flagged via `duplicate_review_flag` for manual adjudication; `67` repeated serial numbers across chunks.

## 4. Missingness vs Explicit Zero Audit
| Field | Missing (`null`/blank) | Missing % | Explicit `0` |
|---|---:|---:|---:|
| `date_ymd` | 0 | 0.0% | 0 |
| `division` | 28 | 1.22% | 0 |
| `location` | 492 | 21.39% | 0 |
| `source` | 38 | 1.65% | 0 |
| `deaths` | 2160 | 93.91% | 0 |
| `houses_destroyed` | 1977 | 85.96% | 0 |
| `houses_damaged` | 1672 | 72.7% | 0 |
| `families_affected` | 444 | 19.3% | 0 |
| `rainfall_mm` | 2299 | 99.96% | 0 |
| `latitude` | 2287 | 99.43% | 0 |
| `longitude` | 2287 | 99.43% | 0 |

## 5. DSD Coverage Breakdown (Study Area Relevance)
Note: Not every DSD within Ratnapura District drains inside the Kalu Ganga basin (e.g., southern/southeastern Kolonna and Embilipitiya drain primarily toward Walawe Basin, while Pelmadulla/Ratnapura/Elapatha/Kuruvita/Kiriella/Ayagama/Kalawana/Nivithigala/Imbulpe/Balangoda/Eheliyagoda form Kalu Ganga headwaters/tributaries). Downstream basin intersection checks against HDX ADM3 DSD polygons and candidate HydroBASINS `4080049010` are documented in the cross-validation section of the master report.

### Ratnapura District (`lka009001`, 17 DSDs)
- **Balangoda**: 204
- **Kalawana**: 197
- **Kiriella**: 167
- **Ratnapura**: 149
- **Imbulpe**: 144
- **Elapatha**: 107
- **Ayagama**: 99
- **Nivithigala**: 88
- **Kuruvita**: 74
- **Opanayaka**: 73
- **Pelmadulla**: 68
- **Kahawatta**: 59
- **Eheliyagoda**: 54
- **Embilipitiya**: 42
- **Godakawela**: 41
- **Weligepola**: 34
- **Kolonna**: 33
- **MISSING**: 17

### Kalutara District (`lka001003`, 14 DSDs)
- **Bulathsinhala**: 106
- **Palindanuwara**: 104
- **Mathugama**: 46
- **Panadura**: 45
- **Walallavita**: 45
- **Bandaragama**: 40
- **Agalawatta**: 38
- **Horana**: 36
- **Dodangoda**: 35
- **Millaniya**: 34
- **Madurawala**: 31
- **Kalutara**: 30
- **Beruwala**: 28
- **Ingiriya**: 21
- **MISSING**: 11

## 6. Scientific Suitability & Constraints
- **Use for:** Historical district and DSD-level flood/landslide incidence baselines (1970s–2020), event-date lookup against CHIRPS v3 daily rainfall peaks, and validation of district vulnerability patterns.
- **Do NOT use for:** Exact property-level coordinate validation (`latitude`/`longitude` missing/unusable in nearly all records), standalone spatial ground truth without admin-polygon normalization, or 2021–2026 event completeness.
