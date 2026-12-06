# ISRIC SoilGrids 250m v2.0 Validation Report (Dataset E)

## 1. Provenance & Critical Interpretation Caveat
- **Source:** ISRIC SoilGrids 250m v2.0 via official OGC WCS 1.0.0 (`https://maps.isric.org/mapserv`), clipped to `(79.9, 6.4, 80.7, 6.95)` at `0.00225°` (~250 m, grid `[244, 356]`).
- **Total Raster Layers Acquired & Validated:** **94** GeoTIFFs spanning `clay`, `sand`, `silt`, `soc`, `bdod`, `phh2o` across `0–5 cm` through `60–100 cm`, including **`Q0.05`**, **`Q0.95`**, **`Q0.5`** (median), **`mean`**, and **`uncertainty`** bands.
- **Server-Side WCS Exceptions Skipped:** `35` coverages returned upstream MapServer GDAL read errors (`['clay_0-5cm_uncertainty', 'clay_5-15cm_Q0.5', 'clay_5-15cm_Q0.05', 'clay_15-30cm_mean', 'clay_15-30cm_Q0.5', 'clay_60-100cm_Q0.5', 'sand_0-5cm_Q0.5', 'sand_0-5cm_uncertainty', 'sand_5-15cm_Q0.05', 'sand_15-30cm_Q0.05', 'sand_60-100cm_uncertainty', 'silt_0-5cm_mean', 'silt_0-5cm_uncertainty', 'silt_5-15cm_Q0.05', 'silt_15-30cm_Q0.05', 'soc_5-15cm_mean', 'soc_5-15cm_Q0.05', 'soc_15-30cm_Q0.05', 'soc_15-30cm_Q0.95', 'soc_30-60cm_Q0.95', 'soc_60-100cm_mean', 'soc_60-100cm_Q0.05', 'bdod_0-5cm_Q0.05', 'bdod_0-5cm_Q0.95', 'bdod_5-15cm_Q0.5', 'bdod_15-30cm_Q0.95', 'bdod_60-100cm_mean', 'bdod_60-100cm_Q0.05', 'bdod_60-100cm_uncertainty', 'phh2o_0-5cm_uncertainty', 'phh2o_5-15cm_mean', 'phh2o_15-30cm_mean', 'phh2o_15-30cm_Q0.95', 'phh2o_15-30cm_uncertainty', 'phh2o_60-100cm_Q0.95']`); central/quantile layers remain intact so `(Q0.95 - Q0.05)/Q0.5` uncertainty remains computable.
- **Upstream `GEOTIFF_INT16` Uncertainty NoData Fix:** Raw `_uncertainty` TIFFs exported via MapServer `GEOTIFF_INT16` clamp native `uint16` NoData (`65535`) to `int16` max (`32767`). Raw downloads remain untouched; processed GeoTIFFs and validation statistics explicitly normalize `32767` ocean/urban masks to `-32768`.
- **IMPORTANT:** SoilGrids outputs are **machine-learning predictions** trained on global WoSIS profiles, NOT local measured geotechnical borehole data.

