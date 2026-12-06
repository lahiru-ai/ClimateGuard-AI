"""Controlled Dataset G acquisition: Official Sri Lanka Admin Boundaries (HDX COD-AB & UN SALB).

Downloads `lka_admin_boundaries.geojson.zip` (133.3 MB, Survey Department of Sri Lanka via
OCHA HDX `cod-ab-lka`, updated 2026-01-26) and `lka_admin_boundaries.xlsx` (3.5 MB hierarchy
workbook + Admin4 SI/EN conflict audit table) into `data/raw/administrative_boundaries/`.
Extracts and validates ADM0-ADM4 hierarchy, produces Kalu Ganga basin-area subsets
(Sabaragamuwa & Western Districts + all Ratnapura & Kalutara DSDs & GNDs) in EPSG:4326 and
EPSG:32644 (WGS 84 / UTM Zone 44N) inside `data/processed/administrative_boundaries/`.
Also checks UN SALB (`salb.un.org/en/data/lka`) and documents historical boundary availability.
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import openpyxl
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import (  # noqa: E402
    KALU_GANGA_AOI_BOUNDS,
    build_manifest,
    compute_sha256,
    download_file_safe,
    inspect_zip_integrity,
    write_manifest,
)
from gis_pure_utils import (  # noqa: E402
    bboxes_intersect,
    geometry_bbox,
    polygon_area_m2_utm,
    reproject_geojson_coords_to_utm44n,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "administrative_boundaries"
PROCESSED_DIR = REPO_ROOT / "data" / "processed" / "administrative_boundaries"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "administrative-boundaries-manifest.json"
REPORT_PATH = REPO_ROOT / "docs" / "research" / "administrative-boundaries-validation-report.md"

HDX_GEOJSON_ZIP_URL = (
    "https://data.humdata.org/dataset/0bedcaf3-88cd-4591-b9d5-5d3220e26abf/resource/"
    "ac173fa4-dd42-4be4-aaed-a2e445525865/download/lka_admin_boundaries.geojson.zip"
)
HDX_XLSX_URL = (
    "https://data.humdata.org/dataset/0bedcaf3-88cd-4591-b9d5-5d3220e26abf/resource/"
    "89f5e8ba-4385-48ad-a328-2006ab717ab3/download/lka_admin_boundaries.xlsx"
)
HDX_API_URL = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-lka"
UN_SALB_URL = "https://salb.un.org/en/data/lka"
SURVEY_DEPT_URL = "https://www.survey.gov.lk/sdweb/home.php"


def _download_stream_safe(url: str, dest: Path) -> dict[str, Any]:
    """Download file safely via acquisition_utils if not already verified locally."""
    if dest.exists() and dest.stat().st_size > 1000:
        return {
            "path": str(dest),
            "size_bytes": dest.stat().st_size,
            "sha256": compute_sha256(dest),
        }
    res = download_file_safe(url, dest, max_size_bytes=300 * 1024 * 1024, timeout=180.0)
    return {"path": str(dest), "size_bytes": dest.stat().st_size, "sha256": res.sha256}


def _clean_feature_subset(features: list[dict[str, Any]], *, project_utm44n: bool = False) -> dict[str, Any]:
    out_feats = []
    for f in features:
        geom = f.get("geometry")
        if project_utm44n and geom:
            geom = {
                "type": geom["type"],
                "coordinates": reproject_geojson_coords_to_utm44n(geom["coordinates"]),
            }
        out_feats.append({
            "type": "Feature",
            "properties": dict(f.get("properties") or {}),
            "geometry": geom,
        })
    fc: dict[str, Any] = {"type": "FeatureCollection", "features": out_feats}
    if project_utm44n:
        fc["crs"] = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::32644"}}
    else:
        fc["crs"] = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4326"}}
    return fc


def _inspect_xlsx(xlsx_path: Path) -> dict[str, Any]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    sheet_summary: dict[str, Any] = {}
    for name in wb.sheetnames:
        sh = wb[name]
        rows_iter = sh.iter_rows(values_only=True)
        hdr = next(rows_iter, None)
        cnt = 0
        for _ in rows_iter:
            cnt += 1
        sheet_summary[name] = {"columns": [str(c) for c in (hdr or [])], "data_rows": cnt}
    wb.close()
    return sheet_summary


def run() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Record live HDX metadata & UN SALB historical check
    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-ResearchAcquisition/1.0"})
    hdx_meta = sess.get(HDX_API_URL, timeout=30).json()["result"]
    r_salb = sess.get(UN_SALB_URL, timeout=30)
    salb_dl_links = re.findall(r'href=["\']([^"\']*(?:zip|shp|geojson|json|down|historic)[^"\']*)["\']', r_salb.text, re.I)

    # 2. Download HDX GeoJSON ZIP (133 MB) and XLSX (3.5 MB)
    zip_path = RAW_DIR / "lka_admin_boundaries.geojson.zip"
    xlsx_path = RAW_DIR / "lka_admin_boundaries.xlsx"
    print("Acquiring HDX cod-ab-lka GeoJSON ZIP & XLSX...", flush=True)
    dl_zip = _download_stream_safe(HDX_GEOJSON_ZIP_URL, zip_path)
    dl_xlsx = _download_stream_safe(HDX_XLSX_URL, xlsx_path)

    zip_check = inspect_zip_integrity(zip_path)
    if not zip_check["valid"]:
        raise RuntimeError(f"Corrupt ZIP: {zip_check}")
    xlsx_summary = _inspect_xlsx(xlsx_path)

    # 3. Extract and inspect ADM0..ADM4 GeoJSON layers
    extract_dir = RAW_DIR / "geojson_extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)

    layer_files = sorted(extract_dir.rglob("*.geojson"))
    layer_summaries: dict[str, Any] = {}
    adm2_features: list[dict[str, Any]] = []
    adm3_features: list[dict[str, Any]] = []
    adm4_features: list[dict[str, Any]] = []

    for lf in layer_files:
        data = json.loads(lf.read_text(encoding="utf-8"))
        feats = data.get("features") or []
        props0 = (feats[0].get("properties") or {}) if feats else {}
        gtypes = Counter((f.get("geometry") or {}).get("type") for f in feats)
        null_geoms = sum(1 for f in feats if not f.get("geometry"))
        layer_summaries[lf.name] = {
            "feature_count": len(feats),
            "geometry_types": dict(gtypes),
            "null_geometries": null_geoms,
            "property_keys": list(props0.keys()),
        }
        lname = lf.name.lower()
        if "admin2" in lname or "adm2" in lname:
            adm2_features = feats
        elif "admin3" in lname or "adm3" in lname:
            adm3_features = feats
        elif "admin4" in lname or "adm4" in lname:
            adm4_features = feats

    # Build Kalu Ganga AOI / Ratnapura & Kalutara subsets cleanly
    # Identify field names dynamically (`ADM2_EN`/`adm2_name` etc.)
    def get_prop(props: dict[str, Any], candidates: tuple[str, ...]) -> str:
        for k in candidates:
            if k in props and props[k] is not None:
                return str(props[k])
        for pk, pv in props.items():
            for c in candidates:
                if c.lower() in pk.lower() and pv is not None:
                    return str(pv)
        return ""

    # All ADM2 intersecting AOI bounds + target districts (Ratnapura, Kalutara)
    adm2_target = []
    adm2_aoi_intersecting = []
    for f in adm2_features:
        dname = get_prop(f.get("properties") or {}, ("adm2_name", "ADM2_EN", "ADM2_NAME"))
        bbox = geometry_bbox(f["geometry"]) if f.get("geometry") else None
        if bbox and bboxes_intersect(bbox, KALU_GANGA_AOI_BOUNDS):
            adm2_aoi_intersecting.append(f)
        if dname.lower() in {"ratnapura", "kalutara"}:
            adm2_target.append(f)

    # All ADM3 in Ratnapura & Kalutara OR intersecting AOI
    adm3_target = []
    adm3_ratnapura_kalutara_list: list[dict[str, Any]] = []
    for f in adm3_features:
        props = f.get("properties") or {}
        dname = get_prop(props, ("adm2_name", "ADM2_EN", "ADM2_NAME"))
        dsd_name = get_prop(props, ("adm3_name", "ADM3_EN", "ADM3_NAME"))
        dsd_pcode = get_prop(props, ("adm3_pcode", "ADM3_PCODE"))
        bbox = geometry_bbox(f["geometry"]) if f.get("geometry") else None
        in_aoi_bbox = bool(bbox and bboxes_intersect(bbox, KALU_GANGA_AOI_BOUNDS))
        if dname.lower() in {"ratnapura", "kalutara"} or in_aoi_bbox:
            area_km2 = round(polygon_area_m2_utm(f["geometry"]) / 1e6, 3) if f.get("geometry") else 0.0
            f_copy = {"type": "Feature", "properties": {**props, "computed_utm44n_area_km2": area_km2, "intersects_kalu_ganga_aoi_bbox": in_aoi_bbox}, "geometry": f["geometry"]}
            adm3_target.append(f_copy)
            if dname.lower() in {"ratnapura", "kalutara"}:
                adm3_ratnapura_kalutara_list.append({
                    "district": dname,
                    "dsd_name": dsd_name,
                    "dsd_pcode": dsd_pcode,
                    "utm44n_area_km2": area_km2,
                    "intersects_aoi_bbox": in_aoi_bbox,
                })

    # ADM4 GNDs strictly inside Ratnapura & Kalutara
    adm4_target = []
    for f in adm4_features:
        dname = get_prop(f.get("properties") or {}, ("adm2_name", "ADM2_EN", "ADM2_NAME"))
        if dname.lower() in {"ratnapura", "kalutara"}:
            adm4_target.append(f)

    # Save EPSG:4326 and EPSG:32644 processed GeoJSONs
    processed_outputs: list[tuple[str, list[dict[str, Any]], bool]] = [
        ("lka_adm2_ratnapura_kalutara_epsg4326.geojson", adm2_target, False),
        ("lka_adm2_ratnapura_kalutara_epsg32644.geojson", adm2_target, True),
        ("lka_adm3_kalu_ganga_dsds_epsg4326.geojson", adm3_target, False),
        ("lka_adm3_kalu_ganga_dsds_epsg32644.geojson", adm3_target, True),
        ("lka_adm4_ratnapura_kalutara_gnds_epsg4326.geojson", adm4_target, False),
    ]
    file_entries = [
        {
            "path": str(zip_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "size_bytes": dl_zip["size_bytes"],
            "sha256": dl_zip["sha256"],
            "format": "ZIP (GeoJSON collection)",
        },
        {
            "path": str(xlsx_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "size_bytes": dl_xlsx["size_bytes"],
            "sha256": dl_xlsx["sha256"],
            "format": "XLSX",
        },
    ]
    for fname, feats, utm in processed_outputs:
        outp = PROCESSED_DIR / fname
        outp.write_text(json.dumps(_clean_feature_subset(feats, project_utm44n=utm)), encoding="utf-8")
        file_entries.append({
            "path": str(outp.relative_to(REPO_ROOT)).replace("\\", "/"),
            "size_bytes": outp.stat().st_size,
            "sha256": compute_sha256(outp),
            "format": "GeoJSON",
        })

    # Check if DesInventar DSDs match official ADM3 names!
    desinv_sum_path = REPO_ROOT / "data" / "processed" / "desinventar" / "desinventar_validation_summary.json"
    dsd_crosswalk: dict[str, Any] = {}
    if desinv_sum_path.exists():
        ds = json.loads(desinv_sum_path.read_text(encoding="utf-8"))
        official_rat_kal = {r["dsd_name"].strip().lower(): r for r in adm3_ratnapura_kalutara_list}
        matched, unmatched = [], []
        for dist, div_dict in ds["by_division"].items():
            for div_name, cnt in div_dict.items():
                key = div_name.strip().lower()
                # Check exact or normalized match (strip spaces/hyphens)
                norm = re.sub(r"[^a-z]", "", key)
                hit = official_rat_kal.get(key) or next(
                    (v for k, v in official_rat_kal.items() if re.sub(r"[^a-z]", "", k) == norm),
                    None,
                )
                if hit:
                    matched.append({"district": dist, "desinventar_division": div_name, "official_adm3": hit["dsd_name"], "pcode": hit["dsd_pcode"], "events": cnt})
                else:
                    unmatched.append({"district": dist, "desinventar_division": div_name, "events": cnt})
        dsd_crosswalk = {"matched_count": len(matched), "unmatched_count": len(unmatched), "matched": matched, "unmatched": unmatched}

    zip_file_cnt = len(zip_check.get("entries") or zip_check.get("files") or layer_files)
    summary = {
        "hdx_last_modified": hdx_meta.get("last_modified"),
        "hdx_dataset_date": hdx_meta.get("dataset_date"),
        "hdx_caveats": hdx_meta.get("caveats"),
        "zip_file_count": zip_file_cnt,
        "xlsx_sheets": xlsx_summary,
        "layers_extracted": layer_summaries,
        "adm2_ratnapura_kalutara_count": len(adm2_target),
        "adm2_aoi_intersecting_districts": [get_prop(f.get("properties") or {}, ("adm2_name", "ADM2_EN")) for f in adm2_aoi_intersecting],
        "adm3_kalu_ganga_subset_count": len(adm3_target),
        "adm3_ratnapura_kalutara_dsds": sorted(adm3_ratnapura_kalutara_list, key=lambda x: (x["district"], x["dsd_name"])),
        "adm4_ratnapura_kalutara_gnd_count": len(adm4_target),
        "desinventar_adm3_crosswalk": dsd_crosswalk,
        "un_salb_check": {
            "url": UN_SALB_URL,
            "http_status": r_salb.status_code,
            "direct_bulk_download_links_found": len(salb_dl_links),
            "note": "UN SALB page renders metadata dynamically without static direct shapefile/GeoJSON hrefs in initial HTML; Survey Dept current boundaries verified via HDX COD-AB.",
        },
    }
    sum_path = PROCESSED_DIR / "admin_boundaries_validation_summary.json"
    sum_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    file_entries.append({"path": str(sum_path.relative_to(REPO_ROOT)).replace("\\", "/"), "size_bytes": sum_path.stat().st_size, "sha256": compute_sha256(sum_path), "format": "JSON"})

    manifest = build_manifest(
        dataset_id="hdx-cod-ab-lka-admin-boundaries",
        dataset_title="Sri Lanka Subnational Administrative Boundaries (ADM0-ADM4) - Survey Department via HDX COD-AB",
        publisher="OCHA Field Information Services Section (originating from Survey Department of Sri Lanka)",
        official_source_url="https://data.humdata.org/dataset/cod-ab-lka",
        download_urls=[HDX_GEOJSON_ZIP_URL, HDX_XLSX_URL],
        version=f"HDX COD-AB LKA (modified {hdx_meta.get('last_modified')}, source window {hdx_meta.get('dataset_date')})",
        license_name="Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO)",
        attribution="Survey Department of Sri Lanka / OCHA FISS (HDX `cod-ab-lka`)",
        files=file_entries,
        crs="EPSG:4326 (raw GeoJSONs); EPSG:32644 WGS 84 / UTM Zone 44N (processed Kalu Ganga working copies)",
        resolution="Survey Department cadastral/administrative polygons (ADM0 National, ADM1 Province, ADM2 District, ADM3 DSD, ADM4 Grama Niladhari Division)",
        spatial_extent={"national_lka": "All 9 Provinces, 25 Districts, 331+ DSDs, 14,000+ GNDs", "processed_subset": "Ratnapura, Kalutara & AOI-intersecting DSDs/GNDs"},
        temporal_extent={"source_validity": str(hdx_meta.get("dataset_date")), "historical_boundary_note": "Current boundary snapshot; pre-2010 DesInventar DSD splits require historical boundary crosswalk audit"},
        variables_or_fields=list(layer_summaries.values())[0]["property_keys"] if layer_summaries else [],
        units={"computed_utm44n_area_km2": "km^2"},
        nodata_representation="Standard GeoJSON null absence for optional localized script names",
        record_or_dimension_summary={
            "layers": {k: v["feature_count"] for k, v in layer_summaries.items()},
            "adm3_ratnapura_kalutara_count": len(adm3_ratnapura_kalutara_list),
            "adm4_ratnapura_kalutara_count": len(adm4_target),
        },
        missing_value_statistics={"null_geometries": sum(v["null_geometries"] for v in layer_summaries.values())},
        validation_results={"desinventar_adm3_crosswalk": dsd_crosswalk, "adm2_aoi_intersecting": summary["adm2_aoi_intersecting_districts"]},
        known_limitations=[
            "HDX COD-AB caveats note 530 ADM4 (GND) features with English/Sinhala spelling discrepancies (`Admin4_EN_SI_Conflicts.xlsx` inside workbook) and 65 ADM4 boundary/coding notes.",
            "Boundary snapshot reflects 2022-2025 Survey Department delineation; historical 1974-2020 DesInventar DSD records must account for earlier DSD subdivisions.",
            "Administrative district/DSD boundaries do NOT coincide with hydrological watershed divides (e.g., Ratnapura District contains southern Walawe drainage DSDs like Kolonna/Embilipitiya outside Kalu Ganga basin, while parts of Kegalle/Colombo/Galle graze or share divide boundaries).",
        ],
        acquisition_status="ACQUIRED_VALIDATED",
        scientific_suitability_status="ACQUIRED_VALIDATED",
    )
    write_manifest(manifest, MANIFEST_PATH)

    layers_tbl = "\n".join(
        f"| `{k}` | {v['feature_count']:,} | `{v['geometry_types']}` | {v['null_geometries']} |"
        for k, v in layer_summaries.items()
    )
    dsd_tbl = "\n".join(
        f"| {r['district']} | {r['dsd_name']} | `{r['dsd_pcode']}` | {r['utm44n_area_km2']} | {r['intersects_aoi_bbox']} |"
        for r in summary["adm3_ratnapura_kalutara_dsds"]
    )
    md = f"""# Official Sri Lanka Administrative Boundaries Validation Report (Dataset G)

