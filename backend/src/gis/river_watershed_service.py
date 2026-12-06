"""
ClimateGuard AI - River Network & Watershed Intelligence Service
Validates, projects (WGS84 EPSG:4326 -> UTM Zone 44N EPSG:32644), clips, and computes
river proximity from genuine river network and watershed GeoJSON datasets.

IMPORTANT:
- Never fabricates river lines or watershed boundaries.
- Never promotes the schematic ElevationService.KALU_GANGA_MAIN_STEM polyline to verified status.
- Never treats the approximate Kalu Ganga AOI as an official hydrological watershed.
- Never snaps or alters original source river geometries.
"""

from __future__ import annotations

from datetime import datetime
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.config import GEO_DIR, KALU_GANGA_BBOX, KEY_MONITORING_STATIONS
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.gis.study_area_validator import StudyAreaValidator

DEFAULT_RIVERS_DIR = GEO_DIR / "rivers"
DEFAULT_WATERSHEDS_DIR = GEO_DIR / "watersheds"


def wgs84_to_utm44n(lon_deg: float, lat_deg: float) -> Tuple[float, float]:
    """
    Project WGS84 (EPSG:4326) coordinates to UTM Zone 44N (EPSG:32644, metres)
    using Snyder/WGS84 Transverse Mercator series (central meridian 81 deg E).
    """
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996
    lon0 = math.radians(81.0)

    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)

    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    tan_lat = math.tan(lat)

    N = a / math.sqrt(1.0 - e2 * sin_lat * sin_lat)
    T = tan_lat * tan_lat
    C = ep2 * cos_lat * cos_lat
    A = cos_lat * (lon - lon0)

    M = a * (
        (1.0 - e2 / 4.0 - 3.0 * e2**2 / 64.0 - 5.0 * e2**3 / 256.0) * lat
        - (3.0 * e2 / 8.0 + 3.0 * e2**2 / 32.0 + 45.0 * e2**3 / 1024.0) * math.sin(2.0 * lat)
        + (15.0 * e2**2 / 256.0 + 45.0 * e2**3 / 1024.0) * math.sin(4.0 * lat)
        - (35.0 * e2**3 / 3072.0) * math.sin(6.0 * lat)
    )

    easting = 500000.0 + k0 * N * (
        A
        + (1.0 - T + C) * (A**3) / 6.0
        + (5.0 - 18.0 * T + T * T + 72.0 * C - 58.0 * ep2) * (A**5) / 120.0
    )
    northing = k0 * (
        M
        + N
        * tan_lat
        * (
            (A * A) / 2.0
            + (5.0 - T + 9.0 * C + 4.0 * C * C) * (A**4) / 24.0
            + (61.0 - 58.0 * T + T * T + 600.0 * C - 330.0 * ep2) * (A**6) / 720.0
        )
    )
    return easting, northing


