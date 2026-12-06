"""Phase 2B: National Sri Lanka HydroSHEDS Rivers & Watersheds Extraction & Topology QA.

Uses the existing raw Asia HydroSHEDS v1.0 / v1.c shapefiles already stored in
`data/geo/rivers/raw/` and `data/geo/watersheds/raw/` (avoiding duplicate downloads)
and extracts all features intersecting Sri Lanka ADM0 (`lka_admin0.geojson`) into:
- `data/processed/national/hydrology/sri_lanka_rivers.geojson`
- `data/processed/national/hydrology/sri_lanka_watersheds.geojson`

Preserves all original HydroSHEDS IDs and attributes, keeps Kalu Ganga candidate
datasets intact, and records topology & geometry validation in
`data/manifests/national-hydrology-manifest.json`.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import compute_sha256  # noqa: E402
from gis_pure_utils import bboxes_intersect, geometry_bbox, point_in_geometry  # noqa: E402
from inspect_hydrosheds_candidates import iter_shp_records, read_dbf  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
ADM0_PATH = REPO_ROOT / "data" / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"
HYDRORIVERS_SHP = REPO_ROOT / "data" / "geo" / "rivers" / "raw" / "hydrorivers_v10_as" / "HydroRIVERS_v10_as_shp" / "HydroRIVERS_v10_as.shp"
HYDROBASINS_SHP = REPO_ROOT / "data" / "geo" / "watersheds" / "raw" / "hybas_as_lev08_v1c" / "hybas_as_lev08_v1c.shp"

OUT_DIR = REPO_ROOT / "data" / "processed" / "national" / "hydrology"
OUT_RIVERS = OUT_DIR / "sri_lanka_rivers.geojson"
OUT_WATERSHEDS = OUT_DIR / "sri_lanka_watersheds.geojson"
MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "national-hydrology-manifest.json"

# Sri Lanka outer bbox (with tiny coastal margin for estuaries)
LKA_FILTER_BBOX = (79.45, 5.85, 81.95, 9.90)


def _sample_points_intersect_adm0(coords: list[list[float]], adm0_geom: dict[str, Any]) -> bool:
    if not coords:
        return False
    step = max(1, len(coords) // 10)
    for pt in coords[::step]:
        if point_in_geometry(pt[0], pt[1], adm0_geom):
            return True
    return point_in_geometry(coords[-1][0], coords[-1][1], adm0_geom)


def extract_rivers(adm0_geom: dict[str, Any]) -> dict[str, Any]:
    _, rows = read_dbf(HYDRORIVERS_SHP.with_suffix(".dbf"))
    features: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    main_rivs: Counter[int] = Counter()

    for idx, rbbox, geom in iter_shp_records(HYDRORIVERS_SHP):
        if geom is None or rbbox is None:
            continue
        if not bboxes_intersect(tuple(rbbox), LKA_FILTER_BBOX):
            continue
        props = rows[idx]
        if props is None:
            continue
        _stype, rings = geom
        if not rings or not rings[0]:
            continue
        if not any(_sample_points_intersect_adm0(ring, adm0_geom) for ring in rings):
            continue

        hyriv_id = int(props["HYRIV_ID"])
        if hyriv_id in seen_ids:
            continue
        seen_ids.add(hyriv_id)
        main_rivs[int(props["MAIN_RIV"])] += 1

        geometry = (
            {"type": "LineString", "coordinates": rings[0]}
            if len(rings) == 1
            else {"type": "MultiLineString", "coordinates": rings}
        )
        features.append({
            "type": "Feature",
            "properties": {
                **props,
                "source_id": str(hyriv_id),
                "data_provenance": "hydrosheds_candidate",
                "is_official_government_data": False,
                "is_verified_river_geometry": False,
                "source_resolution": "15 arc-seconds (~500 m)",
            },
            "geometry": geometry,
        })

    outlets = [f["properties"]["HYRIV_ID"] for f in features if f["properties"]["NEXT_DOWN"] == 0]
    unconnected = [
        f["properties"]["HYRIV_ID"]
        for f in features
        if f["properties"]["NEXT_DOWN"] != 0 and f["properties"]["NEXT_DOWN"] not in seen_ids
    ]
    total_len_km = sum(float(f["properties"].get("LENGTH_KM") or 0.0) for f in features)

    fc = {
        "type": "FeatureCollection",
        "name": "SriLankaHydroRIVERSCandidate",
        "metadata": {
            "data_provenance": "hydrosheds_candidate",
            "source": "HydroSHEDS HydroRIVERS v1.0 (WWF / Lehner & Grill, 2013)",
            "license": "CC-BY 4.0 / HydroSHEDS Open License",
            "is_official_government_data": False,
            "is_verified_river_geometry": False,
            "crs": "EPSG:4326",
            "source_resolution": "15 arc-seconds (~500 m)",
            "feature_count": len(features),
            "unique_main_riv_basins": len(main_rivs),
            "outlet_segments_count": len(outlets),
            "unconnected_segments_count": len(unconnected),
            "total_length_km": round(total_len_km, 2),
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "features": features,
    }
    OUT_RIVERS.parent.mkdir(parents=True, exist_ok=True)
    OUT_RIVERS.write_text(json.dumps(fc), encoding="utf-8")
    return fc["metadata"]


def _ring_is_closed(ring: list[list[float]]) -> bool:
    return len(ring) >= 4 and ring[0][0] == ring[-1][0] and ring[0][1] == ring[-1][1]


def extract_watersheds(adm0_geom: dict[str, Any]) -> dict[str, Any]:
    _, rows = read_dbf(HYDROBASINS_SHP.with_suffix(".dbf"))
    features: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    main_basins: Counter[int] = Counter()
    unclosed_rings = 0

    for idx, rbbox, geom in iter_shp_records(HYDROBASINS_SHP):
        if geom is None or rbbox is None:
            continue
        if not bboxes_intersect(tuple(rbbox), LKA_FILTER_BBOX):
            continue
        props = rows[idx]
        if props is None:
            continue
        _stype, rings = geom
        if not rings or not rings[0]:
            continue
        if not any(_sample_points_intersect_adm0(ring, adm0_geom) for ring in rings):
            continue

        hybas_id = int(props["HYBAS_ID"])
        if hybas_id in seen_ids:
            continue
        seen_ids.add(hybas_id)
        main_basins[int(props["MAIN_BAS"])] += 1

        for r in rings:
            if not _ring_is_closed(r):
                unclosed_rings += 1

        geometry = (
            {"type": "Polygon", "coordinates": [rings[0]]}
            if len(rings) == 1
            else {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}
        )
        features.append({
            "type": "Feature",
            "properties": {
                **props,
                "source_id": str(hybas_id),
                "data_provenance": "hydrosheds_candidate",
                "is_official_government_data": False,
                "is_verified_boundary": False,
                "source_resolution": "15 arc-seconds (~500 m), Pfafstetter Level 08",
            },
            "geometry": geometry,
        })

    total_sub_area = sum(float(f["properties"].get("SUB_AREA") or 0.0) for f in features)
    fc = {
        "type": "FeatureCollection",
        "name": "SriLankaHydroBASINSL08Candidate",
        "metadata": {
            "data_provenance": "hydrosheds_candidate",
            "source": "HydroSHEDS HydroBASINS v1.c Level 08 (WWF / Lehner & Grill, 2013)",
            "license": "CC-BY 4.0 / HydroSHEDS Open License",
            "is_official_government_data": False,
            "is_verified_boundary": False,
            "crs": "EPSG:4326",
            "source_resolution": "15 arc-seconds (~500 m), Level 08",
            "feature_count": len(features),
            "unique_main_basins": len(main_basins),
            "total_sub_area_km2": round(total_sub_area, 2),
            "unclosed_rings": unclosed_rings,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "features": features,
    }
    OUT_WATERSHEDS.parent.mkdir(parents=True, exist_ok=True)
    OUT_WATERSHEDS.write_text(json.dumps(fc), encoding="utf-8")
    return fc["metadata"]


def main() -> None:
    adm0 = json.loads(ADM0_PATH.read_text(encoding="utf-8"))
    adm0_geom = adm0["features"][0]["geometry"]

    print("Extracting national Sri Lanka HydroRIVERS v1.0...", flush=True)
    riv_meta = extract_rivers(adm0_geom)
    print(f"Rivers: {riv_meta}", flush=True)

    print("Extracting national Sri Lanka HydroBASINS v1.c L08...", flush=True)
    bas_meta = extract_watersheds(adm0_geom)
    print(f"Watersheds: {bas_meta}", flush=True)

    manifest = {
        "dataset_id": "hydrosheds-national-sri-lanka-candidate",
        "dataset_title": "HydroSHEDS HydroRIVERS v1.0 & HydroBASINS v1.c L08 (Sri Lanka Candidate)",
        "publisher": "WWF / HydroSHEDS (Lehner & Grill, 2013)",
        "official_source_url": "https://www.hydrosheds.org/",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "license": "CC-BY 4.0 / HydroSHEDS Open License",
        "crs": "EPSG:4326",
        "raw_sources_reused": [
            {
                "path": HYDRORIVERS_SHP.relative_to(REPO_ROOT).as_posix(),
                "sha256": compute_sha256(HYDRORIVERS_SHP),
            },
            {
                "path": HYDROBASINS_SHP.relative_to(REPO_ROOT).as_posix(),
                "sha256": compute_sha256(HYDROBASINS_SHP),
            },
        ],
        "processed_products": [
            {
                "path": OUT_RIVERS.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_RIVERS.stat().st_size,
                "sha256": compute_sha256(OUT_RIVERS),
                "metadata": riv_meta,
            },
            {
                "path": OUT_WATERSHEDS.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": OUT_WATERSHEDS.stat().st_size,
                "sha256": compute_sha256(OUT_WATERSHEDS),
                "metadata": bas_meta,
            },
        ],
        "scientific_caveats": [
            "Candidate hydrological model derived from SRTM 15s (~500 m), NOT official Survey/Irrigation Dept boundaries.",
            "Kalu Ganga candidate GeoJSONs remain preserved unchanged.",
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE. Manifest written to {MANIFEST_PATH.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