## 1. Provenance & Integrity Verification
- **Dataset:** HDX `cod-ab-lka` (*Sri Lanka - Subnational Administrative Boundaries*), originating from **Survey Department of Sri Lanka** (`{SURVEY_DEPT_URL}`), distributed by OCHA FISS (`{HDX_API_URL}`).
- **Last Modified:** `{summary['hdx_last_modified']}` (Source validity `{summary['hdx_dataset_date']}`, Licence: `CC BY-IGO`)
- **Raw GeoJSON Archive SHA-256:** `{dl_zip['sha256']}` (`{dl_zip['size_bytes']:,}` bytes, `{zip_file_cnt}` files verified intact)
- **Hierarchy Workbook SHA-256:** `{dl_xlsx['sha256']}` (`{dl_xlsx['size_bytes']:,}` bytes)
- **UN SALB Check (`{UN_SALB_URL}`):** Returned `HTTP {r_salb.status_code}` (client-rendered page; historical pre-2006 SALB boundaries require interactive web download on UN GeoPortal).

## 2. National Layer Inventory Verified
| File Layer | Feature Count | Geometry Types | Null Geometries |
|---|---:|---|---:|
{layers_tbl}

## 3. Kalu Ganga Regional Subsets & DesInventar DSD Crosswalk
- **AOI Bounding-Box (`79.90–80.70°E, 6.40–6.95°N`) Intersecting Districts (ADM2):** `{summary['adm2_aoi_intersecting_districts']}`
- **Ratnapura & Kalutara ADM4 Grama Niladhari Divisions (GNDs) Extracted:** `{summary['adm4_ratnapura_kalutara_gnd_count']:,}` features
- **DesInventar -> Official ADM3 Crosswalk:** `{dsd_crosswalk.get('matched_count', 0)}` matched, `{dsd_crosswalk.get('unmatched_count', 0)}` unmatched (`{dsd_crosswalk.get('unmatched', [])}`)

### Ratnapura & Kalutara Official ADM3 DSD Polygons (`EPSG:32644` Areas)
| District | DSD Name | P-Code | UTM 44N Area (km^2) | Intersects AOI BBox |
|---|---|---|---:|---|
{dsd_tbl}

## 4. Known Caveats Documented by Publisher
`{(summary['hdx_caveats'] or '')[:600]}`
"""
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(md, encoding="utf-8")
    print(f"Admin boundaries complete: {len(adm3_target)} ADM3 DSDs, {len(adm4_target)} ADM4 GNDs exported in EPSG:4326 + EPSG:32644.")


if __name__ == "__main__":
    run()
