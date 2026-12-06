# ClimateGuard AI: ASCII DEM Loader Memory Optimization

**Project Root:** `D:\ClimateGuard AI`  
**Date:** 2026-12-05  
**Target Module:** `backend/src/gis/spatial_processor.py` (`SpatialTerrainProcessor._load_ascii_grid`)

---

## 1. Implementation Summary

Replaced the full-file string list and nested Python `list[list[float]]` parser in `_load_ascii_grid()` (`backend/src/gis/spatial_processor.py:178–265`) with a **streaming, preallocated NumPy parser**:

1. **Streaming Header Parsing:** Reads header lines (`ncols`, `nrows`, `xllcorner`/`xllcenter`, `yllcorner`/`yllcenter`, `cellsize`, `nodata_value`) iteratively without loading the full file into memory, and validates presence of `ncols`, `nrows`, `cellsize`, `xll*`, `yll*`, positive dimensions, and at least one raster data row.
2. **Preallocated `float32` Buffer & `np.fromstring`:** Preallocates `arr = np.empty((nrows, ncols), dtype=np.float32)` and parses each non-empty row directly into `arr[row_idx, :]` using `np.fromstring(row_text, dtype=np.float32, sep=" ")`.
3. **Strict Row & Shape Validation:** Rejects truncated rows, extra columns, extra rows, missing rows, and non-numeric tokens with `ValueError`.
4. **In-Place NoData Masking:** Applies `arr[arr == np.float32(nodata)] = np.nan` directly in-place, preserving `dtype=float32` without allocating a second full-size float array.

---

## 2. Numerical, Metadata & Error Equivalence

Tested against captured baseline outputs on `data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc` (`1,980 × 2,880`, `5,700,420` valid pixels, `1,980` NoData pixels) and synthetic edge cases:

| Check | Result |
|---|---|
| **NoData Mask Equality (`np.isnan`)** | `True` (identical across all 5,702,400 pixels) |
| **Maximum Absolute Difference** | **`0.0`** |
| **Mean Absolute Difference** | **`0.0`** |
| **Differing Valid Cells** | **`0 / 5,700,420`** |
| **Output Shape & `dtype`** | `(1980, 2880)`, `float32` (identical) |
| **Header Metadata (`RasterMetadata`)** | 100% identical (`EPSG:4326`, `cell_size=0.0002777777777777778`, `origin_x=79.9`, `origin_y=6.95`, `nodata=-9999.0`, `is_synthetic=False`) |
| **Small Valid Grid (Negative + NoData)** | `[[-5.5, nan, 12.25], [0.0, 100.5, -1.25]]`, `float32` (identical) |
| **Malformed Cases (`too_few_lines`, `missing_header`, `truncated_row`, `extra_value`, `missing_row`, `non_numeric`)** | All 6 raised `ValueError` |

---

## 3. Benchmark Results (`kalu_ganga_copernicus_glo30_clipped.asc`)

| Metric | Baseline (`list[list[float]]`) | Optimized (Streaming `np.fromstring`) | Change |
|---|---:|---:|---:|
| **Execution Time** | `11.477 s` | **`0.906 s`** | **12.7× faster** |
| **`tracemalloc` Peak Memory** | `264.42 MiB` | **`27.41 MiB`** | **-237.01 MiB (-89.6%)** |
| **Final Memory** | `21.76 MiB` | **`21.75 MiB`** | Output array only |

---

## 4. Regression Tests

- Added `test_ascii_grid_loader_streaming_validation_and_edge_cases` in `backend/tests/test_spatial_processor.py` covering negative elevations, NoData masking, `float32` output, 6 malformed file cases, and `np.fromstring` usage.
- Full backend test suite (`python -m pytest`): **139 passed**, 0 failed, 0 skipped (`127` in `tests --ignore=tests/test_assistant.py` + `12` in `tests/test_assistant.py` with `OLLAMA_TIMEOUT_SECONDS=2`).

---

## 5. Limitations

- Assumes each ESRI ASCII Grid row is stored on one newline-delimited line (matching all standard and project-generated `.asc` files). Multi-line wrapped rows per raster row are not supported by line-by-line `np.fromstring`.
- Docker image memory for the combined pipeline (`_load_ascii_grid` + `calculate_flow_accumulation`) has not yet been re-measured in a rebuilt container (Docker configuration was not modified in this task).
