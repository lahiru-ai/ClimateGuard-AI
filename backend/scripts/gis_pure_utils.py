"""Pure-Python + NumPy geospatial inspection & AOI processing utilities.

Designed so validation, CRS projection (EPSG:4326 <-> EPSG:32644 WGS 84 / UTM Zone 44N),
GeoTIFF predictor-2/3 decoding, AOI clipping, and GeoJSON/Shapefile audits run reliably
with standard library + numpy + tifffile + pyshp, without requiring blocked compiled
GDAL/pyogrio/imagecodecs binaries.
"""

from __future__ import annotations

import json
import math
import zlib
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import shapefile
import tifffile

KALU_GANGA_AOI_BOUNDS = (79.90, 6.40, 80.70, 6.95)  # (min_lon, min_lat, max_lon, max_lat)

# WGS 84 ellipsoid constants for EPSG:32644 (UTM Zone 44N, central meridian 81 deg E)
_WGS84_A = 6378137.0
_WGS84_F = 1.0 / 298.257223563
_WGS84_E2 = 2 * _WGS84_F - _WGS84_F * _WGS84_F
_WGS84_EP2 = _WGS84_E2 / (1.0 - _WGS84_E2)
_UTM44_K0 = 0.9996
_UTM44_LON0 = math.radians(81.0)


def wgs84_to_utm44n(lon_deg: float, lat_deg: float) -> tuple[float, float]:
    """Convert WGS 84 lon/lat degrees to EPSG:32644 (UTM Zone 44N) easting, northing (meters)."""
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    tan_lat = math.tan(lat)

    n = _WGS84_A / math.sqrt(1.0 - _WGS84_E2 * sin_lat * sin_lat)
    t = tan_lat * tan_lat
    c = _WGS84_EP2 * cos_lat * cos_lat
    a_term = cos_lat * (lon - _UTM44_LON0)

    e4 = _WGS84_E2 * _WGS84_E2
    e6 = e4 * _WGS84_E2
    m = _WGS84_A * (
        (1.0 - _WGS84_E2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * lat
        - (3.0 * _WGS84_E2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * lat)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * lat)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * lat)
    )

    easting = 500000.0 + _UTM44_K0 * n * (
        a_term
        + (1.0 - t + c) * (a_term ** 3) / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * _WGS84_EP2) * (a_term ** 5) / 120.0
    )
    northing = _UTM44_K0 * (
        m
        + n
        * tan_lat
        * (
            (a_term * a_term) / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * (a_term ** 4) / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * _WGS84_EP2) * (a_term ** 6) / 720.0
        )
    )
    return easting, northing


def reproject_geojson_coords_to_utm44n(coords: Any) -> Any:
    """Recursively project GeoJSON coordinate arrays from WGS 84 to UTM Zone 44N."""
    if not isinstance(coords, (list, tuple)):
        return coords
    if len(coords) >= 2 and isinstance(coords[0], (int, float)) and isinstance(coords[1], (int, float)):
        e, n = wgs84_to_utm44n(float(coords[0]), float(coords[1]))
        return [round(e, 3), round(n, 3)]
    return [reproject_geojson_coords_to_utm44n(c) for c in coords]


