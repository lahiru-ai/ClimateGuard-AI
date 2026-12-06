"""Phase 2E: National Sri Lanka ISRIC SoilGrids 250m v2.0 Acquisition & Validation.

Acquires national Sri Lanka coverage (79.45E-81.95E, 5.85N-9.90N) at ~250 m (0.00225 deg)
via ISRIC WCS 1.0.0 for `clay`, `sand`, `silt`, `soc`, `bdod`, `phh2o` across depths
`0-5cm`, `5-15cm`, `15-30cm`, `30-60cm`, `60-100cm` and stats `mean`, `Q0.5`, `Q0.05`, `Q0.95`, `uncertainty`.

Preserves original int16 values, units, NoData (-32768), and uncertainty layers.
Never interprets unavailable layers or NoData as zero.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import compute_sha256  # noqa: E402
from gis_pure_utils import read_geotiff_info_and_array, write_simple_geotiff  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "soilgrids_national"
PROC_DIR = REPO_ROOT / "data" / "processed" / "national" / "soil"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-soilgrids-manifest.json"
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"

LKA_BOUNDS = (79.45, 5.85, 81.95, 9.90)
RES_DEG = 0.00225
NODATA_INT16 = -32768

PROPERTIES: dict[str, dict[str, str]] = {
    "clay": {"label": "Clay content (< 2 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "sand": {"label": "Sand content (> 50 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "silt": {"label": "Silt content (2-50 um)", "mapped_unit": "g/kg", "conv_note": "10 g/kg = 1 %"},
    "soc": {"label": "Soil organic carbon", "mapped_unit": "dg/kg", "conv_note": "10 dg/kg = 1 g/kg"},
    "bdod": {"label": "Bulk density of fine earth", "mapped_unit": "cg/cm^3", "conv_note": "100 cg/cm^3 = 1 kg/dm^3"},
    "phh2o": {"label": "Soil pH in H2O", "mapped_unit": "pHx10", "conv_note": "divide by 10 for pH"},
}
TARGET_DEPTHS = ("0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm")
TARGET_STATS = ("mean", "Q0.5", "Q0.05", "Q0.95", "uncertainty")

_tls = threading.local()


def _sess() -> requests.Session:
    s = getattr(_tls, "s", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": "ClimateGuardAI-ResearchAcquisition/1.0"})
        _tls.s = s
    return s


def get_available_coverages(prop: str) -> set[str]:
    u = f"https://maps.isric.org/mapserv?map=/map/{prop}.map&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCapabilities"
    for attempt in range(3):
        try:
            r = _sess().get(u, timeout=60)
            r.raise_for_status()
            return {n.strip() for n in re.findall(r"<name>([^<]+)</name>", r.text) if n.strip().startswith(f"{prop}_")}
        except Exception as exc:
            print(f"[WARN] GetCapabilities {prop} attempt {attempt + 1} failed: {exc}", flush=True)
            time.sleep(2.0 * (attempt + 1))
    return set()


def download_layer(prop: str, depth: str, stat: str) -> dict[str, Any]:
    cov = f"{prop}_{depth}_{stat}"
    raw_path = RAW_DIR / f"soilgrids_{cov}_lka_raw.tif"
    minx, miny, maxx, maxy = LKA_BOUNDS
    url = (
        f"https://maps.isric.org/mapserv?map=/map/{prop}.map"
        f"&SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCoverage"
        f"&COVERAGE={cov}&CRS=EPSG:4326"
        f"&BBOX={minx},{miny},{maxx},{maxy}"
        f"&RESX={RES_DEG}&RESY={RES_DEG}&FORMAT=GEOTIFF_INT16"
    )
    if raw_path.exists() and raw_path.stat().st_size > 10000:
        return {"prop": prop, "depth": depth, "stat": stat, "cov": cov, "path": raw_path, "status": "OK"}

    last_err = ""
    for attempt in range(3):
        try:
            r = _sess().get(url, timeout=90)
            if r.status_code == 200 and r.content[:2] in (b"II", b"MM"):
                tmp = raw_path.with_suffix(".tif.part")
                tmp.write_bytes(r.content)
                tmp.replace(raw_path)
                return {"prop": prop, "depth": depth, "stat": stat, "cov": cov, "path": raw_path, "status": "OK"}
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(1.0 * (attempt + 1))
    return {"prop": prop, "depth": depth, "stat": stat, "cov": cov, "path": None, "status": "FAILED", "error": last_err}


def build_adm0_mask(width: int, height: int, ox: float, oy: float, rx: float, ry: float) -> np.ndarray:
    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(img)

    def to_px(pt: list[float]) -> tuple[float, float]:
        return ((pt[0] - ox) / rx, (oy - pt[1]) / ry)

    for feat in adm0.get("features", []):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        for poly in polys:
            if not poly:
                continue
            draw.polygon([to_px(p) for p in poly[0]], fill=1)
            for hole in poly[1:]:
                draw.polygon([to_px(p) for p in hole], fill=0)
    return np.asarray(img, dtype=bool)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROC_DIR.mkdir(parents=True, exist_ok=True)

    tasks: list[tuple[str, str, str]] = []
    for prop in PROPERTIES:
        avail = get_available_coverages(prop)
        for depth in TARGET_DEPTHS:
            for stat in TARGET_STATS:
                cov = f"{prop}_{depth}_{stat}"
                if not avail or cov in avail or stat == "mean":
                    tasks.append((prop, depth, stat))

    print(f"Fetching {len(tasks)} SoilGrids v2.0 national layers...", flush=True)
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [ex.submit(download_layer, p, d, s) for p, d, s in tasks]
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            if len(results) % 15 == 0 or res["status"] != "OK":
                print(f"[PROGRESS] {len(results)}/{len(tasks)} ({res['cov']}: {res['status']})", flush=True)

    ok_res = [r for r in results if r["status"] == "OK"]
    fail_res = [r for r in results if r["status"] != "OK"]
    print(f"Downloaded/cached: {len(ok_res)} OK, {len(fail_res)} FAILED", flush=True)

    land_mask: np.ndarray | None = None
    summary_rows: list[dict[str, Any]] = []
    processed_files: list[dict[str, Any]] = []

    for r in sorted(ok_res, key=lambda x: x["cov"]):
        info = read_geotiff_info_and_array(r["path"], read_array=True)
        arr = info["array"].astype(np.int16)
        h, w = arr.shape
        ox, oy = info["origin"]
        rx, ry = info["resolution"]
        raw_nd = info["nodata"]
        if raw_nd is not None and -32768 <= float(raw_nd) <= 32767:
            nd = int(raw_nd)
        elif int(arr[0, 0]) in (32767, -32768):
            nd = int(arr[0, 0])
        else:
            nd = NODATA_INT16

        if land_mask is None:
            land_mask = build_adm0_mask(w, h, ox, oy, rx, ry)

        # Preserve original values inside land_mask, set ocean outside land_mask to nodata
        clipped = np.where(land_mask, arr, np.int16(nd))
        out_path = PROC_DIR / f"sri_lanka_{r['cov']}_250m.tif"
        write_simple_geotiff(
            out_path,
            clipped,
            origin_x=ox,
            origin_y=oy,
            res_x=rx,
            res_y=ry,
            nodata=nd,
            epsg_code=4326,
        )

        land_total = int(np.sum(land_mask))
        valid_land = clipped[land_mask & (clipped != nd)]
        valid_cnt = int(valid_land.size)
        cov_pct = (valid_cnt / land_total * 100.0) if land_total else 0.0

        summary_rows.append({
            "coverage": r["cov"],
            "property": r["prop"],
            "depth": r["depth"],
            "stat": r["stat"],
            "unit": PROPERTIES[r["prop"]]["mapped_unit"],
            "land_pixels": land_total,
            "valid_land_pixels": valid_cnt,
            "coverage_pct": round(cov_pct, 3),
            "min": int(np.min(valid_land)) if valid_cnt else None,
            "max": int(np.max(valid_land)) if valid_cnt else None,
            "mean": round(float(np.mean(valid_land)), 3) if valid_cnt else None,
        })
        processed_files.append({
            "coverage": r["cov"],
            "path": out_path.relative_to(REPO_ROOT).as_posix(),
            "size_bytes": out_path.stat().st_size,
            "sha256": compute_sha256(out_path),
        })

    csv_path = PROC_DIR / "sri_lanka_soilgrids_summary.csv"
    if summary_rows:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)

    manifest = {
        "dataset_id": "isric-soilgrids-v2-national-sri-lanka",
        "dataset_title": "ISRIC SoilGrids 250m v2.0 National Sri Lanka",
        "publisher": "ISRIC - World Soil Information",
        "official_source_url": "https://maps.isric.org/",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "license": "CC BY 4.0",
        "crs": "EPSG:4326",
        "resolution": "0.00225 deg (~250 m)",
        "nodata": NODATA_INT16,
        "layers_attempted": len(tasks),
        "layers_acquired": len(ok_res),
        "layers_failed": len(fail_res),
        "failed_layers": [{"coverage": f["cov"], "error": f.get("error")} for f in fail_res],
        "summary_csv": csv_path.relative_to(REPO_ROOT).as_posix(),
        "processed_files": processed_files,
        "scientific_caveats": [
            "Global ML-predicted soil properties (250 m), NOT local laboratory soil surveys.",
            "Unavailable WCS layers and NoData (-32768) are preserved, never interpreted as zero.",
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. SoilGrids manifest written to {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