def _point_to_segment_m(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    dx = bx - ax
    dy = by - ay
    seg_sq = dx * dx + dy * dy
    if seg_sq == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class RiverWatershedService:
    """Manages genuine river network and watershed boundary discovery, validation, and proximity."""

    def __init__(
        self,
        rivers_dir: Optional[Path] = None,
        watersheds_dir: Optional[Path] = None,
        study_area_validator: Optional[StudyAreaValidator] = None,
    ):
        self.rivers_dir = Path(rivers_dir) if rivers_dir else DEFAULT_RIVERS_DIR
        self.watersheds_dir = Path(watersheds_dir) if watersheds_dir else DEFAULT_WATERSHEDS_DIR
        self.study_area_validator = study_area_validator or StudyAreaValidator()
        self._cached_utm_lines: Optional[List[Tuple[str, Optional[str], List[Tuple[float, float]]]]] = None
        self._cached_river_meta: Optional[Dict[str, Any]] = None

    def _discover_geojson_files(self, directory: Path) -> List[Path]:
        if not directory.exists():
            return []
        return [
            p
            for p in sorted(directory.iterdir())
            if p.is_file() and p.suffix.lower() in {".geojson", ".json"}
        ]

    def _clean_linestring(
        self, coords: List[Any]
    ) -> Tuple[Optional[List[List[float]]], int]:
        """Validate WGS84 coordinates and deduplicate consecutive identical vertices."""
        if not isinstance(coords, list) or len(coords) < 2:
            return None, 0
        cleaned: List[List[float]] = []
        dups = 0
        for pt in coords:
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                return None, dups
            lon, lat = float(pt[0]), float(pt[1])
            if (
                math.isnan(lon)
                or math.isnan(lat)
                or not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0)
            ):
                return None, dups
            if cleaned and cleaned[-1][0] == lon and cleaned[-1][1] == lat:
                dups += 1
                continue
            cleaned.append([lon, lat])
        if len(cleaned) < 2:
            return None, dups
        return cleaned, dups

    def _overlaps_aoi(self, coords: List[List[float]]) -> bool:
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        return not (
            max(lons) < KALU_GANGA_BBOX.min_lon
            or min(lons) > KALU_GANGA_BBOX.max_lon
            or max(lats) < KALU_GANGA_BBOX.min_lat
            or min(lats) > KALU_GANGA_BBOX.max_lat
        )

    def get_watershed_status(
        self, allow_synthetic_for_testing: bool = False
    ) -> Dict[str, Any]:
        """
        Inspect watersheds_dir for authoritative or candidate watershed boundaries.
        Retains watershed_boundary_verified=False unless official verified data exists.
        """
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        files = self._discover_geojson_files(self.watersheds_dir)

        candidate_ws: Optional[Dict[str, Any]] = None
        for wf in files:
            try:
                raw = json.loads(wf.read_text(encoding="utf-8"))
                meta = raw.get("metadata") or {}
                if meta.get("is_synthetic") and not allow_synthetic_for_testing:
                    continue
                is_official = bool(meta.get("is_official_government_data", False))
                is_verified = bool(meta.get("is_verified_watershed", False))
                provenance = str(
                    meta.get("data_provenance")
                    or ("government_verified" if (is_official and is_verified) else "hydrosheds_candidate")
                )
                features = raw.get("features") or []
                total_sub_area = round(
                    sum(float((f.get("properties") or {}).get("SUB_AREA") or 0.0) for f in features),
                    2,
                )

                if is_official and is_verified:
                    report = self.study_area_validator.validate_geojson_file(wf)
                    if report.is_valid_geometry:
                        return {
                            "watershed_boundary_verified": True,
                            "candidate_watershed_available": False,
                            "data_provenance": "government_verified",
                            "data_source": report.provenance_source,
                            "file_name": wf.name,
                            "crs": report.crs,
                            "area_km2": report.area_km2,
                            "bounding_box_wgs84": list(report.bounding_box_wgs84),
                            "is_official_government_data": True,
                            "is_synthetic": bool(meta.get("is_synthetic", False)),
                            "processing_timestamp": now_iso,
                            "missing_reasons": [],
                            "candidate_watershed": None,
                        }

                if candidate_ws is None and features:
                    candidate_ws = {
                        "data_provenance": provenance,
                        "data_source": str(meta.get("source") or wf.name),
                        "license": str(meta.get("license") or "CC-BY 4.0 / HydroSHEDS Open License"),
                        "file_name": wf.name,
                        "crs": str(meta.get("crs") or "EPSG:4326"),
                        "source_resolution": str(meta.get("source_resolution") or "15 arc-second (~500m)"),
                        "main_bas": meta.get("main_bas"),
                        "outlet_hybas_ids": meta.get("outlet_hybas_ids", []),
                        "sub_basin_count": len(features),
                        "total_sub_area_km2": total_sub_area,
                        "is_official_government_data": False,
                        "is_verified_watershed": False,
                        "is_synthetic": bool(meta.get("is_synthetic", False)),
                        "geojson": {
                            "type": "FeatureCollection",
                            "features": features,
                        },
                    }
            except Exception:
                continue

        return {
            "watershed_boundary_verified": False,
            "candidate_watershed_available": candidate_ws is not None,
            "data_provenance": "schematic_placeholder",
            "data_source": "APPROXIMATE_SCHEMATIC_AOI_PLACEHOLDER (data/geo/kalu_ganga_basin.geojson)",
            "file_name": "kalu_ganga_basin.geojson",
            "crs": "EPSG:4326",
            "area_km2": None,
            "bounding_box_wgs84": [
                KALU_GANGA_BBOX.min_lon,
                KALU_GANGA_BBOX.min_lat,
                KALU_GANGA_BBOX.max_lon,
                KALU_GANGA_BBOX.max_lat,
            ],
            "is_official_government_data": False,
            "is_synthetic": False,
            "processing_timestamp": now_iso,
            "missing_reasons": [
                "No officially verified Sri Lankan government watershed boundary found; retaining is_verified_watershed=False."
            ],
            "candidate_watershed": candidate_ws,
        }

    def get_river_network_summary(
        self, allow_synthetic_for_testing: bool = False
    ) -> Dict[str, Any]:
        """Load, validate, project (EPSG:32644), and compute proximity for genuine river networks."""
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        watershed = self.get_watershed_status(
            allow_synthetic_for_testing=allow_synthetic_for_testing
        )
        files = self._discover_geojson_files(self.rivers_dir)

        if not files:
            reason = (
                f"No river network GeoJSON files found in {self.rivers_dir}. "
                "Schematic KALU_GANGA_MAIN_STEM polyline is NOT used as verified river evidence."
            )
            stations = [
                {
                    "station_id": sid,
                    "station_name": st.name_en,
                    "latitude": st.latitude,
                    "longitude": st.longitude,
                    "is_verified_physical_gauge": False,
                    "river_distance_available": False,
                    "nearest_river_distance_m": None,
                    "nearest_river_distance_km": None,
                    "nearest_river_id": None,
                    "nearest_river_name": None,
                    "source_resolution": None,
                    "verification_status": "unavailable",
                    "projected_crs": "EPSG:32644",
                    "missing_reason": reason,
                }
                for sid, st in KEY_MONITORING_STATIONS.items()
            ]
            return {
                "river_network_available": False,
                "verified_river_available": False,
                "candidate_river_available": False,
                "is_verified_river_geometry": False,
                "river_data_source": None,
                "river_provenance": "unavailable",
                "source_resolution": None,
                "is_official_government_data": False,
                "watershed_boundary_verified": watershed["watershed_boundary_verified"],
                "candidate_watershed_available": watershed["candidate_watershed_available"],
                "watershed_source": watershed["data_source"],
                "projected_crs": "EPSG:32644",
                "processing_status": "UNAVAILABLE",
                "processing_timestamp": now_iso,
                "feature_count": 0,
                "repaired_duplicate_vertices": 0,
                "rejected_geometries": 0,
                "missing_reasons": [reason],
                "stations": stations,
                "geojson": {"type": "FeatureCollection", "features": []},
                "candidate_geojson": {"type": "FeatureCollection", "features": []},
                "verified_geojson": {"type": "FeatureCollection", "features": []},
            }

        rf = files[0]
        raw = json.loads(rf.read_text(encoding="utf-8"))
        meta = raw.get("metadata") or {}
        if meta.get("is_synthetic") and not allow_synthetic_for_testing:
            raise ValueError(
                f"River file {rf.name} is marked is_synthetic=True and cannot be used operationally."
            )

        valid_features: List[Dict[str, Any]] = []
        utm_lines: List[Tuple[str, str, List[Tuple[float, float]]]] = []
        repaired_dups = 0
        rejected = 0

        for idx, feat in enumerate(raw.get("features", [])):
            geom = feat.get("geometry") or {}
            props = feat.get("properties") or {}
            gtype = geom.get("type")
            raw_coords = geom.get("coordinates")

            line_candidates: List[List[Any]] = []
            if gtype == "LineString":
                line_candidates = [raw_coords]
            elif gtype == "MultiLineString" and isinstance(raw_coords, list):
                line_candidates = raw_coords
            else:
                rejected += 1
                continue

            src_id = str(
                props.get("source_id")
                or props.get("HYRIV_ID")
                or props.get("osm_id")
                or f"{rf.stem}_{idx}"
            )
            raw_name = props.get("name")
            r_name = str(raw_name) if raw_name is not None else None

            for part in line_candidates:
                cleaned, dups = self._clean_linestring(part)
                repaired_dups += dups
                if cleaned is None:
                    rejected += 1
                    continue
                if not self._overlaps_aoi(cleaned):
                    continue
                valid_features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            **props,
                            "source_id": src_id,
                            "name": r_name,
                        },
                        "geometry": {
                            "type": "LineString",
                            "coordinates": cleaned,
                        },
                    }
                )
                utm_pts = [wgs84_to_utm44n(lon, lat) for lon, lat in cleaned]
                utm_lines.append((src_id, r_name, utm_pts))

        is_official = bool(meta.get("is_official_government_data", False))
        is_verified_riv = bool(meta.get("is_verified_river_geometry", False)) and is_official
        provenance = str(
            meta.get("data_provenance")
            or ("government_verified" if is_verified_riv else "hydrosheds_candidate")
        )
        src_res = str(meta.get("source_resolution") or "approximately 500m")

        if not utm_lines:
            reason = f"No valid river geometries overlapping Kalu Ganga AOI in {rf.name}."
            stations = [
                {
                    "station_id": sid,
                    "station_name": st.name_en,
                    "latitude": st.latitude,
                    "longitude": st.longitude,
                    "is_verified_physical_gauge": False,
                    "river_distance_available": False,
                    "nearest_river_distance_m": None,
                    "nearest_river_distance_km": None,
                    "nearest_river_id": None,
                    "nearest_river_name": None,
                    "source_resolution": src_res,
                    "verification_status": "unavailable",
                    "projected_crs": "EPSG:32644",
                    "missing_reason": reason,
                }
                for sid, st in KEY_MONITORING_STATIONS.items()
            ]
            return {
                "river_network_available": False,
                "verified_river_available": False,
                "candidate_river_available": False,
                "is_verified_river_geometry": False,
                "river_data_source": str(meta.get("source") or rf.name),
                "river_provenance": provenance,
                "source_resolution": src_res,
                "is_official_government_data": is_official,
                "watershed_boundary_verified": watershed["watershed_boundary_verified"],
                "candidate_watershed_available": watershed["candidate_watershed_available"],
                "watershed_source": watershed["data_source"],
                "projected_crs": "EPSG:32644",
                "processing_status": "NO_VALID_FEATURES",
                "processing_timestamp": now_iso,
                "feature_count": 0,
                "repaired_duplicate_vertices": repaired_dups,
                "rejected_geometries": rejected,
                "missing_reasons": [reason],
                "stations": stations,
                "geojson": {"type": "FeatureCollection", "features": []},
                "candidate_geojson": {"type": "FeatureCollection", "features": []},
                "verified_geojson": {"type": "FeatureCollection", "features": []},
            }

        stations_out: List[Dict[str, Any]] = []
        for sid, st in KEY_MONITORING_STATIONS.items():
            px, py = wgs84_to_utm44n(st.longitude, st.latitude)
            best_m = float("inf")
            best_id: Optional[str] = None
            best_name: Optional[str] = None
            for src_id, r_name, pts in utm_lines:
                for i in range(len(pts) - 1):
                    d_m = _point_to_segment_m(
                        px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]
                    )
                    if d_m < best_m:
                        best_m = d_m
                        best_id = src_id
                        best_name = r_name
            stations_out.append(
                {
                    "station_id": sid,
                    "station_name": st.name_en,
                    "latitude": st.latitude,
                    "longitude": st.longitude,
                    "is_verified_physical_gauge": False,
                    "river_distance_available": True,
                    "nearest_river_distance_m": round(best_m, 1),
                    "nearest_river_distance_km": round(best_m / 1000.0, 3),
                    "nearest_river_id": best_id,
                    "nearest_river_name": best_name,
                    "source_resolution": src_res,
                    "verification_status": (
                        "government_verified" if is_verified_riv else f"{provenance}_unverified"
                    ),
                    "projected_crs": "EPSG:32644",
                    "missing_reason": None,
                }
            )

        fc_out = {"type": "FeatureCollection", "features": valid_features}
        empty_fc = {"type": "FeatureCollection", "features": []}
        return {
            "river_network_available": True,
            "verified_river_available": is_verified_riv,
            "candidate_river_available": not is_verified_riv,
            "is_verified_river_geometry": is_verified_riv,
            "river_data_source": str(meta.get("source") or rf.name),
            "river_provenance": provenance,
            "source_resolution": src_res,
            "is_official_government_data": is_official,
            "watershed_boundary_verified": watershed["watershed_boundary_verified"],
            "candidate_watershed_available": watershed["candidate_watershed_available"],
            "watershed_source": watershed["data_source"],
            "projected_crs": "EPSG:32644",
            "processing_status": "PROCESSED_CANDIDATE_UNVERIFIED" if not is_verified_riv else "PROCESSED_VERIFIED",
            "processing_timestamp": now_iso,
            "feature_count": len(valid_features),
            "repaired_duplicate_vertices": repaired_dups,
            "rejected_geometries": rejected,
            "missing_reasons": [] if is_verified_riv else [
                f"River network is '{provenance}' (~500m), NOT officially verified Sri Lankan government hydrography."
            ],
            "stations": stations_out,
            "geojson": fc_out,
            "candidate_geojson": empty_fc if is_verified_riv else fc_out,
            "verified_geojson": fc_out if is_verified_riv else empty_fc,
        }

    def get_station_river_context(
        self, station_id: str, allow_synthetic_for_testing: bool = False
    ) -> Dict[str, Any]:
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")
        summary = self.get_river_network_summary(
            allow_synthetic_for_testing=allow_synthetic_for_testing
        )
        station_entry = next(
            s for s in summary["stations"] if s["station_id"] == station_id
        )
        return {
            **station_entry,
            "river_network_available": summary["river_network_available"],
            "verified_river_available": summary["verified_river_available"],
            "candidate_river_available": summary["candidate_river_available"],
            "is_verified_river_geometry": summary["is_verified_river_geometry"],
            "river_data_source": summary["river_data_source"],
            "river_provenance": summary["river_provenance"],
            "watershed_boundary_verified": summary["watershed_boundary_verified"],
            "processing_status": summary["processing_status"],
        }

    def get_point_river_context(
        self,
        latitude: float,
        longitude: float,
        allow_synthetic_for_testing: bool = False,
    ) -> Dict[str, Any]:
        """Compute EPSG:32644 proximity to the local candidate/verified river network for an arbitrary point."""
        if self._cached_utm_lines is None or self._cached_river_meta is None:
            summary = self.get_river_network_summary(
                allow_synthetic_for_testing=allow_synthetic_for_testing
            )
            utm_lines: List[Tuple[str, Optional[str], List[Tuple[float, float]]]] = []
            for feat in summary.get("geojson", {}).get("features", []):
                props = feat.get("properties") or {}
                coords = (feat.get("geometry") or {}).get("coordinates") or []
                if len(coords) >= 2:
                    src_id = str(props.get("source_id") or "")
                    r_name = props.get("name")
                    utm_pts = [wgs84_to_utm44n(float(c[0]), float(c[1])) for c in coords]
                    utm_lines.append((src_id, str(r_name) if r_name is not None else None, utm_pts))
            self._cached_utm_lines = utm_lines
            self._cached_river_meta = {
                "river_network_available": summary["river_network_available"],
                "verified_river_available": summary["verified_river_available"],
                "candidate_river_available": summary["candidate_river_available"],
                "is_verified_river_geometry": summary["is_verified_river_geometry"],
                "river_data_source": summary["river_data_source"],
                "river_provenance": summary["river_provenance"],
                "source_resolution": summary["source_resolution"],
                "watershed_boundary_verified": summary["watershed_boundary_verified"],
                "processing_status": summary["processing_status"],
            }

        meta = self._cached_river_meta
        utm_lines = self._cached_utm_lines
        if not meta["river_network_available"] or not utm_lines:
            return {
                **meta,
                "latitude": latitude,
                "longitude": longitude,
                "river_distance_available": False,
                "nearest_river_distance_m": None,
                "nearest_river_distance_km": None,
                "nearest_river_id": None,
                "nearest_river_name": None,
                "projected_crs": "EPSG:32644",
                "missing_reason": "No local river network geometry available.",
            }

        px, py = wgs84_to_utm44n(longitude, latitude)
        best_m = float("inf")
        best_id: Optional[str] = None
        best_name: Optional[str] = None
        for src_id, r_name, pts in utm_lines:
            for i in range(len(pts) - 1):
                d_m = _point_to_segment_m(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                if d_m < best_m:
                    best_m = d_m
                    best_id = src_id
                    best_name = r_name

        return {
            **meta,
            "latitude": latitude,
            "longitude": longitude,
            "river_distance_available": best_m < float("inf"),
            "nearest_river_distance_m": round(best_m, 1) if best_m < float("inf") else None,
            "nearest_river_distance_km": round(best_m / 1000.0, 3) if best_m < float("inf") else None,
            "nearest_river_id": best_id,
            "nearest_river_name": best_name,
            "projected_crs": "EPSG:32644",
            "missing_reason": None,
        }
