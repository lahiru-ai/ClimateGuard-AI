"""
Fetch genuine OpenStreetMap (ODbL) river geometries within the Kalu Ganga AOI
via Overpass API. Stores raw Overpass response separately from processed GeoJSON.

IMPORTANT:
- OpenStreetMap is community-mapped open data (ODbL), NOT an official
  Sri Lanka Irrigation Department or Survey Department hydrographic dataset.
"""

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import urllib.parse
import urllib.request

from backend.config import GEO_DIR, KALU_GANGA_BBOX

RIVERS_DIR = GEO_DIR / "rivers"
RAW_DIR = RIVERS_DIR / "raw"
RAW_FILE = RAW_DIR / "osm_overpass_kalu_ganga_rivers.json"
OUT_GEOJSON = RIVERS_DIR / "kalu_ganga_osm_rivers.geojson"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
COLOMBO_TZ = timezone(timedelta(hours=5, minutes=30))


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    bbox = f"{KALU_GANGA_BBOX.min_lat},{KALU_GANGA_BBOX.min_lon},{KALU_GANGA_BBOX.max_lat},{KALU_GANGA_BBOX.max_lon}"
    query = f'[out:json][timeout:30];(way["waterway"="river"]({bbox}););out geom;'
    payload = urllib.parse.urlencode({"data": query}).encode("utf-8")

    req = urllib.request.Request(
        OVERPASS_URL,
        data=payload,
        headers={"User-Agent": "ClimateGuard-AI/1.0 (Research-Prototype)"},
    )
    with urllib.request.urlopen(req, timeout=35) as resp:
        raw_bytes = resp.read()

    RAW_FILE.write_bytes(raw_bytes)
    data = json.loads(raw_bytes.decode("utf-8"))
    elements = data.get("elements", [])

    features = []
    for el in elements:
        if el.get("type") != "way":
            continue
        geom = el.get("geometry") or []
        coords = [[float(pt["lon"]), float(pt["lat"])] for pt in geom if "lon" in pt and "lat" in pt]
        if len(coords) < 2:
            continue
        tags = el.get("tags") or {}
        features.append({
            "type": "Feature",
            "properties": {
                "source_id": f"osm_way_{el['id']}",
                "osm_id": el["id"],
                "name": tags.get("name") or tags.get("name:en") or "Unnamed river segment",
                "waterway": tags.get("waterway", "river"),
                "data_source": "OpenStreetMap Overpass API (ODbL, community-mapped)",
                "is_official_government_data": False,
            },
            "geometry": {
                "type": "LineString",
                "coordinates": coords,
            },
        })

    fc = {
        "type": "FeatureCollection",
        "name": "KaluGangaOSMRivers",
        "metadata": {
            "source": "OpenStreetMap Overpass API (ODbL)",
            "is_official_government_data": False,
            "crs": "EPSG:4326",
            "bbox_wgs84": [
                KALU_GANGA_BBOX.min_lon,
                KALU_GANGA_BBOX.min_lat,
                KALU_GANGA_BBOX.max_lon,
                KALU_GANGA_BBOX.max_lat,
            ],
            "retrieved_at": datetime.now(COLOMBO_TZ).isoformat(),
            "feature_count": len(features),
        },
        "features": features,
    }
    OUT_GEOJSON.write_text(json.dumps(fc, indent=2), encoding="utf-8")
    print(f"RETRIEVED: {len(elements)} elements -> {len(features)} valid LineStrings saved to {OUT_GEOJSON}")


if __name__ == "__main__":
    main()
