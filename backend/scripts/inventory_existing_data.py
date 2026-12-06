"""Phase 1: Complete Existing Data Inventory for ClimateGuard AI.

Inspects the entire `data/` directory, existing manifests, and `backend/scripts/`,
computes SHA-256 hashes and file sizes, and produces a structured inventory report at
`data/manifests/phase1-existing-data-inventory.json`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
MANIFESTS_DIR = DATA_DIR / "manifests"
SCRIPTS_DIR = REPO_ROOT / "backend" / "scripts"
OUT_PATH = MANIFESTS_DIR / "phase1-existing-data-inventory.json"


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def inspect_manifests() -> list[dict[str, Any]]:
    manifests: list[dict[str, Any]] = []
    for mp in sorted(MANIFESTS_DIR.rglob("*.json")):
        if mp.name == OUT_PATH.name:
            continue
        rel = mp.relative_to(REPO_ROOT).as_posix()
        try:
            payload = json.loads(mp.read_text(encoding="utf-8"))
        except Exception as exc:
            manifests.append({"path": rel, "error": str(exc)})
            continue
        manifests.append({
            "path": rel,
            "size_bytes": mp.stat().st_size,
            "sha256": compute_sha256(mp),
            "dataset_id": payload.get("dataset_id") or payload.get("registry_id"),
            "dataset_title": payload.get("dataset_title") or payload.get("scope"),
            "publisher": payload.get("publisher"),
            "license": payload.get("license"),
            "files_listed": len(payload.get("files", [])) if isinstance(payload.get("files"), list) else 0,
        })
    return manifests


def summarize_directory_files() -> dict[str, Any]:
    categories: dict[str, list[dict[str, Any]]] = {
        "raw_datasets": [],
        "processed_datasets": [],
        "geographic_boundaries": [],
        "raster_files": [],
        "geojson_files": [],
        "csv_and_json_datasets": [],
        "databases": [],
        "reference_files": [],
        "other_files": [],
    }
    all_files: list[dict[str, Any]] = []
    total_bytes = 0

    for fp in sorted(DATA_DIR.rglob("*")):
        if not fp.is_file() or fp.name == ".gitkeep" or fp.name == OUT_PATH.name:
            continue
        rel = fp.relative_to(REPO_ROOT).as_posix()
        size = fp.stat().st_size
        total_bytes += size
        sha = compute_sha256(fp)
        ext = fp.suffix.lower()

        entry = {
            "path": rel,
            "size_bytes": size,
            "sha256": sha,
            "extension": ext,
        }
        all_files.append(entry)

        if "/raw/" in f"/{rel}":
            categories["raw_datasets"].append(entry)
        if "/processed/" in f"/{rel}":
            categories["processed_datasets"].append(entry)
        if "administrative_boundaries" in rel or "/boundaries/" in rel:
            categories["geographic_boundaries"].append(entry)
        if ext in {".tif", ".tiff", ".asc"}:
            categories["raster_files"].append(entry)
        elif ext == ".geojson":
            categories["geojson_files"].append(entry)
        elif ext in {".csv", ".json"} and "/manifests/" not in f"/{rel}":
            categories["csv_and_json_datasets"].append(entry)
        elif ext in {".db", ".sqlite", ".sqlite3"}:
            categories["databases"].append(entry)
        elif "/reference/" in f"/{rel}":
            categories["reference_files"].append(entry)

    return {
        "total_files": len(all_files),
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "counts": {k: len(v) for k, v in categories.items()},
        "categories": categories,
    }


def inspect_weather_db() -> dict[str, Any]:
    db_path = DATA_DIR / "weather.db"
    if not db_path.exists():
        return {"exists": False}
    info: dict[str, Any] = {
        "exists": True,
        "path": "data/weather.db",
        "size_bytes": db_path.stat().st_size,
        "sha256": compute_sha256(db_path),
        "tables": {},
    }
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for t in tables:
            cnt = cur.execute(f"SELECT COUNT(*) FROM \"{t}\"").fetchone()[0]
            cols = [r[1] for r in cur.execute(f"PRAGMA table_info(\"{t}\")").fetchall()]
            info["tables"][t] = {"row_count": cnt, "columns": cols}
    finally:
        conn.close()
    return info


def list_download_scripts() -> list[dict[str, Any]]:
    scripts = []
    for sp in sorted(SCRIPTS_DIR.glob("*.py")):
        scripts.append({
            "path": sp.relative_to(REPO_ROOT).as_posix(),
            "size_bytes": sp.stat().st_size,
        })
    return scripts


def build_logical_dataset_inventory() -> list[dict[str, Any]]:
    """Curated logical dataset records combining manifest metadata and verified on-disk state."""
    existing_datasets = [
        {
            "dataset_id": "lka-adm-boundaries-hdx-cod-ab",
            "name": "Sri Lanka Administrative Boundaries (ADM0-ADM4)",
            "source": "Survey Department of Sri Lanka via OCHA HDX COD-AB (cod-ab-lka)",
            "file_location": [
                "data/raw/administrative_boundaries/lka_admin_boundaries.geojson.zip",
                "data/raw/administrative_boundaries/lka_admin_boundaries.xlsx",
                "data/raw/administrative_boundaries/geojson_extracted/lka_admin0.geojson",
                "data/raw/administrative_boundaries/geojson_extracted/lka_admin1.geojson",
                "data/raw/administrative_boundaries/geojson_extracted/lka_admin2.geojson",
                "data/raw/administrative_boundaries/geojson_extracted/lka_admin3.geojson",
                "data/raw/administrative_boundaries/geojson_extracted/lka_admin4.geojson",
                "data/geo/boundaries/lka_admin0_simplified.geojson",
                "data/geo/boundaries/lka_admin2_simplified.geojson",
            ],
            "original_spatial_coverage": "National Sri Lanka (1 ADM0, 9 ADM1, 25 ADM2, 339 ADM3, 14,043 ADM4)",
            "temporal_coverage": "2022-08-16 to 2025-10-30 (v03 HDX release 2026-01-26)",
            "crs": "EPSG:4326 (raw & simplified); EPSG:32644 (Kalu Ganga processed subsets)",
            "spatial_resolution": "Vector polygons (full Survey Dept cadastral & simplified web copies)",
            "data_format": "GeoJSON / ZIP / XLSX",
            "ground_truth_classification": "OFFICIAL_MAP_REFERENCE",
            "validation_status": "VERIFIED",
            "licence": "CC BY-IGO",
            "known_limitations": "Administrative divisions cross river-basin divides; not watershed boundaries.",
        },
        {
            "dataset_id": "copernicus-dem-glo30-kalu-ganga",
            "name": "Copernicus DEM GLO-30 (2 raw 1x1 deg tiles + Kalu Ganga clipped DEM)",
            "source": "ESA / Airbus Copernicus DEM GLO-30 (AWS Open Data)",
            "file_location": [
                "data/geo/dem/Copernicus_DSM_COG_10_N06_00_E079_00_DEM.tif",
                "data/geo/dem/Copernicus_DSM_COG_10_N06_00_E080_00_DEM.tif",
                "data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif",
                "data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc",
            ],
            "original_spatial_coverage": "Tiles N06E079 & N06E080 (6N-7N, 79E-81E); clipped to Kalu Ganga AOI (79.90E-80.70E, 6.40N-6.95N)",
            "temporal_coverage": "Static (2011-2015 TanDEM-X mission epoch)",
            "crs": "EPSG:4326 (horizontal), EGM2008 (vertical, meters)",
            "spatial_resolution": "1 arc-second (~30.8 m)",
            "data_format": "GeoTIFF (COG) / ESRI ASCII Grid",
            "ground_truth_classification": "SATELLITE_ESTIMATED_DSM",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "Copernicus DEM Free and Open License",
            "known_limitations": "Covers Kalu Ganga AOI & southern Sri Lanka tiles only; northern/eastern tiles not yet acquired.",
        },
        {
            "dataset_id": "hydrosheds-asia-raw-and-kalu-ganga-candidate",
            "name": "HydroSHEDS HydroRIVERS v1.0 & HydroBASINS v1.c L08 (Asia raw + Kalu Ganga candidate)",
            "source": "WWF / HydroSHEDS (Lehner & Grill, 2013)",
            "file_location": [
                "data/geo/rivers/raw/HydroRIVERS_v10_as_shp.zip",
                "data/geo/rivers/raw/hydrorivers_v10_as/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp",
                "data/geo/watersheds/raw/hybas_as_lev08_v1c.zip",
                "data/geo/watersheds/raw/hybas_as_lev08_v1c/hybas_as_lev08_v1c.shp",
                "data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson",
                "data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson",
            ],
            "original_spatial_coverage": "Raw shapefiles cover Asia; processed GeoJSONs cover Kalu Ganga candidate only (MAIN_RIV=41407423, MAIN_BAS=4080049010)",
            "temporal_coverage": "Static",
            "crs": "EPSG:4326",
            "spatial_resolution": "15 arc-seconds (~500 m)",
            "data_format": "Shapefile (ZIP) / GeoJSON",
            "ground_truth_classification": "CANDIDATE_HYDROLOGICAL_MODEL",
            "validation_status": "CANDIDATE_UNVERIFIED",
            "licence": "CC-BY 4.0 / HydroSHEDS Open License",
            "known_limitations": "Derived from SRTM 15s; not an official Irrigation/Survey Dept river or basin dataset.",
        },
        {
            "dataset_id": "chirps-v3-kalu-ganga",
            "name": "CHIRPS v3.0 Daily (RNL & SAT) and Monthly (Kalu Ganga AOI)",
            "source": "UCSB Climate Hazards Center (CHC)",
            "file_location": [
                "data/raw/chirps_v3/daily_rnl_aoi/",
                "data/raw/chirps_v3/daily_sat_aoi/",
                "data/raw/chirps_v3/monthly_aoi/",
                "data/processed/chirps_v3/",
            ],
            "original_spatial_coverage": "Kalu Ganga padded AOI (79.80E-80.80E, 6.30N-7.05N; 20x15 pixels)",
            "temporal_coverage": "RNL: 1981-01-01 to 2026-10-31; SAT: 1998-01-01 to 2026-10-31; Monthly: 1981-01 to 2026-10",
            "crs": "EPSG:4326",
            "spatial_resolution": "0.05 deg (~5.5 km)",
            "data_format": "NPZ / CSV / JSON",
            "ground_truth_classification": "SATELLITE_AND_REANALYSIS_ESTIMATE",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "Public domain / CC0-equivalent",
            "known_limitations": "Extracted for Kalu Ganga AOI only; pentadal disaggregation.",
        },
        {
            "dataset_id": "worldcover-2021-n06e078-kalu-ganga",
            "name": "ESA WorldCover 2021 v200 (Tile N06E078 + Kalu Ganga AOI)",
            "source": "ESA WorldCover Consortium",
            "file_location": [
                "data/raw/worldcover_2021/ESA_WorldCover_10m_2021_v200_N06E078_Map.tif",
                "data/processed/worldcover_2021/worldcover_2021_v200_kalu_ganga_aoi_epsg4326.tif",
                "data/processed/worldcover_2021/worldcover_2021_kalu_ganga_aoi_class_stats.csv",
            ],
            "original_spatial_coverage": "Tile N06E078 (6N-9N, 78E-81E); clipped to Kalu Ganga AOI (79.90E-80.70E, 6.40N-6.95N)",
            "temporal_coverage": "2021 epoch",
            "crs": "EPSG:4326",
            "spatial_resolution": "10 m (0.000083333 deg)",
            "data_format": "GeoTIFF (COG) / CSV",
            "ground_truth_classification": "SATELLITE_DERIVED_LAND_COVER",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "CC BY 4.0",
            "known_limitations": "Remaining Sri Lanka tiles (N03E078, N06E081, N09E078, N09E081) not yet acquired; conflates natural forest and tea/rubber.",
        },
        {
            "dataset_id": "soilgrids-v2-kalu-ganga",
            "name": "ISRIC SoilGrids 250m v2.0 (Kalu Ganga AOI)",
            "source": "ISRIC World Soil Information (WCS)",
            "file_location": [
                "data/raw/soilgrids/",
                "data/processed/soilgrids/",
            ],
            "original_spatial_coverage": "Kalu Ganga AOI (79.90E-80.70E, 6.40N-6.95N; 244x356)",
            "temporal_coverage": "Static global ML prediction",
            "crs": "EPSG:4326",
            "spatial_resolution": "~250 m (0.00225 deg)",
            "data_format": "GeoTIFF / CSV",
            "ground_truth_classification": "MODEL_PREDICTED_SOIL_PROPERTIES",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "CC BY 4.0",
            "known_limitations": "94 of 129 WCS layers acquired (35 failed upstream); Kalu Ganga AOI only.",
        },
        {
            "dataset_id": "desinventar-ratnapura-kalutara",
            "name": "UNDRR DesInventar Hydro-Meteorological Events (Ratnapura & Kalutara)",
            "source": "UNDRR DesInventar Sendai (countrycode=lka) / DMC Sri Lanka",
            "file_location": [
                "data/raw/desinventar/",
                "data/processed/desinventar/",
            ],
            "original_spatial_coverage": "Ratnapura & Kalutara Districts (2 of 25 districts)",
            "temporal_coverage": "1974-10-01 to 2019-12-31 (2,300 rows)",
            "crs": "Admin DSD + optional EPSG:4326",
            "spatial_resolution": "DSD (ADM3) / sparse point coords",
            "data_format": "XLS (BIFF8) / CSV / JSON",
            "ground_truth_classification": "HISTORICAL_IMPACT_ARCHIVE_NOT_CALIBRATED",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "Open public disaster loss inventory (UNDRR / DMC)",
            "known_limitations": "Only 2 of 25 districts acquired; 2020-2026 missing; 99.43% ungeocoded.",
        },
        {
            "dataset_id": "geology-pangaea-788537",
            "name": "Sri Lanka Geological Reference (PANGAEA 788537)",
            "source": "PANGAEA / Dissanayake & Chandrajith",
            "file_location": [
                "data/raw/geology/",
                "data/processed/geology/",
            ],
            "original_spatial_coverage": "Sri Lanka lithotectonic point/attribute sample",
            "temporal_coverage": "Static",
            "crs": "EPSG:4326",
            "spatial_resolution": "Point samples",
            "data_format": "TAB / ZIP / JSON",
            "ground_truth_classification": "LITERATURE_REFERENCE",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "CC-BY / PANGAEA Open",
            "known_limitations": "Not a full GSMB 1:100,000 geological polygon map.",
        },
        {
            "dataset_id": "open-meteo-weather-db",
            "name": "Local Open-Meteo SQLite Weather Cache",
            "source": "Open-Meteo API",
            "file_location": ["data/weather.db"],
            "original_spatial_coverage": "Kalu Ganga 4 reference stations",
            "temporal_coverage": "Stale at 2026-11-26",
            "crs": "EPSG:4326",
            "spatial_resolution": "~9-11 km NWP grid",
            "data_format": "SQLite",
            "ground_truth_classification": "MODELLED_NWP_NOT_GROUND_TRUTH",
            "validation_status": "VERIFIED_WITH_LIMITATIONS",
            "licence": "CC BY 4.0",
            "known_limitations": "Covers 4 Kalu Ganga stations only; stale.",
        },
    ]

    for ds in existing_datasets:
        total_sz = 0
        file_hashes = []
        for loc in ds["file_location"]:
            p = REPO_ROOT / loc
            if p.is_file():
                sz = p.stat().st_size
                total_sz += sz
                file_hashes.append({"path": loc, "size_bytes": sz, "sha256": compute_sha256(p)})
            elif p.is_dir():
                files = [f for f in p.rglob("*") if f.is_file()]
                sz = sum(f.stat().st_size for f in files)
                total_sz += sz
                file_hashes.append({"dir": loc, "file_count": len(files), "size_bytes": sz})
        ds["total_size_bytes"] = total_sz
        ds["file_checks"] = file_hashes
    return existing_datasets


def main() -> None:
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_directory_summary": summarize_directory_files(),
        "manifests": inspect_manifests(),
        "download_scripts": list_download_scripts(),
        "weather_db": inspect_weather_db(),
        "logical_datasets": build_logical_dataset_inventory(),
    }
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    s = report["data_directory_summary"]
    print(f"Phase 1 inventory written to {OUT_PATH.relative_to(REPO_ROOT).as_posix()}")
    print(f"Total files: {s['total_files']} | Total size: {s['total_mb']} MB")
    print(f"Counts: {json.dumps(s['counts'])}")


if __name__ == "__main__":
    main()
