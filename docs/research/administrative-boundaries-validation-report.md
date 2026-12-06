# Official Sri Lanka Administrative Boundaries Validation Report (Dataset G)

## 1. Provenance & Integrity Verification
- **Dataset:** HDX `cod-ab-lka` (*Sri Lanka - Subnational Administrative Boundaries*), originating from **Survey Department of Sri Lanka** (`https://www.survey.gov.lk/sdweb/home.php`), distributed by OCHA FISS (`https://data.humdata.org/api/3/action/package_show?id=cod-ab-lka`).
- **Last Modified:** `2026-01-26T15:49:40.474034` (Source validity `[2022-08-16T00:00:00 TO 2025-10-30T23:59:59]`, Licence: `CC BY-IGO`)
- **Raw GeoJSON Archive SHA-256:** `ae6af39f1d440d3b775f0936ff97e5b61c12b99264cc84721cf64e1070a703c7` (`133,318,694` bytes, `7` files verified intact)
- **Hierarchy Workbook SHA-256:** `b47d718c6d6e8d67b93a9769a2dc9f0bd73afcfa250c379110aacc3e4b52c95f` (`3,530,929` bytes)
- **UN SALB Check (`https://salb.un.org/en/data/lka`):** Returned `HTTP 200` (client-rendered page; historical pre-2006 SALB boundaries require interactive web download on UN GeoPortal).

## 2. National Layer Inventory Verified
| File Layer | Feature Count | Geometry Types | Null Geometries |
|---|---:|---|---:|
| `lka_admin0.geojson` | 1 | `{'MultiPolygon': 1}` | 0 |
| `lka_admin1.geojson` | 9 | `{'Polygon': 3, 'MultiPolygon': 6}` | 0 |
| `lka_admin2.geojson` | 25 | `{'Polygon': 16, 'MultiPolygon': 9}` | 0 |
| `lka_admin3.geojson` | 339 | `{'Polygon': 295, 'MultiPolygon': 44}` | 0 |
| `lka_admin4.geojson` | 14,043 | `{'Polygon': 13798, 'MultiPolygon': 245}` | 0 |
| `lka_adminlines.geojson` | 13,312 | `{'LineString': 13312}` | 0 |
| `lka_adminpoints.geojson` | 14,417 | `{'Point': 14417}` | 0 |

## 3. Kalu Ganga Regional Subsets & DesInventar DSD Crosswalk
- **AOI Bounding-Box (`79.90–80.70°E, 6.40–6.95°N`) Intersecting Districts (ADM2):** `['Colombo', 'Gampaha', 'Kalutara', 'Kandy', 'Nuwara Eliya', 'Galle', 'Hambantota', 'Ratnapura', 'Kegalle']`
- **Ratnapura & Kalutara ADM4 Grama Niladhari Divisions (GNDs) Extracted:** `1,337` features
- **DesInventar -> Official ADM3 Crosswalk:** `27` matched, `6` unmatched (`[{'district': 'Ratnapura', 'desinventar_division': 'Kahawatta', 'events': 59}, {'district': 'Ratnapura', 'desinventar_division': 'Opanayaka', 'events': 73}, {'district': 'Ratnapura', 'desinventar_division': 'MISSING', 'events': 17}, {'district': 'Kalutara', 'desinventar_division': 'Walallavita', 'events': 45}, {'district': 'Kalutara', 'desinventar_division': 'Mathugama', 'events': 46}, {'district': 'Kalutara', 'desinventar_division': 'MISSING', 'events': 11}]`)

### Ratnapura & Kalutara Official ADM3 DSD Polygons (`EPSG:32644` Areas)
| District | DSD Name | P-Code | UTM 44N Area (km^2) | Intersects AOI BBox |
|---|---|---|---:|---|
| Kalutara | Agalawatta | `LK1333` | 92.184 | True |
| Kalutara | Bandaragama | `LK1306` | 57.048 | True |
| Kalutara | Beruwala | `LK1324` | 73.48 | True |
| Kalutara | Bulathsinhala | `LK1312` | 210.908 | True |
| Kalutara | Dodangoda | `LK1327` | 109.793 | True |
| Kalutara | Horana | `LK1309` | 111.301 | True |
| Kalutara | Ingiriya | `LK1310` | 94.64 | True |
| Kalutara | Kalutara | `LK1321` | 75.529 | True |
| Kalutara | Madurawala | `LK1315` | 62.159 | True |
| Kalutara | Matugama | `LK1330` | 138.805 | True |
| Kalutara | Millaniya | `LK1318` | 79.376 | True |
| Kalutara | Palindanuwara | `LK1336` | 283.935 | True |
| Kalutara | Panadura | `LK1303` | 45.379 | True |
| Kalutara | Walallawita | `LK1339` | 211.521 | True |
| Ratnapura | Ayagama | `LK9130` | 163.249 | True |
| Ratnapura | Balangoda | `LK9118` | 183.309 | True |
| Ratnapura | Eheliyagoda | `LK9103` | 140.884 | True |
| Ratnapura | Elapatha | `LK9127` | 85.549 | True |
| Ratnapura | Embilipitiya | `LK9148` | 388.51 | True |
| Ratnapura | Godakawela | `LK9142` | 152.005 | True |
| Ratnapura | Imbulpe | `LK9115` | 254.812 | True |
| Ratnapura | Kahawattha | `LK9139` | 104.172 | True |
| Ratnapura | Kalawana | `LK9133` | 382.128 | True |
| Ratnapura | Kalthota | `LK9154` | 97.558 | False |
| Ratnapura | Kiriella | `LK9109` | 79.375 | True |
| Ratnapura | Kolonna | `LK9151` | 177.709 | True |
| Ratnapura | Kuruvita | `LK9106` | 170.901 | True |
| Ratnapura | Nivithigala | `LK9136` | 153.347 | True |
| Ratnapura | Opanayake | `LK9121` | 79.228 | True |
| Ratnapura | Pelmadulla | `LK9124` | 146.572 | True |
| Ratnapura | Ratnapura | `LK9112` | 327.498 | True |
| Ratnapura | Weligepola | `LK9145` | 197.861 | True |

## 4. Known Caveats Documented by Publisher
`Numerous administrative level 4 features appear to have feature name discrepancies.  The "Admin4_EN_SI_Conflicts.xlsx" table lists the 530 features (from the 14,043 total) that belong to sets with identical English names (admin4Name_en) for which there are multiple Sinhalese name (admin4Name_si) variants.  It is presumed that at least one of the variants is wrong.

65 administrative level 4 features have unknown English names.`
