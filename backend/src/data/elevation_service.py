"""
ClimateGuard AI - Elevation and Topographic Service (Day 1 Placeholder / Proxy)
Provides approximate terrain proxy profiles, coordinate validation, and point-to-polyline
river distance calculations for the Kalu Ganga approximate AOI.

IMPORTANT: Until Copernicus DEM GLO-30 rasters are ingested in Day 2, elevation and
slope values are analytical proxies (is_synthetic_proxy=True), NOT measured DEM values.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Tuple
import math
from backend.config import KALU_GANGA_BBOX, KEY_MONITORING_STATIONS
from backend.src.data.data_catalog import DataTier


@dataclass
class TopographicProfile:
    """Topographic attributes for a given WGS84 geographic point."""
    latitude: float
    longitude: float
    elevation_m: float
    slope_degrees: float
    slope_class: str  # Gentle (<10°), Moderate (10°-25°), Steep (25°-35°), Very Steep (>35°)
    distance_to_kalu_ganga_km: float
    within_aoi_bbox: bool
    crs: str = "EPSG:4326"
    data_tier: str = DataTier.MODEL_PREDICTION.value
    data_source: str = "ANALYTICAL_TERRAIN_PROXY (Placeholder pending Day 2 Copernicus DEM ingestion)"
    is_synthetic_proxy: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ElevationService:
    """Service to evaluate approximate terrain profiles and river distance for Kalu Ganga."""

    # Approximate Kalu Ganga main stem reference polyline (WGS84 lat, lon)
    # NOTE: Schematic 8-vertex polyline for Day 1 prototyping; to be replaced by
    # HydroSHEDS / Survey Dept river network in Day 2.
    KALU_GANGA_MAIN_STEM: List[Tuple[float, float]] = [
        (6.810, 80.500),  # Upper catchment vicinity
        (6.750, 80.450),  # Gilimale vicinity
        (6.683, 80.403),  # Ratnapura Town vicinity
        (6.740, 80.220),  # Ellagawa vicinity
        (6.710, 80.160),  # Ingiriya reach vicinity
        (6.690, 80.100),  # Putupaula vicinity
        (6.640, 80.030),  # Tebuwana vicinity
        (6.585, 79.961),  # Kalutara South outfall vicinity
    ]

    def validate_coordinates(self, lat: float, lon: float) -> None:
        """Validate WGS84 latitude and longitude values."""
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            raise ValueError("Latitude and longitude must be numeric.")
        if math.isnan(lat) or math.isinf(lat) or math.isnan(lon) or math.isinf(lon):
            raise ValueError("Latitude and longitude must be finite numbers.")
        if not (-90.0 <= lat <= 90.0):
            raise ValueError(f"Latitude {lat} out of WGS84 range [-90, 90].")
        if not (-180.0 <= lon <= 180.0):
            raise ValueError(f"Longitude {lon} out of WGS84 range [-180, 180].")

    def haversine_distance_km(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate great-circle distance between two WGS84 points in km."""
        self.validate_coordinates(lat1, lon1)
        self.validate_coordinates(lat2, lon2)
        r = 6371.0
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = (
            math.sin(delta_phi / 2.0) ** 2 +
            math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return r * c

    def _point_to_segment_distance_km(
        self,
        p_lat: float,
        p_lon: float,
        a_lat: float,
        a_lon: float,
        b_lat: float,
        b_lon: float,
    ) -> float:
        """
        Calculate minimum distance in km from point P to line segment AB
        using a local equirectangular tangent-plane projection around the segment midpoint.
        """
        mid_lat_rad = math.radians((a_lat + b_lat) / 2.0)
        km_per_deg_lat = 111.132
        km_per_deg_lon = 111.320 * math.cos(mid_lat_rad)

        ax, ay = a_lon * km_per_deg_lon, a_lat * km_per_deg_lat
        bx, by = b_lon * km_per_deg_lon, b_lat * km_per_deg_lat
        px, py = p_lon * km_per_deg_lon, p_lat * km_per_deg_lat

        dx, dy = bx - ax, by - ay
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq == 0.0:
            return math.hypot(px - ax, py - ay)

        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
        proj_x = ax + t * dx
        proj_y = ay + t * dy
        return math.hypot(px - proj_x, py - proj_y)

    def get_distance_to_river_km(self, lat: float, lon: float) -> float:
        """Find the minimum distance (km) from a WGS84 point to the schematic river polyline."""
        self.validate_coordinates(lat, lon)
        min_dist = float("inf")
        for i in range(len(self.KALU_GANGA_MAIN_STEM) - 1):
            a_lat, a_lon = self.KALU_GANGA_MAIN_STEM[i]
            b_lat, b_lon = self.KALU_GANGA_MAIN_STEM[i + 1]
            dist = self._point_to_segment_distance_km(lat, lon, a_lat, a_lon, b_lat, b_lon)
            if dist < min_dist:
                min_dist = dist
        return round(min_dist, 2)

    def estimate_elevation_and_slope(self, lat: float, lon: float) -> Tuple[float, float, str]:
        """
        Analytical terrain proxy for Day 1 prototyping ONLY.
        NOT derived from Copernicus DEM GLO-30 rasters (scheduled for Day 2).
        """
        self.validate_coordinates(lat, lon)
        norm_east = max(0.0, min(1.0, (lon - 79.90) / 0.80))
        norm_north = max(0.0, min(1.0, (lat - 6.40) / 0.55))

        for station in KEY_MONITORING_STATIONS.values():
            if abs(station.latitude - lat) < 0.01 and abs(station.longitude - lon) < 0.01:
                base_elev = station.elevation_m
                break
        else:
            base_elev = 4.0 + (norm_east ** 2.2) * 550.0 + (norm_north * 40.0)

        if base_elev < 15.0:
            slope = 1.5 + (norm_east * 3.0)
        elif base_elev < 50.0:
            slope = 6.0 + (norm_north * 8.0)
        elif base_elev < 120.0:
            slope = 18.0 + (norm_east * 10.0)
        else:
            slope = 28.0 + (norm_east * 12.0)

        slope = min(60.0, max(0.5, slope))

        if slope < 10.0:
            s_class = "Gentle (<10°)"
        elif slope < 25.0:
            s_class = "Moderate (10°-25°)"
        elif slope < 35.0:
            s_class = "Steep (25°-35°)"
        else:
            s_class = "Very Steep (>35°)"

        return round(base_elev, 1), round(slope, 1), s_class

    def get_topographic_profile(self, lat: float, lon: float) -> TopographicProfile:
        """Generate approximate topographic proxy profile for a WGS84 coordinate."""
        self.validate_coordinates(lat, lon)
        within_aoi = KALU_GANGA_BBOX.contains(lat, lon)
        elev, slope, s_class = self.estimate_elevation_and_slope(lat, lon)
        dist_to_river = self.get_distance_to_river_km(lat, lon)

        return TopographicProfile(
            latitude=round(lat, 4),
            longitude=round(lon, 4),
            elevation_m=elev,
            slope_degrees=slope,
            slope_class=s_class,
            distance_to_kalu_ganga_km=dist_to_river,
            within_aoi_bbox=within_aoi,
        )


elevation_service = ElevationService()
