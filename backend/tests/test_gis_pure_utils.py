"""Tests for pure-Python geospatial utilities (UTM44N projection, GeoTIFF R/W, point-in-polygon)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from backend.scripts.gis_pure_utils import (
    point_in_geometry,
    polygon_area_m2_utm,
    read_geotiff_info_and_array,
    wgs84_to_utm44n,
    write_simple_geotiff,
)


def test_wgs84_to_utm44n_ratnapura() -> None:
    # Central meridian 81 E => easting == 500,000 m exactly
    e0, n0 = wgs84_to_utm44n(81.0, 0.0)
    assert abs(e0 - 500000.0) < 1e-3
    assert abs(n0 - 0.0) < 1e-3

    # Ratnapura ~ (80.3992 E, 6.6828 N) => ~433640 E, ~738730 N in UTM Zone 44N
    e, n = wgs84_to_utm44n(80.3992, 6.6828)
    assert 430000 < e < 440000
    assert 735000 < n < 745000


def test_point_in_geometry_and_area() -> None:
    poly = {
        "type": "Polygon",
        "coordinates": [
            [[80.0, 6.5], [80.1, 6.5], [80.1, 6.6], [80.0, 6.6], [80.0, 6.5]],
        ],
    }
    assert point_in_geometry(80.05, 6.55, poly)
    assert not point_in_geometry(80.20, 6.55, poly)
    area_km2 = polygon_area_m2_utm(poly) / 1e6
    # 0.1 deg x 0.1 deg near 6.5 N is roughly 11.05 km x 11.06 km ~ 122 km^2
    assert 120.0 < area_km2 < 125.0


def test_write_and_read_geotiff_window(tmp_path: Path) -> None:
    arr = np.arange(24, dtype=np.float32).reshape(4, 6)
    arr[0, 0] = -9999.0
    tif_path = tmp_path / "sample.tif"
    write_simple_geotiff(
        tif_path,
        arr,
        origin_x=79.9,
        origin_y=6.9,
        res_x=0.05,
        res_y=0.05,
        nodata=-9999.0,
        epsg_code=4326,
    )
    info = read_geotiff_info_and_array(tif_path, window_bounds=(80.0, 6.75, 80.1, 6.85))
    assert info["crs_epsg"] == 4326
    assert info["nodata"] == -9999.0
    win_arr = info["array"]
    assert win_arr.shape == (2, 2)
    assert np.allclose(win_arr, arr[1:3, 2:4])
