"""
Extract approved HydroSHEDS candidate layers from unchanged raw shapefiles:
- HydroRIVERS v1.0 MAIN_RIV = 41407423 (403 segments) -> data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson
- HydroBASINS v1.c L08 MAIN_BAS = 4080049010 (9 sub-basins) -> data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson

Preserves all original feature IDs, attributes, CRS (EPSG:4326), and licensing.
Does NOT invent river names or promote to officially verified government data.
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, List

from backend.config import GEO_DIR
from backend.scripts.inspect_hydrosheds_candidates import iter_shp_records, read_dbf
from backend.src.data.open_meteo_collector import COLOMBO_TZ


def main() -> None:
    now_iso = datetime.now(COLOMBO_TZ).isoformat()

    # 1. HydroRIVERS MAIN_RIV = 41407423
    hr_shp = next((GEO_DIR / "rivers" / "raw" / "hydrorivers_v10_as").rglob("*.shp"))
    _, hr_rows = read_dbf(hr_shp.with_suffix(".dbf"))

    river_features: List[Dict[str, Any]] = []
    seen_hyriv_ids: set[int] = set()
    for idx, _bbox, geom in iter_shp_records(hr_shp):
        props = hr_rows[idx]
        if props is None or props.get("MAIN_RIV") != 41407423 or geom is None:
            continue
        hyriv_id = int(props["HYRIV_ID"])
        if hyriv_id in seen_hyriv_ids:
            continue
        seen_hyriv_ids.add(hyriv_id)
        _stype, rings = geom
        geometry = (
            {"type": "LineString", "coordinates": rings[0]}
            if len(rings) == 1
            else {"type": "MultiLineString", "coordinates": rings}
        )
        river_features.append({
            "type": "Feature",
            "properties": {
                **props,
                "source_id": str(hyriv_id),
                "name": None,
                "data_provenance": "hydrosheds_candidate",
                "is_official_government_data": False,
                "is_verified_river_geometry": False,
                "source_resolution": "approximately 500m",
            },
            "geometry": geometry,
        })

    # Validate connectivity within extracted 403-segment network
    outlets = [f["properties"]["HYRIV_ID"] for f in river_features if f["properties"]["NEXT_DOWN"] == 0]
    unconnected = [
        f["properties"]["HYRIV_ID"]
        for f in river_features
        if f["properties"]["NEXT_DOWN"] != 0 and f["properties"]["NEXT_DOWN"] not in seen_hyriv_ids
    ]

    rivers_out = GEO_DIR / "rivers" / "kalu_ganga_hydrorivers_candidate.geojson"
    rivers_out.parent.mkdir(parents=True, exist_ok=True)
    rivers_fc = {
        "type": "FeatureCollection",
        "name": "KaluGangaHydroRIVERSCandidate",
        "metadata": {
            "data_provenance": "hydrosheds_candidate",
            "source": "HydroSHEDS HydroRIVERS v1.0 (WWF / Lehner & Grill, 2013)",
            "license": "CC-BY 4.0 / HydroSHEDS Open License",
            "is_official_government_data": False,
            "is_verified_river_geometry": False,
            "source_resolution": "approximately 500m",
            "crs": "EPSG:4326",
            "main_riv": 41407423,
            "outlet_hyriv_ids": outlets,
            "unconnected_segments_count": len(unconnected),
            "feature_count": len(river_features),
            "is_synthetic": False,
            "processed_at": now_iso,
        },
        "features": river_features,
    }
    rivers_out.write_text(json.dumps(rivers_fc, indent=2), encoding="utf-8")
    print(f"RIVERS SAVED: {rivers_out.name} features={len(river_features)} outlets={outlets} unconnected={len(unconnected)}")

    # 2. HydroBASINS MAIN_BAS = 4080049010
    hb_shp = next((GEO_DIR / "watersheds" / "raw" / "hybas_as_lev08_v1c").rglob("*.shp"))
    _, hb_rows = read_dbf(hb_shp.with_suffix(".dbf"))

    basin_features: List[Dict[str, Any]] = []
    seen_hybas_ids: set[int] = set()
    for idx, _bbox, geom in iter_shp_records(hb_shp):
        props = hb_rows[idx]
        if props is None or props.get("MAIN_BAS") != 4080049010 or geom is None:
            continue
        hybas_id = int(props["HYBAS_ID"])
        if hybas_id in seen_hybas_ids:
            continue
        seen_hybas_ids.add(hybas_id)
        _stype, rings = geom
        geometry = (
            {"type": "Polygon", "coordinates": [rings[0]]}
            if len(rings) == 1
            else {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}
        )
        basin_features.append({
            "type": "Feature",
            "properties": {
                **props,
                "source_id": str(hybas_id),
                "data_provenance": "hydrosheds_candidate",
                "is_official_government_data": False,
                "is_verified_watershed": False,
                "source_resolution": "15 arc-second (~500m)",
            },
            "geometry": geometry,
        })

    basin_outlets = [f["properties"]["HYBAS_ID"] for f in basin_features if f["properties"]["NEXT_DOWN"] == 0]
    total_sub_area = round(sum(float(f["properties"]["SUB_AREA"] or 0.0) for f in basin_features), 2)

    basins_out = GEO_DIR / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"
    basins_out.parent.mkdir(parents=True, exist_ok=True)
    basins_fc = {
        "type": "FeatureCollection",
        "name": "KaluGangaHydroBASINSL08Candidate",
        "metadata": {
            "data_provenance": "hydrosheds_candidate",
            "source": "HydroSHEDS HydroBASINS v1.c Level 08 (WWF / Lehner & Grill, 2013)",
            "license": "CC-BY 4.0 / HydroSHEDS Open License",
            "is_official_government_data": False,
            "is_verified_watershed": False,
            "source_resolution": "15 arc-second (~500m)",
            "crs": "EPSG:4326",
            "main_bas": 4080049010,
            "outlet_hybas_ids": basin_outlets,
            "total_sub_area_km2": total_sub_area,
            "feature_count": len(basin_features),
            "is_synthetic": False,
            "processed_at": now_iso,
        },
        "features": basin_features,
    }
    basins_out.write_text(json.dumps(basins_fc, indent=2), encoding="utf-8")
    print(f"WATERSHEDS SAVED: {basins_out.name} features={len(basin_features)} outlets={basin_outlets} sub_area={total_sub_area}km2")


if __name__ == "__main__":
    main()
