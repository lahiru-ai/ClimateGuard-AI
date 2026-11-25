"""
ClimateGuard AI - Study Area GeoJSON Validator (Day 2)
Validates study-area polygons and point features for geometry integrity, CRS,
bounding coordinates, geodesic area (km²), provenance, and limitations.

Uses Shapely/PyProj when installed, with a pure-Python/math geodesic fallback
so validation runs deterministically in any environment.
"""

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import math

try:
    from shapely.geometry import shape as shapely_shape
    from pyproj import Geod
    _HAS_SHAPELY_PYPROJ = True
except ImportError:
    _HAS_SHAPELY_PYPROJ = False


@dataclass
class StudyAreaValidationReport:
    """Structured validation report for a study-area GeoJSON file."""
    file_path: str
    feature_count: int
    crs: str
    is_valid_geometry: bool
    geometry_issues: List[str]
    bounding_box_wgs84: Tuple[float, float, float, float]  # (min_lon, min_lat, max_lon, max_lat)
    area_km2: float
    area_method: str
    is_verified_watershed: bool
    provenance_source: str
    limitations: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class StudyAreaValidator:
    """Validates GeoJSON study area geometries and computes geodesic metrics."""

    EARTH_RADIUS_M = 6371008.8

    def _segments_intersect(
        self,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        p3: Tuple[float, float],
        p4: Tuple[float, float],
    ) -> bool:
        """Check if two 2D segments (p1, p2) and (p3, p4) properly intersect."""
        def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

        d1 = ccw(p3, p4, p1)
        d2 = ccw(p3, p4, p2)
        d3 = ccw(p1, p2, p3)
        d4 = ccw(p1, p2, p4)

        return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
            (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
        )

    def _has_self_intersection(self, ring: List[List[float]]) -> bool:
        """Detect self-intersections in a closed polygon ring (excluding adjacent edges)."""
        n = len(ring) - 1
        if n < 3:
            return True
        for i in range(n):
            p1 = (ring[i][0], ring[i][1])
            p2 = (ring[i + 1][0], ring[i + 1][1])
            for j in range(i + 2, n):
                if i == 0 and j == n - 1:
                    continue  # Adjacent closing edge
                p3 = (ring[j][0], ring[j][1])
                p4 = (ring[j + 1][0], ring[j + 1][1])
                if self._segments_intersect(p1, p2, p3, p4):
                    return True
        return False

    def _spherical_polygon_area_km2(self, ring: List[List[float]]) -> float:
        """
        Compute spherical polygon area in km² using Chamberlain-Duquette formula
        on a sphere of radius 6,371,008.8 m (WGS84 mean radius).
        """
        if len(ring) < 4:
            return 0.0
        total = 0.0
        n = len(ring) - 1
        for i in range(n):
            lon1, lat1 = math.radians(ring[i][0]), math.radians(ring[i][1])
            lon2, lat2 = math.radians(ring[i + 1][0]), math.radians(ring[i + 1][1])
            total += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
        area_m2 = abs(total * (self.EARTH_RADIUS_M ** 2) / 2.0)
        return area_m2 / 1_000_000.0

    def validate_geojson_file(self, geojson_path: Path) -> StudyAreaValidationReport:
        """Inspect and validate a GeoJSON study area file."""
        if not geojson_path.exists():
            raise FileNotFoundError(f"GeoJSON file not found: {geojson_path}")

        with open(geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)

        if gj.get("type") != "FeatureCollection":
            raise ValueError("GeoJSON root must be a FeatureCollection.")

        features = gj.get("features", [])
        if not features:
            raise ValueError("GeoJSON FeatureCollection contains no features.")

        crs_obj = gj.get("crs", {})
        crs_name = crs_obj.get("properties", {}).get("name", "EPSG:4326 (RFC 7946 default)")

        issues: List[str] = []
        primary_poly = None
        for idx, feat in enumerate(features):
            geom = feat.get("geometry")
            if not geom or "type" not in geom or "coordinates" not in geom:
                issues.append(f"Feature {idx}: missing geometry or coordinates.")
                continue
            if geom["type"] == "Polygon" and primary_poly is None:
                primary_poly = feat

        if primary_poly is None:
            raise ValueError("GeoJSON does not contain a Polygon study-area feature.")

        coords = primary_poly["geometry"]["coordinates"]
        if not coords or not isinstance(coords[0], list):
            raise ValueError("Polygon geometry has invalid coordinate rings.")

        outer_ring = coords[0]
        if len(outer_ring) < 4:
            issues.append(f"Outer ring has only {len(outer_ring)} vertices (minimum 4 required).")
        if outer_ring[0] != outer_ring[-1]:
            issues.append("Outer ring is not closed (first vertex != last vertex).")

        # Coordinate range check (WGS84 lon, lat)
        lons = [pt[0] for pt in outer_ring]
        lats = [pt[1] for pt in outer_ring]
        for lon, lat in zip(lons, lats):
            if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                issues.append(f"Coordinate ({lon}, {lat}) outside WGS84 bounds.")

        if _HAS_SHAPELY_PYPROJ:
            geom_obj = shapely_shape(primary_poly["geometry"])
            if not geom_obj.is_valid:
                issues.append("Shapely geometry validation failed (self-intersection or invalid ring).")
            geod = Geod(ellps="WGS84")
            area_m2, _ = geod.geometry_area_perimeter(geom_obj)
            area_km2 = round(abs(area_m2) / 1_000_000.0, 2)
            area_method = "PyProj Geod (WGS84 ellipsoid)"
        else:
            if len(outer_ring) >= 4 and outer_ring[0] == outer_ring[-1]:
                if self._has_self_intersection(outer_ring):
                    issues.append("Polygon outer ring has self-intersection.")
            area_km2 = round(self._spherical_polygon_area_km2(outer_ring), 2)
            area_method = "Spherical Excess (WGS84 mean radius 6,371,008.8 m)"

        props = primary_poly.get("properties", {})
        is_verified = bool(props.get("is_verified_watershed", False))
        source = str(props.get("source", "Unspecified"))

        limitations = [
            "Polygon is a 16-vertex schematic approximate Area of Interest (AOI), NOT an official HydroSHEDS or Irrigation Department watershed boundary.",
            "Gauge point features in the GeoJSON represent approximate locality coordinates, not surveyed physical gauge GPS positions.",
        ]
        if not is_verified:
            limitations.append("is_verified_watershed is False: must not be used for official hydrological area reporting.")

        bbox = (round(min(lons), 4), round(min(lats), 4), round(max(lons), 4), round(max(lats), 4))

        return StudyAreaValidationReport(
            file_path=str(geojson_path),
            feature_count=len(features),
            crs=crs_name,
            is_valid_geometry=(len(issues) == 0),
            geometry_issues=issues,
            bounding_box_wgs84=bbox,
            area_km2=area_km2,
            area_method=area_method,
            is_verified_watershed=is_verified,
            provenance_source=source,
            limitations=limitations,
        )