def ring_area_signed(ring: list[list[float]]) -> float:
    """Shoelace signed area on planar coordinates."""
    if len(ring) < 3:
        return 0.0
    s = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[i + 1][0], ring[i + 1][1]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def polygon_area_m2_utm(geometry: dict[str, Any]) -> float:
    """Compute polygon area in m^2 for a WGS84 GeoJSON Polygon/MultiPolygon via UTM 44N."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []

    def single_poly_area(rings: list[Any]) -> float:
        if not rings:
            return 0.0
        utm_rings = [reproject_geojson_coords_to_utm44n(r) for r in rings]
        outer = abs(ring_area_signed(utm_rings[0]))
        holes = sum(abs(ring_area_signed(h)) for h in utm_rings[1:])
        return max(0.0, outer - holes)

    if gtype == "Polygon":
        return single_poly_area(coords)
    if gtype == "MultiPolygon":
        return sum(single_poly_area(p) for p in coords)
    return 0.0


def point_in_ring(x: float, y: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def point_in_geometry(x: float, y: float, geometry: dict[str, Any]) -> bool:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        if not coords or not point_in_ring(x, y, coords[0]):
            return False
        return not any(point_in_ring(x, y, h) for h in coords[1:])
    if gtype == "MultiPolygon":
        return any(point_in_geometry(x, y, {"type": "Polygon", "coordinates": p}) for p in coords)
    return False


def bbox_from_coords(coords: Any, box: list[float]) -> None:
    if isinstance(coords, (list, tuple)) and coords:
        if isinstance(coords[0], (int, float)) and isinstance(coords[1], (int, float)):
            x, y = float(coords[0]), float(coords[1])
            box[0] = min(box[0], x)
            box[1] = min(box[1], y)
            box[2] = max(box[2], x)
            box[3] = max(box[3], y)
        else:
            for c in coords:
                bbox_from_coords(c, box)


def geometry_bbox(geometry: dict[str, Any]) -> tuple[float, float, float, float] | None:
    box = [float("inf"), float("inf"), float("-inf"), float("-inf")]
    bbox_from_coords(geometry.get("coordinates"), box)
    if box[0] == float("inf"):
        return None
    return (box[0], box[1], box[2], box[3])


def bboxes_intersect(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def _unpredict_block(raw: bytes, shape: tuple[int, int, int], dtype: np.dtype, predictor: int) -> np.ndarray:
    tl, tw, spp = shape
    itemsize = dtype.itemsize
    if predictor == 1:
        return np.frombuffer(raw, dtype=dtype).reshape(shape)
    if predictor == 2:
        arr = np.frombuffer(raw, dtype=dtype).reshape(shape).copy()
        np.cumsum(arr, axis=1, out=arr)
        return arr
    if predictor == 3:
        b2 = np.cumsum(np.frombuffer(raw, dtype=np.uint8).reshape(tl, itemsize * tw * spp), axis=1, dtype=np.uint8)
        b2 = b2.reshape(tl, itemsize, tw * spp).transpose(0, 2, 1)
        if dtype.byteorder in ("<", "=") and np.little_endian:
            b2 = b2[:, :, ::-1]
        return np.ascontiguousarray(b2).view(dtype).reshape(shape)
    raise RuntimeError(f"Unsupported TIFF predictor {predictor}")


def _lzw_decompress_tiff(data: bytes) -> bytes:
    """Pure-Python TIFF MSB LZW decompressor (for LZW-compressed GeoTIFF tiles/strips)."""
    # MSB bit reader
    bit_pos = 0
    total_bits = len(data) * 8

    def read_code(width: int) -> int | None:
        nonlocal bit_pos
        if bit_pos + width > total_bits:
            return None
        byte_idx = bit_pos >> 3
        bit_off = bit_pos & 7
        val = int.from_bytes(data[byte_idx : byte_idx + 4], "big")
        val = (val >> (32 - bit_off - width)) & ((1 << width) - 1) if byte_idx + 4 <= len(data) else (
            int.from_bytes(data[byte_idx:], "big") >> max(0, len(data[byte_idx:]) * 8 - bit_off - width)
        ) & ((1 << width) - 1)
        bit_pos += width
        return val

    clear_code = 256
    eoi_code = 257
    table: list[bytes] = [bytes([i]) for i in range(256)] + [b"", b""]
    code_size = 9
    out = bytearray()
    prev_seq = b""

    while True:
        code = read_code(code_size)
        if code is None or code == eoi_code:
            break
        if code == clear_code:
            table = [bytes([i]) for i in range(256)] + [b"", b""]
            code_size = 9
            code = read_code(code_size)
            if code is None or code == eoi_code:
                break
            seq = table[code]
            out.extend(seq)
            prev_seq = seq
            continue
        if code < len(table):
            seq = table[code]
        elif code == len(table):
            seq = prev_seq + prev_seq[:1]
        else:
            raise ValueError(f"Invalid TIFF LZW code {code} >= {len(table)}")
        out.extend(seq)
        table.append(prev_seq + seq[:1])
        prev_seq = seq
        n = len(table)
        if n == 511:
            code_size = 10
        elif n == 1023:
            code_size = 11
        elif n == 2047:
            code_size = 12
    return bytes(out)


def _decompress_tiff_segment(raw: bytes, comp_val: int) -> bytes:
    if comp_val == 1:
        return raw
    if comp_val in (8, 32946):
        return zlib.decompress(raw)
    if comp_val == 5:
        return _lzw_decompress_tiff(raw)
    raise RuntimeError(f"Unsupported TIFF compression code {comp_val}")


def read_geotiff_info_and_array(path: Path, *, read_array: bool = True, window_bounds: tuple[float, float, float, float] | None = None) -> dict[str, Any]:
    """Inspect GeoTIFF tags, affine geotransform, and optionally decode full or AOI-window array."""
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        gmeta = dict(tif.geotiff_metadata or {})
        tags = {t.name: t.value for t in page.tags if t.name in (
            "ModelPixelScaleTag", "ModelTiepointTag", "GDAL_NODATA", "ImageWidth", "ImageLength",
            "GTCitationGeoKey", "GeographicTypeGeoKey", "ProjectedCSTypeGeoKey"
        )}
        scale = tags.get("ModelPixelScaleTag")
        tie = tags.get("ModelTiepointTag")
        h, w = int(page.imagelength), int(page.imagewidth)
        nodata_raw = tags.get("GDAL_NODATA")
        nodata = None
        if nodata_raw is not None:
            try:
                nodata = float(str(nodata_raw).strip().rstrip("\x00"))
            except ValueError:
                nodata = str(nodata_raw).strip()

        bounds = None
        res_x = res_y = None
        origin_x = origin_y = None
        if scale and tie and len(scale) >= 2 and len(tie) >= 6:
            res_x, res_y = float(scale[0]), float(scale[1])
            origin_x = float(tie[3]) - float(tie[0]) * res_x
            origin_y = float(tie[4]) + float(tie[1]) * res_y
            bounds = [origin_x, origin_y - h * res_y, origin_x + w * res_x, origin_y]

        crs_raw = gmeta.get("ProjectedCSTypeGeoKey") or gmeta.get("GeographicTypeGeoKey")
        crs_val = int(crs_raw) if hasattr(crs_raw, "value") else crs_raw
        pred_val = getattr(page.predictor, "name", page.predictor) if page.predictor else None
        comp_val = getattr(page.compression, "name", str(page.compression))
        info: dict[str, Any] = {
            "path": str(path),
            "shape": [h, w] if page.samplesperpixel == 1 else [h, w, int(page.samplesperpixel)],
            "dtype": str(page.dtype),
            "compression": comp_val,
            "predictor": str(pred_val) if pred_val is not None else None,
            "is_tiled": bool(page.is_tiled),
            "tile_shape": [int(page.tilelength), int(page.tilewidth)] if page.is_tiled else None,
            "crs_epsg": crs_val,
            "crs_citation": gmeta.get("GTCitationGeoKey") or gmeta.get("GeogCitationGeoKey"),
            "resolution": [res_x, res_y] if res_x is not None else None,
            "origin": [origin_x, origin_y] if origin_x is not None else None,
            "bounds": bounds,
            "nodata": nodata,
        }

        if not read_array:
            return info

        # Compute pixel window if requested and bounds exist
        row_start, row_end = 0, h
        col_start, col_end = 0, w
        if window_bounds is not None and bounds is not None and res_x and res_y:
            minx, miny, maxx, maxy = window_bounds
            col_start = max(0, int(math.floor((minx - origin_x) / res_x + 1e-9)))
            col_end = min(w, int(math.ceil((maxx - origin_x) / res_x - 1e-9)))
            row_start = max(0, int(math.floor((origin_y - maxy) / res_y + 1e-9)))
            row_end = min(h, int(math.ceil((origin_y - miny) / res_y - 1e-9)))
            if col_start >= col_end or row_start >= row_end:
                raise ValueError(f"Window {window_bounds} does not intersect raster bounds {bounds}")

        try:
            arr_full = page.asarray()
            arr = arr_full[row_start:row_end, col_start:col_end]
        except ValueError as exc:
            if "imagecodecs" not in str(exc) and "LZW" not in str(exc) and "COMPRESSION" not in str(exc):
                raise
            arr = _read_tiff_window_manual(tif, page, row_start, row_end, col_start, col_end)

        win_origin_x = origin_x + col_start * res_x if origin_x is not None and res_x else None
        win_origin_y = origin_y - row_start * res_y if origin_y is not None and res_y else None
        info["window"] = {
            "row_range": [row_start, row_end],
            "col_range": [col_start, col_end],
            "shape": list(arr.shape),
            "origin": [win_origin_x, win_origin_y],
            "bounds": [
                win_origin_x,
                win_origin_y - (row_end - row_start) * res_y,
                win_origin_x + (col_end - col_start) * res_x,
                win_origin_y,
            ] if win_origin_x is not None and win_origin_y is not None and res_x and res_y else None,
        }
        info["array"] = arr
        return info


def _read_tiff_window_manual(tif: tifffile.TiffFile, page: Any, r0: int, r1: int, c0: int, c1: int) -> np.ndarray:
    fh = tif.filehandle
    offsets = page.dataoffsets
    bytecounts = page.databytecounts
    dtype = page.dtype
    comp_val = int(page.compression)
    pred_val = int(page.predictor) if page.predictor else 1
    h, w = int(page.imagelength), int(page.imagewidth)
    spp = int(page.samplesperpixel)
    out_h, out_w = r1 - r0, c1 - c0
    out_shape = (out_h, out_w) if spp == 1 else (out_h, out_w, spp)
    out = np.zeros(out_shape, dtype=dtype)

    if page.is_tiled:
        tw, tl = int(page.tilewidth), int(page.tilelength)
        nx = (w + tw - 1) // tw
        ty0, ty1 = r0 // tl, (r1 - 1) // tl
        tx0, tx1 = c0 // tw, (c1 - 1) // tw
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                idx = ty * nx + tx
                off, bc = offsets[idx], bytecounts[idx]
                if bc == 0 or off == 0:
                    continue
                fh.seek(off)
                raw = _decompress_tiff_segment(fh.read(bc), comp_val)
                tile = _unpredict_block(raw, (tl, tw, spp), dtype, pred_val)
                y_start = max(r0, ty * tl)
                y_end = min(r1, (ty + 1) * tl)
                x_start = max(c0, tx * tw)
                x_end = min(c1, (tx + 1) * tw)
                sub = tile[y_start - ty * tl : y_end - ty * tl, x_start - tx * tw : x_end - tx * tw]
                out[y_start - r0 : y_end - r0, x_start - c0 : x_end - c0] = sub[:, :, 0] if spp == 1 else sub
        return out

    # Strip-based TIFF
    rps = int(page.rowsperstrip)
    s0, s1 = r0 // rps, (r1 - 1) // rps
    for s_idx in range(s0, s1 + 1):
        off, bc = offsets[s_idx], bytecounts[s_idx]
        if bc == 0 or off == 0:
            continue
        strip_rows = min(rps, h - s_idx * rps)
        fh.seek(off)
        raw = _decompress_tiff_segment(fh.read(bc), comp_val)
        strip = _unpredict_block(raw, (strip_rows, w, spp), dtype, pred_val)
        y_start = max(r0, s_idx * rps)
        y_end = min(r1, (s_idx + 1) * rps)
        sub = strip[y_start - s_idx * rps : y_end - s_idx * rps, c0:c1]
        out[y_start - r0 : y_end - r0, 0:out_w] = sub[:, :, 0] if spp == 1 else sub
    return out


def write_simple_geotiff(
    out_path: Path,
    arr: np.ndarray,
    *,
    origin_x: float,
    origin_y: float,
    res_x: float,
    res_y: float,
    nodata: float | int | None = None,
    epsg_code: int = 4326,
    is_projected: bool = False,
) -> None:
    """Write a standard GeoTIFF (DEFLATE lossless) using pure Python tifffile tags."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # GeoKeyDirectoryTag (type SHORT, version=1, rev=1.0)
    # Key 1024 GTModelTypeGeoKey: 1=Projected, 2=Geographic
    # Key 1025 GTRasterTypeGeoKey: 1=PixelIsArea
    # Key 2048 GeographicTypeGeoKey OR 3072 ProjectedCSTypeGeoKey
    model_type = 1 if is_projected else 2
    cs_key = 3072 if is_projected else 2048
    geokeys = (
        1, 1, 0, 3,
        1024, 0, 1, model_type,
        1025, 0, 1, 1,
        cs_key, 0, 1, int(epsg_code),
    )
    extratags: list[tuple[int, int, int, Any, bool]] = [
        (33550, 12, 3, (float(res_x), float(res_y), 0.0), True),  # ModelPixelScaleTag (DOUBLE)
        (33922, 12, 6, (0.0, 0.0, 0.0, float(origin_x), float(origin_y), 0.0), True),  # ModelTiepointTag
        (34735, 3, len(geokeys), geokeys, True),  # GeoKeyDirectoryTag (SHORT)
    ]
    if nodata is not None:
        nd_str = f"{nodata}\x00".encode("ascii")
        extratags.append((42113, 2, len(nd_str), nd_str, True))  # GDAL_NODATA (ASCII)
    tifffile.imwrite(out_path, arr, compression="zlib", extratags=extratags)


def inspect_shapefile_pure(shp_path: Path) -> dict[str, Any]:
    sf = shapefile.Reader(str(shp_path))
    prj_path = shp_path.with_suffix(".prj")
    prj_text = prj_path.read_text(encoding="utf-8", errors="ignore").strip() if prj_path.exists() else None
    fields = [{"name": f[0], "type": f[1], "size": f[2], "decimal": f[3]} for f in sf.fields[1:]]
    sample_attrs = [sf.record(i).as_dict() for i in range(min(3, len(sf)))]
    return {
        "path": str(shp_path),
        "feature_count": len(sf),
        "shape_type": sf.shapeTypeName,
        "bbox": list(sf.bbox) if len(sf) else None,
        "prj": prj_text,
        "fields": fields,
        "sample_attributes": sample_attrs,
    }
