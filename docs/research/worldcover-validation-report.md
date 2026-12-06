# ESA WorldCover 2021 v200 Validation Report (Dataset D)

## 1. Acquisition & Integrity
- **Raw Tile Preserved:** [`ESA_WorldCover_10m_2021_v200_N06E078_Map.tif`](file:///d:/ClimateGuard%20AI/data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N06E078_Map.tif) (`34,407,738` bytes, `sha256=a2de57f330a5a2e36014a3d0e86e8538f3b014d6ed8d7070165a2288a8e4b899`)
- **CRS & Resolution:** `EPSG:4326` (WGS 84), `1/12000°` (~9.2 m E-W × 9.2 m N-S at 6.7°N), `uint8`, compression `ADOBE_DEFLATE`
- **Raw Dimensions:** `[36000, 36000]` covering `[78.0, 6.0, 81.0, 9.0]`
- **AOI Clipped Output:** [`worldcover_2021_v200_kalu_ganga_aoi_epsg4326.tif`](file:///d:/ClimateGuard%20AI/data/processed/worldcover_2021/worldcover_2021_v200_kalu_ganga_aoi_epsg4326.tif), dimensions `[6600, 9600]`, bounds `[79.9, 6.4, 80.7, 6.95]`
- **NoData Pixels in AOI:** `0` (0.0% — ocean/western coastal margin inside `79.90E..80.70E`)
- **Unexpected Class Codes:** `[]` (zero unexpected values)

## 2. Kalu Ganga AOI Land Cover Class Distribution
| Code | Land Cover Class | Pixel Count | % of Valid AOI | Approx Area (km^2) |
|---|---|---:|---:|---:|
| `10` | Tree cover | 55,015,093 | 86.829% | 4,671.269 |
| `80` | Permanent water bodies | 3,141,593 | 4.958% | 266.749 |
| `30` | Grassland | 2,212,649 | 3.492% | 187.874 |
| `50` | Built-up | 1,674,025 | 2.642% | 142.14 |
| `40` | Cropland | 1,133,819 | 1.789% | 96.271 |
| `90` | Herbaceous wetland | 80,133 | 0.126% | 6.804 |
| `20` | Shrubland | 65,626 | 0.104% | 5.572 |
| `60` | Bare / sparse vegetation | 37,062 | 0.058% | 3.147 |

## 3. Scientific Constraints
- **Static Epoch:** Represents 2021 only; post-2021 clearing/urbanization is not captured.
- **Agroforestry Conflation:** Class `10` (Tree cover) groups tropical wet rainforest together with rubber plantations, coconut, and home gardens, requiring local validation for landslide root-cohesion parameterization.