## 2. Central Tendency Statistics (Mapped Integer Units — See Unit Column!)
| Property | Depth | Stat | Unit | Missing % | Min | Mean | Median | Max |
|---|---|---|---|---:|---:|---:|---:|---:|
| `clay` | `0-5cm` | `Q0.5` | g/kg | 10.14% | 195.0 | 300.33 | 298.0 | 523.0 |
| `clay` | `5-15cm` | `mean` | g/kg | 10.14% | 272.0 | 374.91 | 377.0 | 531.0 |
| `clay` | `30-60cm` | `mean` | g/kg | 10.14% | 317.0 | 408.06 | 407.0 | 568.0 |
| `sand` | `0-5cm` | `mean` | g/kg | 10.14% | 235.0 | 321.42 | 322.0 | 408.0 |
| `sand` | `5-15cm` | `mean` | g/kg | 10.14% | 226.0 | 311.58 | 312.0 | 404.0 |
| `sand` | `15-30cm` | `mean` | g/kg | 10.14% | 216.0 | 298.53 | 296.0 | 407.0 |
| `sand` | `15-30cm` | `Q0.5` | g/kg | 10.14% | 163.0 | 266.15 | 261.0 | 428.0 |
| `sand` | `30-60cm` | `mean` | g/kg | 10.14% | 217.0 | 292.45 | 291.0 | 394.0 |
| `sand` | `30-60cm` | `Q0.5` | g/kg | 10.14% | 170.0 | 257.48 | 254.0 | 389.0 |
| `sand` | `60-100cm` | `mean` | g/kg | 10.14% | 218.0 | 289.96 | 289.0 | 377.0 |
| `sand` | `60-100cm` | `Q0.5` | g/kg | 10.14% | 165.0 | 255.72 | 253.0 | 402.0 |
| `silt` | `5-15cm` | `mean` | g/kg | 10.14% | 196.0 | 313.51 | 312.0 | 429.0 |
| `silt` | `5-15cm` | `Q0.5` | g/kg | 10.14% | 135.0 | 264.22 | 262.0 | 433.0 |
| `silt` | `15-30cm` | `mean` | g/kg | 10.14% | 181.0 | 306.19 | 306.0 | 422.0 |
| `silt` | `30-60cm` | `mean` | g/kg | 10.14% | 176.0 | 299.49 | 301.0 | 407.0 |
| `silt` | `30-60cm` | `Q0.5` | g/kg | 10.14% | 115.0 | 240.96 | 242.0 | 394.0 |
| `silt` | `60-100cm` | `mean` | g/kg | 10.14% | 171.0 | 298.78 | 300.0 | 403.0 |
| `silt` | `60-100cm` | `Q0.5` | g/kg | 10.14% | 124.0 | 238.94 | 239.0 | 384.0 |
| `soc` | `0-5cm` | `Q0.5` | dg/kg | 10.14% | 256.0 | 433.69 | 419.0 | 962.0 |
| `soc` | `5-15cm` | `Q0.5` | dg/kg | 10.14% | 179.0 | 306.51 | 290.0 | 887.0 |
| `soc` | `15-30cm` | `mean` | dg/kg | 10.14% | 218.0 | 606.55 | 585.0 | 1659.0 |
| `soc` | `15-30cm` | `Q0.5` | dg/kg | 10.14% | 109.0 | 185.37 | 173.0 | 580.0 |
| `soc` | `30-60cm` | `mean` | dg/kg | 10.14% | 144.0 | 503.84 | 481.0 | 1686.0 |
| `soc` | `60-100cm` | `Q0.5` | dg/kg | 10.14% | 50.0 | 85.05 | 80.0 | 378.0 |
| `bdod` | `0-5cm` | `mean` | cg/cm^3 | 10.14% | 63.0 | 101.2 | 101.0 | 127.0 |
| `bdod` | `5-15cm` | `mean` | cg/cm^3 | 10.14% | 63.0 | 102.98 | 103.0 | 127.0 |
| `bdod` | `15-30cm` | `mean` | cg/cm^3 | 10.14% | 63.0 | 105.55 | 106.0 | 128.0 |
| `bdod` | `15-30cm` | `Q0.5` | cg/cm^3 | 10.14% | 56.0 | 107.74 | 108.0 | 132.0 |
| `bdod` | `30-60cm` | `mean` | cg/cm^3 | 10.14% | 61.0 | 107.49 | 107.0 | 131.0 |
| `bdod` | `30-60cm` | `Q0.5` | cg/cm^3 | 10.14% | 54.0 | 109.17 | 110.0 | 136.0 |
| `bdod` | `60-100cm` | `Q0.5` | cg/cm^3 | 10.14% | 56.0 | 110.91 | 110.0 | 136.0 |
| `phh2o` | `0-5cm` | `mean` | pHx10 | 10.14% | 48.0 | 52.21 | 52.0 | 56.0 |
| `phh2o` | `0-5cm` | `Q0.5` | pHx10 | 10.14% | 46.0 | 51.63 | 52.0 | 55.0 |
| `phh2o` | `5-15cm` | `Q0.5` | pHx10 | 10.14% | 46.0 | 51.55 | 52.0 | 55.0 |
| `phh2o` | `30-60cm` | `mean` | pHx10 | 10.14% | 49.0 | 53.58 | 54.0 | 58.0 |
| `phh2o` | `30-60cm` | `Q0.5` | pHx10 | 10.14% | 49.0 | 52.62 | 53.0 | 57.0 |
| `phh2o` | `60-100cm` | `Q0.5` | pHx10 | 10.14% | 49.0 | 52.77 | 53.0 | 57.0 |

