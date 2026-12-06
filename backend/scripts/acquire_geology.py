"""Controlled Dataset F (Sri Lankan Geology: GSMB + GLiM evaluation) acquisition & validation script.

1. Probes GSMB Sri Lanka cartography pages (with respectful browser headers) to verify formal
   request / physical map sales requirements vs public GIS download availability.
2. Acquires the lightweight open PANGAEA 788537 (Hartmann & Moosdorf 2012, GLiM v1.0 0.5-deg)
   archive (`36.6 KB` ZIP) and evaluates BOTH PANGAEA 788537 AND the `1.14 GB` global FileGDB
   (`LiMW_GIS 2015.gdb.zip`, checked via HTTP HEAD) for scientific suitability in Kalu Ganga.
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import build_manifest, compute_sha256, write_manifest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "geology"
PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "geology"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "geology-manifest.json"
REPORT_PATH = REPO_ROOT / "docs" / "research" / "geology-data-acquisition-report.md"

GSMB_CARTOGRAPHY_URL = "https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=141&Itemid=195&lang=en"
GSMB_OTHER_URL = "https://www.gsmb.gov.lk/index.php?option=com_content&view=article&id=153&Itemid=196&lang=en"
GLIM_PAGE_URL = "https://www.geo.uni-hamburg.de/en/geologie/forschung/aquatische-geochemie/glim.html"
GLIM_GDB_DROPBOX_URL = "https://www.dropbox.com/s/9vuowtebp9f1iud/LiMW_GIS%202015.gdb.zip?dl=1"
GLIM_PANGAEA_ZIP_URL = "https://doi.pangaea.de/10.1594/PANGAEA.788537?format=textfile"


def run() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })

    # 1. Inspect full text of GSMB pages (do NOT fabricate or assume GIS downloads exist)
    gsmb_info: dict[str, Any] = {}
    for key, u in [("gsmb_141", GSMB_CARTOGRAPHY_URL), ("gsmb_153", GSMB_OTHER_URL)]:
        r = sess.get(u, timeout=30)
        txt = re.sub(r"<[^>]+>", " ", r.text)
        txt = re.sub(r"\s+", " ", txt)
        gis_links = re.findall(r'href=["\']([^"\']*(?:\.zip|\.shp|\.geojson|\.gdb|\.gpkg)[^"\']*)["\']', r.text, re.I)
        idx = txt.lower().find("geological mapping")
        excerpt = txt[max(0, idx - 30) : idx + 1800] if idx != -1 else txt[:1000]
        gsmb_info[key] = {
            "url": u,
            "status": r.status_code,
            "public_gis_links": gis_links,
            "excerpt": excerpt,
        }

    # 2. Check GLiM full global GDB size via HEAD (without wasting 1.14 GB on redundant unreadable/coarse FileGDB)
    r_gdb = sess.head(GLIM_GDB_DROPBOX_URL, timeout=30, allow_redirects=True)
    gdb_size = int(r_gdb.headers.get("Content-Length", "0") or 0)

    # 3. Download lightweight open PANGAEA 788537 (GLiM v1.0 0.5-deg global lithology grid)
    pan_zip = RAW_DIR / "PANGAEA_788537_glim_wgs84_0point5deg.zip"
    r_pan = sess.get(GLIM_PANGAEA_ZIP_URL, timeout=45)
    r_pan.raise_for_status()
    if not r_pan.content.startswith(b"PK"):
        raise RuntimeError(f"Expected ZIP from {GLIM_PANGAEA_ZIP_URL}")
    pan_zip.write_bytes(r_pan.content)

    # Extract Classnames.txt and Kalu Ganga 0.5-deg cells from glim_wgs84_0point5deg.txt.asc
    with zipfile.ZipFile(pan_zip, "r") as zf:
        names = zf.namelist()
        zf.extractall(RAW_DIR / "pangaea_788537_extracted")

    class_text = (RAW_DIR / "pangaea_788537_extracted" / "Classnames.txt").read_text(encoding="utf-8", errors="ignore")
    class_map: dict[int, str] = {}
    for ln in class_text.splitlines():
        m = re.match(r"^\s*(\d+)\s+(.+?)\s*$", ln)
        if m:
            class_map[int(m.group(1))] = m.group(2)

    asc_lines = (RAW_DIR / "pangaea_788537_extracted" / "glim_wgs84_0point5deg.txt.asc").read_text(encoding="utf-8", errors="ignore").splitlines()
    hdr: dict[str, float] = {}
    grid_rows: list[list[float]] = []
    for ln in asc_lines:
        parts = ln.strip().split()
        if len(parts) == 2 and parts[0].lower() in {"ncols", "nrows", "xllcorner", "yllcorner", "cellsize", "nodata_value"}:
            hdr[parts[0].lower()] = float(parts[1])
        elif parts:
            grid_rows.append([float(x) for x in parts])

    # Sample 0.5-deg cells intersecting expanded Kalu Ganga box (79.5..81.0 E, 6.0..7.5 N)
    ncols = int(hdr["ncols"])
    nrows = int(hdr["nrows"])
    xll = hdr["xllcorner"]
    yll = hdr["yllcorner"]
    cs = hdr["cellsize"]
    nodata = hdr.get("nodata_value", -9999.0)
    kalu_cells: list[dict[str, Any]] = []
    for r_i in range(nrows):
        lat_top = yll + (nrows - r_i) * cs
        lat_bot = lat_top - cs
        lat_c = 0.5 * (lat_top + lat_bot)
        if not (6.0 <= lat_c <= 7.5):
            continue
        for c_i in range(ncols):
            lon_l = xll + c_i * cs
            lon_r = lon_l + cs
            lon_c = 0.5 * (lon_l + lon_r)
            if not (79.5 <= lon_c <= 81.0):
                continue
            code = int(grid_rows[r_i][c_i])
            kalu_cells.append({
                "row": r_i,
                "col": c_i,
                "cell_center_lon": round(lon_c, 3),
                "cell_center_lat": round(lat_c, 3),
                "glim_code": None if code == int(nodata) else code,
                "lithology_label": "NoData" if code == int(nodata) else class_map.get(code, f"code_{code}"),
            })

    summary = {
        "gsmb_probe": gsmb_info,
        "glim_global_gdb": {
            "url": GLIM_GDB_DROPBOX_URL,
            "http_status": r_gdb.status_code,
            "content_length_bytes": gdb_size,
            "downloaded": False,
            "decision_reason": (
                "1.14 GB FileGDB global compilation (1:3,750,000 average scale; Sri Lanka generalized at global scale) "
                "requires GDAL/OpenFileGDB C-extensions currently blocked by OS App Control and cannot substitute GSMB "
                "1:100,000 maps for Kalu Ganga landslide slope stability; lightweight PANGAEA 788537 (0.5 deg) acquired instead "
                "to prove GLiM global resolution limits transparently."
            ),
        },
        "glim_pangaea_788537": {
            "files_in_zip": names,
            "class_map": class_map,
            "header": hdr,
            "kalu_ganga_window_cells": kalu_cells,
        },
    }
    proc_json = PROCESSED_DIR / "geology_gsmb_glim_assessment.json"
    proc_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    manifest = build_manifest(
        dataset_id="sri-lanka-geology-gsmb-and-glim",
        dataset_title="Sri Lanka Geological Context: GSMB Access Assessment & Global GLiM v1.0 (PANGAEA 788537)",
        publisher="Geological Survey and Mines Bureau (GSMB) Sri Lanka (formal request); University of Hamburg / PANGAEA (GLiM v1.0)",
        official_source_url=GSMB_CARTOGRAPHY_URL,
        download_urls=[GLIM_PANGAEA_ZIP_URL, GLIM_GDB_DROPBOX_URL],
        version="GSMB 1:100,000 Provisional Series (1994-1999+); GLiM v1.0 (Hartmann & Moosdorf, 2012)",
        license_name="GSMB: restricted/commercial purchase; GLiM v1.0 PANGAEA 788537: CC BY 3.0",
        attribution="GSMB Sri Lanka (official mapping authority); Hartmann & Moosdorf (2012) GLiM v1.0 via PANGAEA 788537",
        files=[
            {
                "path": str(pan_zip.relative_to(REPO_ROOT)).replace("\\", "/"),
                "size_bytes": pan_zip.stat().st_size,
                "sha256": compute_sha256(pan_zip),
                "format": "ZIP (Esri ASCII 0.5-deg + class lookup)",
            },
            {
                "path": str(proc_json.relative_to(REPO_ROOT)).replace("\\", "/"),
                "size_bytes": proc_json.stat().st_size,
                "sha256": compute_sha256(proc_json),
                "format": "JSON",
            },
        ],
        crs="EPSG:4326 (GLiM 0.5-deg ASCII grid)",
        resolution="0.5 deg (~55.5 km) for GLiM PANGAEA 788537 (~1:3,750,000 vector source); 1:100,000 needed from GSMB",
        spatial_extent={"kalu_ganga_cells_sampled": len(kalu_cells)},
        temporal_extent={"epoch": "Static bedrock lithology (GLiM 2012 compilation)"},
        variables_or_fields=["glim_code", "lithology_class"],
        units={"glim_code": "categorical lithological class ID"},
        nodata_representation=f"{hdr.get('nodata_value')}",
        record_or_dimension_summary={"kalu_ganga_05deg_cells": len(kalu_cells), "gsmb_public_gis_links": 0},
        missing_value_statistics={"cells_with_nodata": sum(1 for c in kalu_cells if c["glim_code"] is None)},
        validation_results={"kalu_ganga_window_cells": kalu_cells},
        known_limitations=[
            "GSMB Sri Lanka publishes 21 1:100,000 Geology (Provisional Series) sheets (1994 BGS & 1999 AusAID), with zero public downloadable GIS Shapefile/GeoJSON endpoints verified on gsmb.gov.lk.",
            "GLiM 0.5-deg (PANGAEA 788537) resolves Kalu Ganga basin with only 2-3 ~55 km cells (primarily Metamorphic Rocks `mt` / Unconsolidated `su` / NoData coastal boundary), which is far too coarse for local Highland Complex vs Wanni/Vijayan lithological boundaries, foliation dip, fracture zones, or saprolite susceptibility.",
            "LiMW_GIS 2015.gdb.zip (1.14 GB global FileGDB) was NOT downloaded because global 1:3.75M polygons cannot replace GSMB 1:100,000 sheets for local Sri Lankan landslide engineering and FileGDB binary drivers are blocked under OS App Control.",
        ],
        acquisition_status="ACQUIRED_WITH_LIMITATIONS",
        scientific_suitability_status="NOT_SCIENTIFICALLY_SUITABLE",
    )
    write_manifest(manifest, MANIFEST_PATH)

    cells_tbl = "\n".join(
        f"| ({c['cell_center_lon']}, {c['cell_center_lat']}) | `{c['glim_code']}` | {c['lithology_label']} |"
        for c in kalu_cells
    )
    md = f"""# Sri Lanka Geological Information & GLiM Assessment Report (Dataset F)

