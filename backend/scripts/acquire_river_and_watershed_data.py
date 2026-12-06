"""
Download original HydroRIVERS v1.0 Asia, HydroBASINS v1.c Level 08 Asia,
and Geofabrik Sri Lanka OSM extracts into raw/ directories.
"""

from pathlib import Path
import urllib.request

from backend.config import GEO_DIR

RIVERS_RAW = GEO_DIR / "rivers" / "raw"
WATERSHEDS_RAW = GEO_DIR / "watersheds" / "raw"
RIVERS_RAW.mkdir(parents=True, exist_ok=True)
WATERSHEDS_RAW.mkdir(parents=True, exist_ok=True)


def download(url: str, dest: Path, headers: dict) -> bool:
    if dest.exists() and dest.stat().st_size > 10000:
        print(f"CACHED: {dest.name} ({dest.stat().st_size} bytes)")
        return True
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        dest.write_bytes(data)
        print(f"DOWNLOADED: {dest.name} ({len(data)} bytes)")
        return True
    except Exception as exc:
        print(f"FAILED: {url} -> {exc}")
        return False


def main() -> None:
    hydro_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://www.hydrosheds.org/",
    }
    download(
        "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip",
        RIVERS_RAW / "HydroRIVERS_v10_as_shp.zip",
        hydro_headers,
    )
    download(
        "https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip",
        WATERSHEDS_RAW / "hybas_as_lev08_v1c.zip",
        hydro_headers,
    )

    geo_headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    # Prefer GeoPackage if available, otherwise Shapefile extract
    if not download(
        "https://download.geofabrik.de/asia/sri-lanka-latest-free.gpkg.zip",
        RIVERS_RAW / "sri-lanka-latest-free.gpkg.zip",
        geo_headers,
    ):
        download(
            "https://download.geofabrik.de/asia/sri-lanka-latest-free.shp.zip",
            RIVERS_RAW / "sri-lanka-latest-free.shp.zip",
            geo_headers,
        )


if __name__ == "__main__":
    main()
