# National Risk Map Coverage Audit (Sri Lanka)

**Audit Date:** `2026-12-05` (`Asia/Colombo`, `+05:30`)  
**Registry:** [`geographic-coverage-registry.json`](file:///d:/ClimateGuard%20AI/data/manifests/geographic-coverage-registry.json)

---

## 1. National vs. Regional vs. Kalu Ganga Coverage

| Scope Category | Datasets Available Locally | What Can & Cannot Be Shown Nationally |
|---|---|---|
| **National (`all Sri Lanka`)** | `ADM0` National Boundary (`lka_admin0_simplified.geojson`), `ADM1` Provinces, `ADM2` 25 Districts (`lka_admin2_simplified.geojson`), `ADM3`/`ADM4` raw national archives, **Open-Meteo Live NWP** (`~9–11 km` on-demand). | Can display national/district boundaries and fetch point-level NWP weather estimates anywhere in Sri Lanka. **Cannot** display national DEM terrain, national river networks, or national flood/landslide risk maps. |
| **Regional (`2 of 25 Districts`)** | **DesInventar** (`1974–2019`, Ratnapura `1,650` & Kalutara `650` only). | Available for Ratnapura & Kalutara exploratory screening only; absent for the other 23 districts. |
| **Kalu Ganga Only (`79.90°E–80.70°E, 6.40°N–6.95°N`)** | **Copernicus DEM GLO-30** (`~30.8 m`), **HydroSHEDS** (`403` rivers, `9` L08 sub-basins, `candidate_unverified`), **CHIRPS v3.0** (`1981–2026-10`), **ESA WorldCover 2021** (`10 m`), **9 approximate reference points**. | Must remain **strictly bounded** to Kalu Ganga; never extrapolated to other basins or districts. |
| **Partially Acquired** | **ISRIC SoilGrids 250m** (`94/129` WCS layers, Kalu Ganga AOI only). | 35 upstream WCS layers failed; Kalu Ganga AOI only. |
| **Unavailable Nationally** | National `30 m` DEM, national river-basin boundaries (Mahaweli, Kelani, Nilwala, Gin, etc.), Dept. of Meteorology rain gauges, Dept. of Irrigation river gauges, NBRO landslide inventories/zonation, GSMB `1:100k` geology, DMC `2020–2026` events. | Explicitly flagged as `unavailable` in UI and API; never fabricated. |

---

## 2. Administrative vs. Watershed Boundary Distinction

- `ADM2` District polygons (`25` districts) and `ADM3` DSD polygons are **administrative boundaries** that frequently cross hydrological divides (e.g., `18` of `32` Ratnapura/Kalutara DSDs cross the candidate Kalu Ganga divide).
- District membership **never** implies watershed membership.