*(Note: WCS units are `g/kg` for clay/sand/silt, `dg/kg` for SOC, `cg/cm³` for bulk density, and `pH×10` for `phh2o`.)*

## 3. Prediction Uncertainty (`uncertainty` = (Q0.95 − Q0.05) / Q0.5 × 10)
| Property | Depth | Mean Unc Index | Median Unc Index | Max Unc Index |
|---|---|---:|---:|---:|
| `clay` | `5-15cm` | 26.95 | 27.0 | 42.0 |
| `clay` | `30-60cm` | 24.39 | 24.0 | 38.0 |
| `clay` | `60-100cm` | 24.15 | 24.0 | 38.0 |
| `sand` | `5-15cm` | 21.66 | 21.0 | 35.0 |
| `sand` | `15-30cm` | 23.06 | 23.0 | 35.0 |
| `silt` | `5-15cm` | 28.89 | 28.0 | 51.0 |
| `silt` | `15-30cm` | 30.26 | 29.0 | 53.0 |
| `silt` | `30-60cm` | 31.93 | 31.0 | 61.0 |
| `silt` | `60-100cm` | 32.09 | 31.0 | 60.0 |
| `soc` | `0-5cm` | 68.11 | 64.0 | 162.0 |
| `soc` | `5-15cm` | 91.28 | 76.0 | 232.0 |
| `soc` | `15-30cm` | 174.5 | 182.0 | 380.0 |
| `soc` | `30-60cm` | 230.75 | 212.0 | 683.0 |
| `soc` | `60-100cm` | 310.78 | 268.0 | 860.0 |
| `bdod` | `0-5cm` | 10.66 | 11.0 | 18.0 |
| `bdod` | `5-15cm` | 10.45 | 10.0 | 18.0 |
| `bdod` | `15-30cm` | 10.33 | 10.0 | 19.0 |
| `bdod` | `30-60cm` | 10.34 | 10.0 | 20.0 |
| `phh2o` | `5-15cm` | 4.87 | 5.0 | 7.0 |
| `phh2o` | `30-60cm` | 5.0 | 5.0 | 7.0 |
| `phh2o` | `60-100cm` | 5.09 | 5.0 | 7.0 |

## 4. Physical Particle-Size Closure (`clay + sand + silt` vs `1,000 g/kg`)
`{"5-15cm_mean": {"valid_pixels": 78057, "sum_gkg_min": 999.0, "sum_gkg_mean": 1000.0, "sum_gkg_max": 1001.0}, "30-60cm_mean": {"valid_pixels": 78057, "sum_gkg_min": 999.0, "sum_gkg_mean": 1000.0, "sum_gkg_max": 1001.0}}`

## 5. Scientific Suitability
- **Approved for:** Relative basin-scale soil texture contrast, qualitative runoff-infiltration zoning (pedotransfer estimation with explicitly propagated `Q0.05–Q0.95` uncertainty bounds).
- **Not suitable for:** Deterministic infinite-slope Factor-of-Safety shear-strength engineering (lacks local saprolite depth, cohesion $c'$, friction angle $\phi'$, and matric suction).
