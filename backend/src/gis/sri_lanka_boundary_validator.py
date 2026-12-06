"""
ClimateGuard AI - Sri Lanka Geographic Boundary Validator
Validates whether arbitrary WGS84 (latitude, longitude) coordinates fall on
Sri Lankan land territory.

Design principles:
- NEVER uses only a single rectangular bounding box as proof of being inside Sri Lanka.
- NEVER reuses the Kalu Ganga basin boundary as the Sri Lankan national boundary.
- Uses the local Admin-0 Sri Lanka MultiPolygon (lka_admin0.geojson) with pure-Python
  ray-casting point-in-polygon when available on disk.
- When the raw Admin-0 GeoJSON is absent (e.g. slim production Docker image), uses
  a conservative non-rectangular coastal polygon envelope derived from Sri Lanka's
  island geometry and explicitly documents the fallback limitation.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.config import DATA_DIR

DEFAULT_LKA_ADMIN0_PATH = (
    DATA_DIR / "raw" / "administrative_boundaries" / "geojson_extracted" / "lka_admin0.geojson"
)
DEFAULT_LKA_SIMPLIFIED_PATH = (
    DATA_DIR / "geo" / "boundaries" / "lka_admin0_simplified.geojson"
)

# Outer coarse filter for fast rejection before polygon checks
SRI_LANKA_OUTER_ENVELOPE = {
    "min_lat": 5.85,
    "max_lat": 9.90,
    "min_lon": 79.45,
    "max_lon": 81.95,
}

# Conservative non-rectangular Sri Lanka coastal polygon fallback (lon, lat)
# Used ONLY when lka_admin0.geojson is not present on disk (e.g. slim container).
# Excludes major surrounding ocean quadrants (SW, SE, NW Gulf of Mannar, NE Bay of Bengal).
CONSERVATIVE_SL_COASTAL_POLYGON: List[Tuple[float, float]] = [
    (80.22, 9.84),   # Point Pedro (North)
    (80.82, 9.25),   # Mullaitivu coast
    (81.24, 8.58),   # Trincomalee
    (81.70, 7.72),   # Batticaloa
    (81.89, 7.20),   # Kalmunai / Oluvil (East)
    (81.83, 6.84),   # Pottuvil / Arugam Bay
    (81.53, 6.38),   # Yala / Kirinda
    (80.87, 6.01),   # Tangalle
    (80.55, 5.92),   # Dondra Head (South)
    (80.21, 6.03),   # Galle
    (79.96, 6.58),   # Kalutara
    (79.84, 6.93),   # Colombo
    (79.82, 7.21),   # Negombo
    (79.72, 7.95),   # Puttalam / Kalpitiya
    (79.91, 8.65),   # Mannar approach
    (79.70, 9.08),   # Mannar Island west
    (80.03, 9.66),   # Jaffna peninsula west
    (80.22, 9.84),   # Close ring
]


@dataclass(frozen=True)
class SriLankaLocationValidation:
    """Result of validating a coordinate pair against Sri Lanka land territory."""
    is_valid: bool
    latitude: float
    longitude: float
    validation_method: str
    is_verified_boundary: bool
    reason: str
    limitation: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _point_in_ring(lon: float, lat: float, ring: List[List[float]] | List[Tuple[float, float]]) -> bool:
    """Pure-Python ray-casting point-in-polygon test for a closed ring."""
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


@dataclass
class _PolygonPart:
    bbox: Tuple[float, float, float, float]  # min_lon, min_lat, max_lon, max_lat
    outer_ring: List[List[float]]
    holes: List[List[List[float]]]


class SriLankaBoundaryValidator:
    """
    Validates coordinates against Sri Lanka's national land boundary.
    Lazily loads `lka_admin0.geojson` if present; otherwise uses a conservative
    non-rectangular coastal polygon fallback.
    """

    def __init__(
        self,
        admin0_path: Optional[Path] = None,
        simplified_path: Optional[Path] = None,
    ):
        self.admin0_path = Path(admin0_path) if admin0_path is not None else DEFAULT_LKA_ADMIN0_PATH
        self.simplified_path = (
            Path(simplified_path) if simplified_path is not None else DEFAULT_LKA_SIMPLIFIED_PATH
        )
        self._loaded = False
        self._boundary_mode: str = "unloaded"
        self._parts: List[_PolygonPart] = []
        self._fallback_bbox = self._compute_ring_bbox(CONSERVATIVE_SL_COASTAL_POLYGON)

    @staticmethod
    def _compute_ring_bbox(ring: Any) -> Tuple[float, float, float, float]:
        lons = [pt[0] for pt in ring]
        lats = [pt[1] for pt in ring]
        return (min(lons), min(lats), max(lons), max(lats))

    def _load_geojson_parts(self, path: Path) -> List[_PolygonPart]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        features = payload.get("features", [])
        parts: List[_PolygonPart] = []
        for feat in features:
            geom = feat.get("geometry") or {}
            gtype = geom.get("type")
            coords = geom.get("coordinates") or []
            if gtype == "Polygon" and coords:
                outer = coords[0]
                parts.append(
                    _PolygonPart(
                        bbox=self._compute_ring_bbox(outer),
                        outer_ring=outer,
                        holes=coords[1:],
                    )
                )
            elif gtype == "MultiPolygon":
                for poly in coords:
                    if poly:
                        outer = poly[0]
                        parts.append(
                            _PolygonPart(
                                bbox=self._compute_ring_bbox(outer),
                                outer_ring=outer,
                                holes=poly[1:],
                            )
                        )
        return parts

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        for candidate, mode in (
            (self.admin0_path, "admin0_multipolygon"),
            (self.simplified_path, "admin0_simplified_multipolygon"),
        ):
            if not candidate.is_file():
                continue
            try:
                parts = self._load_geojson_parts(candidate)
                if parts:
                    self._parts = parts
                    self._boundary_mode = mode
                    return
            except (OSError, json.JSONDecodeError, KeyError, TypeError):
                continue
        self._parts = []
        self._boundary_mode = "conservative_coastal_polygon_fallback"

    def validate(self, latitude: float, longitude: float) -> SriLankaLocationValidation:
        """Validate that (latitude, longitude) is finite WGS84 and lies within Sri Lanka."""
        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            raise ValueError("Latitude and longitude must be numeric.")
        if math.isnan(latitude) or math.isinf(latitude) or math.isnan(longitude) or math.isinf(longitude):
            raise ValueError("Latitude and longitude must be finite numbers.")
        if not (-90.0 <= latitude <= 90.0):
            raise ValueError(f"Latitude {latitude} is out of WGS84 range [-90, 90].")
        if not (-180.0 <= longitude <= 180.0):
            raise ValueError(f"Longitude {longitude} is out of WGS84 range [-180, 180].")

        if not (
            SRI_LANKA_OUTER_ENVELOPE["min_lat"] <= latitude <= SRI_LANKA_OUTER_ENVELOPE["max_lat"]
            and SRI_LANKA_OUTER_ENVELOPE["min_lon"] <= longitude <= SRI_LANKA_OUTER_ENVELOPE["max_lon"]
        ):
            return SriLankaLocationValidation(
                is_valid=False,
                latitude=latitude,
                longitude=longitude,
                validation_method="outer_envelope_rejection",
                is_verified_boundary=True,
                reason="Coordinates lie outside Sri Lanka's geographic extent.",
            )

        self._ensure_loaded()
        if self._parts:
            limitation = (
                "Using simplified Sri Lanka Admin-0 boundary (Douglas-Peucker ~0.001 deg / ~111 m; "
                "all 391 mainland and island parts preserved)."
                if self._boundary_mode == "admin0_simplified_multipolygon"
                else None
            )
            for part in self._parts:
                min_lon, min_lat, max_lon, max_lat = part.bbox
                if not (min_lon <= longitude <= max_lon and min_lat <= latitude <= max_lat):
                    continue
                if _point_in_ring(longitude, latitude, part.outer_ring):
                    in_hole = any(_point_in_ring(longitude, latitude, h) for h in part.holes)
                    if not in_hole:
                        return SriLankaLocationValidation(
                            is_valid=True,
                            latitude=latitude,
                            longitude=longitude,
                            validation_method=self._boundary_mode,
                            is_verified_boundary=True,
                            reason="Coordinates verified inside Sri Lanka Admin-0 land boundary.",
                            limitation=limitation,
                        )
            return SriLankaLocationValidation(
                is_valid=False,
                latitude=latitude,
                longitude=longitude,
                validation_method=self._boundary_mode,
                is_verified_boundary=True,
                reason="Coordinates are in ocean/water or outside Sri Lanka's Admin-0 land boundary.",
                limitation=limitation,
            )

        # Conservative coastal polygon fallback when lka_admin0.geojson is unavailable
        min_lon, min_lat, max_lon, max_lat = self._fallback_bbox
        in_fallback = (
            min_lon <= longitude <= max_lon
            and min_lat <= latitude <= max_lat
            and _point_in_ring(longitude, latitude, CONSERVATIVE_SL_COASTAL_POLYGON)
        )
        limitation = (
            "Full Admin-0 GeoJSON boundary (lka_admin0.geojson) is unavailable in this runtime; "
            "using conservative 18-vertex coastal polygon fallback (small offshore islands or "
            "coastal inlets may be excluded)."
        )
        return SriLankaLocationValidation(
            is_valid=in_fallback,
            latitude=latitude,
            longitude=longitude,
            validation_method="conservative_coastal_polygon_fallback",
            is_verified_boundary=False,
            reason=(
                "Coordinates fall within conservative Sri Lanka coastal polygon."
                if in_fallback
                else "Coordinates fall outside conservative Sri Lanka land polygon (likely ocean or out-of-country)."
            ),
            limitation=limitation,
        )
