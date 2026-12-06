# ClimateGuard AI: National SoilGrids & ESA WorldCover Integrity Audit

**Generated at:** 2026-12-05T23:00+05:30  
**Mode:** Strictly Read-Only Audit  
**Audit Manifest:** [`data/manifests/national-soilgrids-worldcover-integrity-audit.json`](../../data/manifests/national-soilgrids-worldcover-integrity-audit.json)

## 1. Passed Checks

- **`soilgrids_count_match`:** Verified `32` raw GeoTIFFs in `data/raw/soilgrids_national/` match `32` processed GeoTIFFs in `data/processed/national/soil/`, `32` rows in `sri_lanka_soilgrids_summary.csv`, `32` entries in `national-soilgrids-manifest.json`, and `32` in `national-soilgrids-worldcover-manifest.json`.
- **`soilgrids_all_32_passed`:** Every one of the `32` SoilGrids raw/processed pairs passed independent verification:
  - Dimensions `[1800, 1111]`, CRS `EPSG:4326`, dtype `int16`, origin `(79.45, 9.90)`, resolution `(0.00225, 0.00225)`.
  - Outside-ADM0 pixels are `100%` NoData (`-32768` for `mean`/`Q0.05`/`Q0.5`/`Q0.95`; `32767` for `uncertainty`).
  - Inside-ADM0 pixels are `100%` bit-identical to the raw WCS GeoTIFFs.
  - All valid pixel values fall within physical bounds (`0–1000 g/kg`).
- **`soilgrids_coverage_reproduced_94_484`:** Independently rasterized `lka_admin0.geojson` onto the `(1800, 1111)` grid (`1,075,265` land pixels) and reproduced **`1,015,955` valid land pixels (`94.484%`)** on every single one of the `32` layers, matching `sri_lanka_soilgrids_summary.csv` exactly.
- **`worldcover_n06e078_size_match`:** Verified `ESA_WorldCover_10m_2021_v200_N06E078_Map.tif` (`34,407,738` bytes, `36000 x 36000`, `uint8`, `EPSG:4326`) decodes valid WorldCover classification codes (e.g. `[10, 30]` in Kalu Ganga sample window).
- **`worldcover_n03e078_part_size_match` & HTTP Range Resumability:** Verified `ESA_WorldCover_10m_2021_v200_N03E078_Map.tif.part` (`208,468` bytes) has a valid TIFF header (`II*\x00`) and confirmed HTTP `206 Partial Content` (`bytes 208468-208483/2233905`) on `esa-worldcover.s3.eu-central-1.amazonaws.com` — confirming the partial file is cleanly resumable.
- **`worldcover_not_processed_consistent` & `soilgrids_registry_status_consistent`:** Verified that `national-soilgrids-manifest.json`, `national-soilgrids-worldcover-manifest.json`, `national-dataset-acquisition-registry.json`, and `sri_lanka_soilgrids_summary.csv` are mutually consistent.

## 2. Failed Checks

- **None (`0` failed integrity checks).**

## 3. Unresolved Limitations

1. **Incomplete SoilGrids Coverage (`118/150` layers missing):** Only `32` layers (`clay` and partial `sand`) are acquired; `silt`, `soc`, `bdod`, `phh2o`, and remaining `clay`/`sand` layers are deferred due to `~2.2 KB/s` throughput on `maps.isric.org`.
2. **Incomplete WorldCover Coverage (`3/4` tiles missing):** `N03E078` (`2,233,905` B, `208,468` B partial), `N06E081` (`19,310,758` B), and `N09E078` (`92,254,923` B) remain unacquired due to `~6.9 KB/s` S3 throughput; no national mosaic exists.
3. **SoilGrids Native NoData Mask (`5.516%`):** SoilGrids is a 250 m global ML prediction (not local lab soil samples) and natively masks urban areas, inland water bodies, and bare rock as NoData (`59,310` of `1,075,265` Sri Lanka land pixels).
4. **Benign `tifffile` GDAL_NODATA Warning:** `tifffile` logs a `ValueError` warning when parsing `GDAL_NODATA=65535` (raw WCS uncertainty) or `32767` in `int16`, though array values and `info['nodata']` are preserved accurately.
