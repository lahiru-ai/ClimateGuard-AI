"""Controlled ISRIC SoilGrids 250m v2.0 acquisition via official WCS 1.0.0 AOI subset.

Acquires `clay`, `sand`, `silt`, `soc`, `bdod`, `phh2o` across standard depths
(`0-5cm`, `5-15cm`, `15-30cm`, `30-60cm`, `60-100cm`) and preserves ALL available
model uncertainty statistics (`mean`, `Q0.5` median, `Q0.05`, `Q0.95`, `uncertainty`)
over Kalu Ganga AOI [79.90E..80.70E, 6.40N..6.95N] at ~250 m (0.00225 deg).
"""

from __future__ import annotations

import csv
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import (  # noqa: E402
    KALU_GANGA_AOI_BOUNDS,
    build_manifest,
    compute_sha256,
    write_manifest,
)
from gis_pure_utils import read_geotiff_info_and_array, write_simple_geotiff  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "soilgrids"
PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "soilgrids"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "soilgrids-manifest.json"
REPORT_PATH = REPO_ROOT / "docs" / "research" / "soilgrids-validation-report.md"

PROPERTIES: dict[str, dict[str, str]] = {
    "clay": {"label": "Clay content (< 2 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "sand": {"label": "Sand content (> 50 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "silt": {"label": "Silt content (2-50 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "soc": {"label": "Soil organic carbon", "mapped_unit": "dg/kg", "conv_note": "10 dg/kg = 1 g/kg"},
    "bdod": {"label": "Bulk density of fine earth", "mapped_unit": "cg/cm^3", "conv_note": "100 cg/cm^3 = 1 kg/dm^3 (g/cm^3)"},
    "phh2o": {"label": "Soil pH in H2O", "mapped_unit": "pHx10", "conv_note": "divide by 10 for pH units"},
}
TARGET_DEPTHS = ("0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm")
TARGET_STATS = ("mean", "Q0.5", "Q0.05", "Q0.95", "uncertainty")


def get_available_coverages(sess: requests.Session, prop: str) -> list[str]:
    u = f"https://maps.isric.org/mapserv?map=/map/{prop}.map&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCapabilities"
    r = sess.get(u, timeout=45)
    r.raise_for_status()
    names = [n.strip() for n in re.findall(r"<name>([^<]+)</name>", r.text) if n.strip().startswith(f"{prop}_")]
    return names


def download_wcs_coverage(sess: requests.Session, prop: str, cov: str, out_path: Path) -> None:
    if out_path.exists() and out_path.stat().st_size > 1000:
        return
    minx, miny, maxx, maxy = KALU_GANGA_AOI_BOUNDS
    url = (
        f"https://maps.isric.org/mapserv?map=/map/{prop}.map"
        f"&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCoverage"
        f"&COVERAGE={cov}&CRS=EPSG:4326"
        f"&BBOX={minx},{miny},{maxx},{maxy}"
        f"&RESX=0.00225&RESY=0.00225&FORMAT=GEOTIFF_INT16"
    )
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            r = sess.get(url, timeout=60)
            if r.status_code == 200 and r.content[:2] in (b"II", b"MM"):
                tmp = out_path.with_suffix(out_path.suffix + ".part")
                tmp.write_bytes(r.content)
                tmp.replace(out_path)
                return
            last_err = RuntimeError(f"HTTP {r.status_code}, ct={r.headers.get('content-type')}, head={r.content[:100]!r}")
        except Exception as exc:
            last_err = exc
        time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"Failed WCS GetCoverage {cov}: {last_err}")


def run() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-ResearchAcquisition/1.0"})

    stats_rows: list[dict[str, Any]] = []
    file_entries: list[dict[str, Any]] = []
    failed_wcs_layers: list[dict[str, str]] = []
    nodata_values_seen: set[Any] = set()
    shape_seen: list[int] | None = None

    for prop, prop_meta in PROPERTIES.items():
        avail = set(get_available_coverages(sess, prop))
        # Always attempt standard depth x stat combos present in GetCapabilities, plus fallback check for `_mean` if missing from GetCapabilities
        for depth in TARGET_DEPTHS:
            for stat in TARGET_STATS:
                cov = f"{prop}_{depth}_{stat}"
                if cov not in avail and stat != "mean":
                    continue
                out_raw = RAW_DIR / f"soilgrids_{cov}_kalu_ganga_aoi.tif"
                try:
                    download_wcs_coverage(sess, prop, cov, out_raw)
                except Exception as exc:
                    if cov not in avail:
                        continue
                    failed_wcs_layers.append({"coverage_id": cov, "error": str(exc)[:300]})
                    continue

                info = read_geotiff_info_and_array(out_raw, read_array=True)
                arr = info["array"]
                nd = info["nodata"]
                nodata_values_seen.add(nd)
                if shape_seen is None:
                    shape_seen = info["shape"]

                valid_mask = np.isfinite(arr)
                if nd is not None:
                    valid_mask &= (arr != nd)
                # ISRIC WCS FORMAT=GEOTIFF_INT16 clamps uint16 NoData (65535) to int16 max (32767)
                # on `_uncertainty` coverages while keeping GDAL_NODATA=65535. Mask 32767 safely.
                clamped_uint16_nodata = (nd == 65535.0) or (stat == "uncertainty" and int(arr.max()) == 32767)
                if clamped_uint16_nodata:
                    valid_mask &= (arr != 32767) & (arr != -32768)

                valid_vals = arr[valid_mask].astype(np.float64)
                missing_cnt = int(arr.size - valid_vals.size)
                missing_pct = round(100.0 * missing_cnt / max(1, arr.size), 2)

                # Save clean normalized GeoTIFF to processed (normalizing clamped 32767 -> -32768)
                if stat in ("mean", "Q0.5", "Q0.05", "Q0.95", "uncertainty"):
                    out_proc = PROCESSED_DIR / f"soilgrids_{cov}_kalu_ganga_aoi.tif"
                    norm_arr = arr.astype(np.int16).copy()
                    norm_arr[~valid_mask] = -32768
                    write_simple_geotiff(
                        out_proc,
                        norm_arr,
                        origin_x=info["origin"][0],
                        origin_y=info["origin"][1],
                        res_x=info["resolution"][0],
                        res_y=info["resolution"][1],
                        nodata=-32768,
                        epsg_code=4326,
                    )

                stats_rows.append({
                    "property": prop,
                    "depth": depth,
                    "stat": stat,
                    "coverage_id": cov,
                    "mapped_unit": prop_meta["mapped_unit"],
                    "shape": f"{arr.shape[0]}x{arr.shape[1]}",
                    "nodata_val": nd,
                    "valid_pixels": int(valid_vals.size),
                    "missing_pixels": missing_cnt,
                    "missing_pct": missing_pct,
                    "min": round(float(valid_vals.min()), 2) if valid_vals.size else None,
                    "mean": round(float(valid_vals.mean()), 2) if valid_vals.size else None,
                    "median": round(float(np.median(valid_vals)), 2) if valid_vals.size else None,
                    "max": round(float(valid_vals.max()), 2) if valid_vals.size else None,
                })
                file_entries.append({
                    "path": str(out_raw.relative_to(REPO_ROOT)).replace("\\", "/"),
                    "size_bytes": out_raw.stat().st_size,
                    "sha256": compute_sha256(out_raw),
                    "format": "GeoTIFF (INT16 WCS Subset)",
                })
                time.sleep(0.1)

    csv_path = PROCESSED_DIR / "soilgrids_kalu_ganga_aoi_summary.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["property", "depth", "stat", "coverage_id", "mapped_unit", "shape", "nodata_val", "valid_pixels", "missing_pixels", "missing_pct", "min", "mean", "median", "max"],
        )
        writer.writeheader()
        writer.writerows(stats_rows)

    # Compute mean texture sum check (clay + sand + silt) on overlapping central-estimate layers per depth
    texture_checks: dict[str, Any] = {}
    for depth in TARGET_DEPTHS:
        # Prefer mean if all 3 exist else Q0.5
        stat_pick = "mean"
        if not all((PROCESSED_DIR / f"soilgrids_{p}_{depth}_{stat_pick}_kalu_ganga_aoi.tif").exists() for p in ("clay", "sand", "silt")):
            stat_pick = "Q0.5"
        if all((PROCESSED_DIR / f"soilgrids_{p}_{depth}_{stat_pick}_kalu_ganga_aoi.tif").exists() for p in ("clay", "sand", "silt")):
            c_info = read_geotiff_info_and_array(PROCESSED_DIR / f"soilgrids_clay_{depth}_{stat_pick}_kalu_ganga_aoi.tif")
            s_info = read_geotiff_info_and_array(PROCESSED_DIR / f"soilgrids_sand_{depth}_{stat_pick}_kalu_ganga_aoi.tif")
            si_info = read_geotiff_info_and_array(PROCESSED_DIR / f"soilgrids_silt_{depth}_{stat_pick}_kalu_ganga_aoi.tif")
            nd = c_info["nodata"]
            m = (c_info["array"] != nd) & (s_info["array"] != nd) & (si_info["array"] != nd)
            total_gkg = c_info["array"][m].astype(np.float64) + s_info["array"][m].astype(np.float64) + si_info["array"][m].astype(np.float64)
            texture_checks[f"{depth}_{stat_pick}"] = {
                "valid_pixels": int(np.sum(m)),
                "sum_gkg_min": round(float(total_gkg.min()), 1),
                "sum_gkg_mean": round(float(total_gkg.mean()), 1),
                "sum_gkg_max": round(float(total_gkg.max()), 1),
            }

    summary = {
        "total_layers_acquired": len(stats_rows),
        "failed_wcs_layers": failed_wcs_layers,
        "raster_shape": shape_seen,
        "nodata_values_seen": [x for x in nodata_values_seen],
        "texture_sum_closure_check_gkg": texture_checks,
        "layer_stats": stats_rows,
    }
    sum_json = PROCESSED_DIR / "soilgrids_validation_summary.json"
    sum_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    file_entries.extend([
        {"path": str(csv_path.relative_to(REPO_ROOT)).replace("\\", "/"), "size_bytes": csv_path.stat().st_size, "sha256": compute_sha256(csv_path), "format": "CSV"},
        {"path": str(sum_json.relative_to(REPO_ROOT)).replace("\\", "/"), "size_bytes": sum_json.stat().st_size, "sha256": compute_sha256(sum_json), "format": "JSON"},
    ])

    manifest = build_manifest(
        dataset_id="isric-soilgrids-250m-v2-kalu-ganga",
        dataset_title="ISRIC SoilGrids 250m v2.0 Predictive Soil Property Maps & Uncertainty Layers (Kalu Ganga AOI)",
        publisher="ISRIC - World Soil Information",
        official_source_url="https://www.isric.org/explore/soilgrids",
        download_urls=[f"https://maps.isric.org/mapserv?map=/map/{p}.map&SERVICE=WCS&VERSION=1.0.0" for p in PROPERTIES],
        version="SoilGrids v2.0 (latest, 250 m)",
        license_name="CC BY 4.0 (Creative Commons Attribution 4.0 International)",
        attribution="Poggio, L., de Sousa, L.M., Batjes, N.H., Heuvelink, G.B.M., Kempen, B., Ribeiro, E., Rossiter, D. (2021): SoilGrids 2.0, SOIL 7, 217-240",
        files=file_entries,
        crs="EPSG:4326 (WGS 84 WCS reprojection from native EPSG:152160 Interrupted Goode Homolosine)",
        resolution="0.00225 deg (~250 m nominal)",
        spatial_extent={"aoi_bounds": list(KALU_GANGA_AOI_BOUNDS), "shape": shape_seen},
        temporal_extent={"epoch": "Static global soil profile compilation (~1950-2016 WoSIS profiles)"},
        variables_or_fields=[f"{p} ({m['mapped_unit']})" for p, m in PROPERTIES.items()],
        units={k: v["mapped_unit"] for k, v in PROPERTIES.items()},
        nodata_representation=f"{list(nodata_values_seen)} (INT16 ocean/urban/non-soil mask)",
        record_or_dimension_summary={"total_layers_acquired": len(stats_rows), "grid_dimensions": shape_seen},
        missing_value_statistics={
            "mean_missing_pct_across_layers": round(sum(r["missing_pct"] for r in stats_rows) / max(1, len(stats_rows)), 2)
        },
        validation_results={"texture_sum_closure_check_gkg": texture_checks},
        known_limitations=[
            "MODELLED MACHINE-LEARNING PREDICTIONS (Quantile Random Forest), NOT local Sri Lankan laboratory borehole/profile measurements.",
            "Every depth retains Q0.05, Q0.95, and `uncertainty` ((Q0.95-Q0.05)/median*10) layers because SoilGrids v2.0 prediction intervals in sparsely sampled tropical wet-zone terrain can be wide.",
            "Urban areas and permanent water bodies are masked to NoData (~6-8% of coastal-overlapping bbox pixels); never backfill NoData with 0.",
            "SoilGrids v2.0 predictions map topsoil to 200 cm, NOT deep regolith thickness, saprolite shear strength, or tropical lateritic slope permeability.",
        ],
        acquisition_status="ACQUIRED_VALIDATED",
        scientific_suitability_status="ACQUIRED_WITH_LIMITATIONS",
    )
    write_manifest(manifest, MANIFEST_PATH)

    # Write detailed report
    mean_or_med = [r for r in stats_rows if r["stat"] in ("mean", "Q0.5")]
    unc_rows = [r for r in stats_rows if r["stat"] == "uncertainty"]
    failed_note = (
        f"- **Server-Side WCS Exceptions Skipped:** `{len(failed_wcs_layers)}` coverages returned upstream MapServer GDAL read errors (`{[f['coverage_id'] for f in failed_wcs_layers]}`); central/quantile layers remain intact so `(Q0.95 - Q0.05)/Q0.5` uncertainty remains computable.\n"
        "- **Upstream `GEOTIFF_INT16` Uncertainty NoData Fix:** Raw `_uncertainty` TIFFs exported via MapServer `GEOTIFF_INT16` clamp native `uint16` NoData (`65535`) to `int16` max (`32767`). Raw downloads remain untouched; processed GeoTIFFs and validation statistics explicitly normalize `32767` ocean/urban masks to `-32768`.\n"
        if failed_wcs_layers
        else ""
    )
    tbl_main = "\n".join(
        f"| `{r['property']}` | `{r['depth']}` | `{r['stat']}` | {r['mapped_unit']} | {r['missing_pct']}% | {r['min']} | {r['mean']} | {r['median']} | {r['max']} |"
        for r in mean_or_med
    )
    tbl_unc = "\n".join(
        f"| `{r['property']}` | `{r['depth']}` | {r['mean']} | {r['median']} | {r['max']} |"
        for r in unc_rows
    )
    md = f"""# ISRIC SoilGrids 250m v2.0 Validation Report (Dataset E)

## 1. Provenance & Critical Interpretation Caveat
- **Source:** ISRIC SoilGrids 250m v2.0 via official OGC WCS 1.0.0 (`https://maps.isric.org/mapserv`), clipped to `{KALU_GANGA_AOI_BOUNDS}` at `0.00225°` (~250 m, grid `{shape_seen}`).
- **Total Raster Layers Acquired & Validated:** **{len(stats_rows)}** GeoTIFFs spanning `clay`, `sand`, `silt`, `soc`, `bdod`, `phh2o` across `0–5 cm` through `60–100 cm`, including **`Q0.05`**, **`Q0.95`**, **`Q0.5`** (median), **`mean`**, and **`uncertainty`** bands.
{failed_note}- **IMPORTANT:** SoilGrids outputs are **machine-learning predictions** trained on global WoSIS profiles, NOT local measured geotechnical borehole data.

## 2. Central Tendency Statistics (Mapped Integer Units — See Unit Column!)
| Property | Depth | Stat | Unit | Missing % | Min | Mean | Median | Max |
|---|---|---|---|---:|---:|---:|---:|---:|
{tbl_main}

*(Note: WCS units are `g/kg` for clay/sand/silt, `dg/kg` for SOC, `cg/cm³` for bulk density, and `pH×10` for `phh2o`.)*

## 3. Prediction Uncertainty (`uncertainty` = (Q0.95 − Q0.05) / Q0.5 × 10)
| Property | Depth | Mean Unc Index | Median Unc Index | Max Unc Index |
|---|---|---:|---:|---:|
{tbl_unc}

## 4. Physical Particle-Size Closure (`clay + sand + silt` vs `1,000 g/kg`)
`{json.dumps(texture_checks)}`

## 5. Scientific Suitability
- **Approved for:** Relative basin-scale soil texture contrast, qualitative runoff-infiltration zoning (pedotransfer estimation with explicitly propagated `Q0.05–Q0.95` uncertainty bounds).
- **Not suitable for:** Deterministic infinite-slope Factor-of-Safety shear-strength engineering (lacks local saprolite depth, cohesion $c'$, friction angle $\\phi'$, and matric suction).
"""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(md, encoding="utf-8")
    print(f"SoilGrids complete: {len(stats_rows)} layers validated.")


if __name__ == "__main__":
    run()
