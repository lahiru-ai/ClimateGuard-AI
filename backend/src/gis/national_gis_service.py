"""
ClimateGuard AI - National Sri Lanka GIS & Geographic Coverage Service

Serves verified national administrative boundaries (ADM0, ADM2 25 Districts),
the geographic coverage registry, and honest river-basin availability metadata
without extrapolating Kalu Ganga-only datasets across Sri Lanka.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DATA_DIR, GEO_DIR, KALU_GANGA_BBOX

NATIONAL_BOUNDARY_PATH = GEO_DIR / "boundaries" / "lka_admin0_simplified.geojson"
DISTRICTS_BOUNDARY_PATH = GEO_DIR / "boundaries" / "lka_admin2_simplified.geojson"
COVERAGE_REGISTRY_PATH = DATA_DIR / "manifests" / "geographic-coverage-registry.json"
CANDIDATE_WATERSHED_PATH = GEO_DIR / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"

DESINVENTAR_DISTRICTS = {"Ratnapura", "Kalutara"}
KALU_GANGA_CORE_DISTRICTS = {"Ratnapura", "Kalutara"}


def _geom_bbox(geom: Dict[str, Any]) -> List[float]:
    coords: List[List[float]] = []
    gtype = geom.get("type")
    raw = geom.get("coordinates") or []
    if gtype == "Polygon":
        for ring in raw:
            coords.extend(ring)
    elif gtype == "MultiPolygon":
        for poly in raw:
            for ring in poly:
                coords.extend(ring)
    if not coords:
        return [79.5, 5.9, 81.9, 9.85]
    lons = [p[0] for p in coords]
    lats = [p[1] for p in coords]
    return [round(min(lons), 5), round(min(lats), 5), round(max(lons), 5), round(max(lats), 5)]


def _bboxes_overlap(b: List[float]) -> bool:
    return not (
        b[2] < KALU_GANGA_BBOX.min_lon
        or b[0] > KALU_GANGA_BBOX.max_lon
        or b[3] < KALU_GANGA_BBOX.min_lat
        or b[1] > KALU_GANGA_BBOX.max_lat
    )


class NationalGISService:
    """Read-only service for Sri Lanka national boundaries, districts, basins, and coverage registry."""

    def __init__(self) -> None:
        self._national_cache: Optional[Dict[str, Any]] = None
        self._districts_cache: Optional[Dict[str, Any]] = None
        self._registry_cache: Optional[Dict[str, Any]] = None

    def get_coverage_registry(self) -> Dict[str, Any]:
        if self._registry_cache is None:
            if not COVERAGE_REGISTRY_PATH.is_file():
                return {"registry_id": "missing", "datasets": []}
            self._registry_cache = json.loads(
                COVERAGE_REGISTRY_PATH.read_text(encoding="utf-8")
            )
        return self._registry_cache

    def get_national_boundary(self) -> Dict[str, Any]:
        if self._national_cache is None:
            fc = json.loads(NATIONAL_BOUNDARY_PATH.read_text(encoding="utf-8"))
            self._national_cache = {
                "scope": "national",
                "country": "Sri Lanka",
                "crs": "EPSG:4326",
                "source": "Survey Department of Sri Lanka via HDX COD-AB (cod-ab-lka)",
                "boundary_type": "official_administrative_national_boundary",
                "is_watershed_boundary": False,
                "default_viewport": {
                    "center": [7.87, 80.7],
                    "bounds": [[5.85, 79.45], [9.9, 81.95]],
                },
                "feature_collection": fc,
            }
        return self._national_cache

    def get_districts(self, district: Optional[str] = None) -> Dict[str, Any]:
        if self._districts_cache is None:
            fc = json.loads(DISTRICTS_BOUNDARY_PATH.read_text(encoding="utf-8"))
            enriched_features: List[Dict[str, Any]] = []
            for ft in fc.get("features", []):
                p = dict(ft.get("properties") or {})
                name = str(p.get("adm2_name") or "")
                bbox = _geom_bbox(ft.get("geometry") or {})
                in_kalu_core = name in KALU_GANGA_CORE_DISTRICTS
                has_desinv = name in DESINVENTAR_DISTRICTS
                has_dem_overlap = in_kalu_core and _bboxes_overlap(bbox)
                p.update(
                    {
                        "bbox": bbox,
                        "boundary_type": "administrative_district_not_watershed",
                        "has_local_dem_coverage": has_dem_overlap,
                        "has_local_chirps_coverage": has_dem_overlap,
                        "has_local_desinventar_coverage": has_desinv,
                        "has_live_nwp_weather": True,
                        "research_area_status": (
                            "kalu_ganga_research_area"
                            if in_kalu_core
                            else "regional_exploratory_weather_only"
                        ),
                        "limitations": (
                            "Partial Kalu Ganga DEM/CHIRPS AOI and 1974-2019 DesInventar coverage; district boundary crosses watershed divides."
                            if in_kalu_core
                            else "Open-Meteo NWP weather only; local DEM, CHIRPS, HydroSHEDS, and DesInventar are NOT available for this district."
                        ),
                    }
                )
                enriched_features.append(
                    {
                        "type": "Feature",
                        "properties": p,
                        "geometry": ft.get("geometry"),
                    }
                )
            self._districts_cache = {
                "scope": "national_districts",
                "crs": "EPSG:4326",
                "source": "Survey Department of Sri Lanka via HDX COD-AB (cod-ab-lka, ADM2)",
                "boundary_type": "administrative_boundary_not_watershed",
                "total_districts": len(enriched_features),
                "features": enriched_features,
            }

        if district:
            q = district.strip().lower()
            matched = [
                ft
                for ft in self._districts_cache["features"]
                if str(ft["properties"].get("adm2_name", "")).lower() == q
                or str(ft["properties"].get("adm2_pcode", "")).lower() == q
            ]
            if not matched:
                raise KeyError(f"Unknown Sri Lankan district '{district}'.")
            return {
                **self._districts_cache,
                "filtered_district": district,
                "total_districts": len(matched),
                "features": matched,
            }
        return self._districts_cache

    def get_basins(self, basin_id: Optional[str] = None) -> Dict[str, Any]:
        basins = [
            {
                "basin_id": "kalu_ganga_candidate",
                "basin_name": "Kalu Ganga Basin (Candidate HydroBASINS L08)",
                "coverage_scope": "kalu_ganga_only",
                "is_official_watershed": False,
                "boundary_provenance": "HydroSHEDS HydroBASINS L08 (MAIN_BAS=4080049010, candidate_unverified)",
                "intersects_districts": ["Ratnapura", "Kalutara"],
                "available_local_datasets": [
                    "Copernicus DEM GLO-30 (~30.8 m)",
                    "HydroSHEDS HydroRIVERS & HydroBASINS (candidate_unverified)",
                    "CHIRPS v3.0 Daily rnl/sat & Monthly (0.05 deg)",
                    "ESA WorldCover 2021 (10 m)",
                    "ISRIC SoilGrids 250m (94/129 WCS layers)",
                ],
                "bounds": [[6.4, 79.9], [6.95, 80.7]],
                "center": [6.67, 80.3],
                "limitations": (
                    "Candidate global watershed only (NOT official Survey/Irrigation Dept boundary). "
                    "National river-basin boundaries for other Sri Lankan basins (e.g. Mahaweli, Kelani, Nilwala) are NOT acquired locally."
                ),
            }
        ]
        if basin_id:
            q = basin_id.strip().lower()
            matched = [b for b in basins if b["basin_id"].lower() == q]
            if not matched:
                raise KeyError(
                    f"Basin '{basin_id}' is not available locally. Only 'kalu_ganga_candidate' is acquired."
                )
            basins = matched

        return {
            "scope": "river_basins",
            "national_basins_available": False,
            "missing_national_basins_note": (
                "Only the Kalu Ganga candidate watershed is available locally; national Sri Lankan river-basin "
                "polygons require authoritative Survey/Irrigation Dept GIS."
            ),
            "basins": basins,
        }


national_gis_service = NationalGISService()