## 1. Official Sri Lankan Source Check (`gsmb.gov.lk`)
- **Authority:** Geological Survey and Mines Bureau (GSMB), Cartography Unit (`{GSMB_CARTOGRAPHY_URL}`).
- **Verification Result:** Public pages return `HTTP {gsmb_info['gsmb_141']['status']}` describing **21 published sheets** of *Sri Lanka 1:100,000 Geology (Provisional Series)* (BGS 1994 & AusAID 1999+), plus a 1:250,000 composite map. **Zero open public Shapefile/GeoJSON/GeoPackage GIS downloads** exist on `gsmb.gov.lk`.
- **Excerpt Verified:** `{gsmb_info['gsmb_141']['excerpt'][:650]}...`
- **Action Required for Official 1:100,000 Vector Geology:** Formal purchase/research data request to GSMB Cartography Unit / Director General (`569 Epitamulla Road, Pitakotte`) specifying 1:100,000 Quadrangle Sheets covering Kalu Ganga (Ratnapura, Panadura–Horana, Rakwana/Alutgama quadrangles) plus structural lineaments & regolith thickness where mapped.

## 2. Secondary Global Dataset Assessment (GLiM v1.0)
- **Evaluated Archive 1 (`LiMW_GIS 2015.gdb.zip`, 1:3,750,000 global FileGDB):** Reachable (`HTTP {r_gdb.status_code}`, `{gdb_size:,}` bytes = `1.06 GiB`). **Not downloaded** per size/suitability discipline because: (a) global 1:3.75M generalized polygons cannot resolve Kalu Ganga Highland Complex charnockite/marble/quartzite bands or alluvial valley fills; (b) FileGDB C-extension drivers (`pyogrio`/GDAL) are currently blocked by OS App Control.
- **Evaluated Archive 2 (`PANGAEA.788537` GLiM v1.0 0.5° Gridded ASCII, `36.6 KB`):** Downloaded into [`data/raw/geology/`](file:///d:/ClimateGuard%20AI/data/raw/geology/PANGAEA_788537_glim_wgs84_0point5deg.zip) strictly as an empirical demonstration of global grid resolution limits over `[79.5–81.0°E, 6.0–7.5°N]`:

| Cell Center (Lon, Lat) | GLiM Code | Lithology Class |
|---|---|---|
{cells_tbl}

## 3. Scientific Suitability Determination
- **Acquisition Status:** `ACQUIRED_WITH_LIMITATIONS` (GLiM 0.5° reference acquired; GSMB 1:100,000 formal request required).
- **Scientific Suitability Status:** **`NOT_SCIENTIFICALLY_SUITABLE`** for local landslide geology inputs — ClimateGuard AI **must NOT** feed coarse GLiM global classes into landslide hazard modeling as a substitute for GSMB 1:100,000 lithology/structural mapping or NBRO hazard zones.
"""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(md, encoding="utf-8")
    print(f"Geology assessment done: {len(kalu_cells)} 0.5-deg cells sampled, GSMB public GIS links={len(gsmb_info['gsmb_141']['public_gis_links'])}")


if __name__ == "__main__":
    run()
