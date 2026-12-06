"""
ClimateGuard AI - GIS Spatial & Terrain Processing Pipeline (Day 2)
Provides reproducible DEM inspection, CRS/NoData validation, study-area clipping,
Horn's (1981) 3x3 slope (degrees) and aspect (azimuth degrees) calculation,
and Topographic Wetness Index (TWI) computation.

Uses Rasterio when available in a Python 3.11/3.12 GIS environment, and supports
ESRI ASCII Grid (.asc) + JSON sidecar metadata via NumPy for deterministic
execution in pure-NumPy environments.
"""

from dataclasses import dataclass, asdict
import heapq
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import math
import numpy as np

try:
    import rasterio
    from rasterio.mask import mask as rasterio_mask
    _HAS_RASTERIO = True
except ImportError:
    _HAS_RASTERIO = False


@dataclass
class RasterMetadata:
    """Metadata for a 2D geospatial raster."""
    crs: str
    width: int
    height: int
    cell_size_x: float
    cell_size_y: float
    origin_x: float  # Top-left X (min_lon or min_easting)
    origin_y: float  # Top-left Y (max_lat or max_northing)
    nodata: float
    dtype: str = "float32"
    data_source: str = "Unspecified"
    is_synthetic: bool = False
    is_hydrologically_conditioned: bool = False

    @property
    def bounds(self) -> Tuple[float, float, float, float]:
        """Return (min_x, min_y, max_x, max_y)."""
        min_x = self.origin_x
        max_x = self.origin_x + self.width * self.cell_size_x
        max_y = self.origin_y
        min_y = self.origin_y - self.height * self.cell_size_y
        return (min_x, min_y, max_x, max_y)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["bounds"] = self.bounds
        return d


@dataclass
class RasterDataset:
    """In-memory representation of a single-band geospatial raster."""
    data: np.ndarray  # 2D array with np.nan for NoData
    meta: RasterMetadata


@dataclass
class DEMInspectionReport:
    """Summary statistics and validation report for an inspected DEM."""
    crs: str
    width: int
    height: int
    bounds: Tuple[float, float, float, float]
    cell_size_x: float
    cell_size_y: float
    nodata_value: float
    total_pixels: int
    valid_pixels: int
    nodata_pixels: int
    min_elevation_m: Optional[float]
    max_elevation_m: Optional[float]
    mean_elevation_m: Optional[float]
    is_synthetic: bool
    data_source: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SpatialTerrainProcessor:
    """Reproducible DEM and terrain-derivative processor."""

    SUPPORTED_EXTENSIONS = {".tif", ".tiff", ".asc"}

    def validate_raster_metadata(self, meta: RasterMetadata) -> None:
        """Validate CRS, dimensions, cell sizes, and finite NoData."""
        if not meta.crs or not isinstance(meta.crs, str) or not meta.crs.strip():
            raise ValueError("Raster metadata must define a valid non-empty CRS (e.g. 'EPSG:4326' or 'EPSG:32644').")
        if meta.width <= 0 or meta.height <= 0:
            raise ValueError(f"Raster dimensions must be positive, got {meta.width}x{meta.height}.")
        if meta.cell_size_x <= 0 or meta.cell_size_y <= 0:
            raise ValueError(f"Cell sizes must be positive, got ({meta.cell_size_x}, {meta.cell_size_y}).")
        if math.isnan(meta.origin_x) or math.isnan(meta.origin_y):
            raise ValueError("Raster origin coordinates must be finite.")

    def save_ascii_grid(self, dataset: RasterDataset, path: Path) -> None:
        """
        Write a RasterDataset to ESRI ASCII Grid (.asc) + JSON metadata sidecar (.asc.meta.json).
        Ensures lossless round-trip of CRS, data_source, and is_synthetic provenance.
        """
        self.validate_raster_metadata(dataset.meta)
        path.parent.mkdir(parents=True, exist_ok=True)
        nodata_val = dataset.meta.nodata
        arr = np.where(np.isnan(dataset.data), nodata_val, dataset.data)

        xllcorner = dataset.meta.origin_x
        yllcorner = dataset.meta.origin_y - dataset.meta.height * dataset.meta.cell_size_y

        header = (
            f"ncols         {dataset.meta.width}\n"
            f"nrows         {dataset.meta.height}\n"
            f"xllcorner     {xllcorner}\n"
            f"yllcorner     {yllcorner}\n"
            f"cellsize      {dataset.meta.cell_size_x}\n"
            f"NODATA_value  {nodata_val}\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(header)
            for row in arr:
                f.write(" ".join(f"{val:.4f}" for val in row) + "\n")

        sidecar = path.with_suffix(path.suffix + ".meta.json")
        with open(sidecar, "w", encoding="utf-8") as f:
            json.dump(dataset.meta.to_dict(), f, indent=2)

    def load_dem(self, path: Path, crs_override: Optional[str] = None) -> RasterDataset:
        """
        Load a DEM raster (.tif/.tiff via Rasterio, or .asc ESRI ASCII Grid).
        Converts NoData pixels to np.nan and validates metadata.
        """
        if not path.exists():
            raise FileNotFoundError(f"DEM file not found: {path}")

        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported raster format '{ext}'. Supported: {sorted(self.SUPPORTED_EXTENSIONS)}")

        if ext in {".tif", ".tiff"}:
            if not _HAS_RASTERIO:
                raise RuntimeError(
                    "Rasterio is required to read GeoTIFF (.tif/.tiff) files. "
                    "Install GIS dependencies in a Python 3.11/3.12 environment."
                )
            with rasterio.open(path) as src:
                crs_str = crs_override or (src.crs.to_string() if src.crs else "")
                nodata = float(src.nodata) if src.nodata is not None else -9999.0
                raw = src.read(1).astype(np.float32)
                data = np.where(raw == nodata, np.nan, raw)
                transform = src.transform
                meta = RasterMetadata(
                    crs=crs_str,
                    width=src.width,
                    height=src.height,
                    cell_size_x=abs(float(transform.a)),
                    cell_size_y=abs(float(transform.e)),
                    origin_x=float(transform.c),
                    origin_y=float(transform.f),
                    nodata=nodata,
                    dtype=str(raw.dtype),
                    data_source=f"GeoTIFF ({path.name})",
                    is_synthetic=False,
                )
                self.validate_raster_metadata(meta)
                return RasterDataset(data=data, meta=meta)

        # ESRI ASCII Grid (.asc)
        return self._load_ascii_grid(path, crs_override=crs_override)

    def _load_ascii_grid(self, path: Path, crs_override: Optional[str] = None) -> RasterDataset:
        """Parse an ESRI ASCII Grid (.asc) and optional .meta.json sidecar via streaming NumPy."""
        header_keys = {
            "ncols", "nrows", "xllcorner", "yllcorner", "xllcenter", "yllcenter", "cellsize", "nodata_value"
        }
        header: Dict[str, float] = {}
        first_data_line: Optional[str] = None
        header_lines_read = 0

        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line:
                    continue
                if header_lines_read < 10:
                    parts = line.split()
                    if len(parts) == 2 and parts[0].lower() in header_keys:
                        header[parts[0].lower()] = float(parts[1])
                        header_lines_read += 1
                        continue
                first_data_line = line
                break

            has_x = ("xllcorner" in header) or ("xllcenter" in header)
            has_y = ("yllcorner" in header) or ("yllcenter" in header)
            if not {"ncols", "nrows", "cellsize"}.issubset(header.keys()) or not (has_x and has_y) or first_data_line is None:
                raise ValueError(f"Invalid ASCII grid file (missing header or raster data): {path}")

            ncols = int(header["ncols"])
            nrows = int(header["nrows"])
            if ncols <= 0 or nrows <= 0:
                raise ValueError(f"Invalid ASCII grid dimensions: {(nrows, ncols)}")

            cellsize = float(header["cellsize"])
            nodata = float(header.get("nodata_value", -9999.0))
            xll = float(header.get("xllcorner", header.get("xllcenter", 0.0)))
            yll = float(header.get("yllcorner", header.get("yllcenter", 0.0)))
            origin_y = yll + nrows * cellsize

            arr = np.empty((nrows, ncols), dtype=np.float32)
            row_idx = 0

            def _parse_and_store(row_text: str) -> None:
                nonlocal row_idx
                if row_idx >= nrows:
                    raise ValueError(
                        f"ASCII grid shape mismatch: expected {nrows} rows, got extra row at index {row_idx}."
                    )
                row_vals = np.fromstring(row_text, dtype=np.float32, sep=" ")
                if row_vals.size != ncols:
                    raise ValueError(
                        f"ASCII grid row {row_idx} column mismatch: expected {ncols}, got {row_vals.size}."
                    )
                arr[row_idx, :] = row_vals
                row_idx += 1

            _parse_and_store(first_data_line)
            for raw_line in f:
                line = raw_line.strip()
                if not line:
                    continue
                _parse_and_store(line)

        if row_idx != nrows:
            raise ValueError(f"ASCII grid shape mismatch: expected {(nrows, ncols)}, got {(row_idx, ncols)}.")

        arr[arr == np.float32(nodata)] = np.nan

        sidecar = path.with_suffix(path.suffix + ".meta.json")
        sidecar_data: Dict[str, Any] = {}
        if sidecar.exists():
            with open(sidecar, "r", encoding="utf-8") as sf:
                sidecar_data = json.load(sf)

        crs_val = crs_override or sidecar_data.get("crs", "")
        meta = RasterMetadata(
            crs=crs_val,
            width=ncols,
            height=nrows,
            cell_size_x=cellsize,
            cell_size_y=cellsize,
            origin_x=xll,
            origin_y=origin_y,
            nodata=nodata,
            dtype="float32",
            data_source=sidecar_data.get("data_source", f"ASCII Grid ({path.name})"),
            is_synthetic=bool(sidecar_data.get("is_synthetic", False)),
        )
        self.validate_raster_metadata(meta)
        return RasterDataset(data=arr, meta=meta)

    def inspect_dem(self, dataset: RasterDataset) -> DEMInspectionReport:
        """Compute summary statistics and validate DEM metadata."""
        self.validate_raster_metadata(dataset.meta)
        total = int(dataset.data.size)
        valid_mask = ~np.isnan(dataset.data)
        valid_count = int(np.sum(valid_mask))
        nodata_count = total - valid_count

        if valid_count > 0:
            valid_vals = dataset.data[valid_mask]
            min_e = round(float(np.min(valid_vals)), 3)
            max_e = round(float(np.max(valid_vals)), 3)
            mean_e = round(float(np.mean(valid_vals)), 3)
        else:
            min_e = max_e = mean_e = None

        return DEMInspectionReport(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            bounds=dataset.meta.bounds,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            nodata_value=dataset.meta.nodata,
            total_pixels=total,
            valid_pixels=valid_count,
            nodata_pixels=nodata_count,
            min_elevation_m=min_e,
            max_elevation_m=max_e,
            mean_elevation_m=mean_e,
            is_synthetic=dataset.meta.is_synthetic,
            data_source=dataset.meta.data_source,
        )

    def _point_in_polygon(self, x: float, y: float, ring: List[Tuple[float, float]]) -> bool:
        """Ray-casting point-in-polygon check."""
        inside = False
        n = len(ring) - 1
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[i + 1]
            if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-15) + x1):
                inside = not inside
        return inside

    def clip_dem_to_polygon(
        self,
        dataset: RasterDataset,
        polygon_ring: List[Tuple[float, float]],
    ) -> RasterDataset:
        """
        Clip a RasterDataset to a closed polygon ring in the same CRS as the raster.
        Crops the bounding window and masks pixels outside the polygon to np.nan.
        """
        self.validate_raster_metadata(dataset.meta)
        if len(polygon_ring) < 4 or polygon_ring[0] != polygon_ring[-1]:
            raise ValueError("polygon_ring must be a closed ring with at least 4 vertices.")

        xs = [p[0] for p in polygon_ring]
        ys = [p[1] for p in polygon_ring]
        p_min_x, p_max_x = min(xs), max(xs)
        p_min_y, p_max_y = min(ys), max(ys)

        r_min_x, r_min_y, r_max_x, r_max_y = dataset.meta.bounds
        if p_max_x <= r_min_x or p_min_x >= r_max_x or p_max_y <= r_min_y or p_min_y >= r_max_y:
            raise ValueError("Study-area polygon does not overlap raster extent.")

        cx = dataset.meta.cell_size_x
        cy = dataset.meta.cell_size_y
        ox = dataset.meta.origin_x
        oy = dataset.meta.origin_y

        col_start = max(0, int(math.floor((p_min_x - ox) / cx)))
        col_end = min(dataset.meta.width, int(math.ceil((p_max_x - ox) / cx)))
        row_start = max(0, int(math.floor((oy - p_max_y) / cy)))
        row_end = min(dataset.meta.height, int(math.ceil((oy - p_min_y) / cy)))

        if col_end <= col_start or row_end <= row_start:
            raise ValueError("Clipped raster window is empty.")

        clipped = dataset.data[row_start:row_end, col_start:col_end].copy()
        new_h, new_w = clipped.shape
        new_ox = ox + col_start * cx
        new_oy = oy - row_start * cy

        # Mask pixels whose center lies outside the polygon
        for r in range(new_h):
            py = new_oy - (r + 0.5) * cy
            for c in range(new_w):
                px = new_ox + (c + 0.5) * cx
                if not self._point_in_polygon(px, py, polygon_ring):
                    clipped[r, c] = np.nan

        new_meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=new_w,
            height=new_h,
            cell_size_x=cx,
            cell_size_y=cy,
            origin_x=new_ox,
            origin_y=new_oy,
            nodata=dataset.meta.nodata,
            dtype=dataset.meta.dtype,
            data_source=f"{dataset.meta.data_source} [Clipped]",
            is_synthetic=dataset.meta.is_synthetic,
        )
        return RasterDataset(data=clipped, meta=new_meta)

    def _cell_size_meters(self, meta: RasterMetadata) -> Tuple[float, float]:
        """Return (dx_m, dy_m) in meters, converting from degrees if CRS is EPSG:4326."""
        crs_upper = meta.crs.upper()
        if "4326" in crs_upper or "CRS84" in crs_upper:
            mid_lat = meta.origin_y - (meta.height * meta.cell_size_y) / 2.0
            dx_m = meta.cell_size_x * 111320.0 * math.cos(math.radians(mid_lat))
            dy_m = meta.cell_size_y * 111132.0
            return dx_m, dy_m
        return meta.cell_size_x, meta.cell_size_y

    def _horn_gradients(self, dataset: RasterDataset) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute Horn (1981) 3x3 finite-difference gradients (dz/dx, dz/dy).
        Propagates np.nan for borders and any 3x3 window containing NoData.
        """
        self.validate_raster_metadata(dataset.meta)
        z = dataset.data.astype(np.float64)
        if z.shape[0] < 3 or z.shape[1] < 3:
            raise ValueError("DEM must be at least 3x3 pixels to compute Horn 3x3 derivatives.")

        dx_m, dy_m = self._cell_size_meters(dataset.meta)
        dz_dx = np.full_like(z, np.nan, dtype=np.float64)
        dz_dy = np.full_like(z, np.nan, dtype=np.float64)

        a = z[0:-2, 0:-2]
        b = z[0:-2, 1:-1]
        c = z[0:-2, 2:]
        d = z[1:-1, 0:-2]
        f = z[1:-1, 2:]
        g = z[2:, 0:-2]
        h = z[2:, 1:-1]
        i = z[2:, 2:]

        dz_dx[1:-1, 1:-1] = ((c + 2.0 * f + i) - (a + 2.0 * d + g)) / (8.0 * dx_m)
        dz_dy[1:-1, 1:-1] = ((g + 2.0 * h + i) - (a + 2.0 * b + c)) / (8.0 * dy_m)
        return dz_dx, dz_dy

    def calculate_slope_degrees(self, dataset: RasterDataset) -> RasterDataset:
        """Calculate terrain slope in degrees [0, 90) using Horn's 3x3 method."""
        dz_dx, dz_dy = self._horn_gradients(dataset)
        slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
        slope_deg = np.degrees(slope_rad).astype(np.float32)

        meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            origin_x=dataset.meta.origin_x,
            origin_y=dataset.meta.origin_y,
            nodata=dataset.meta.nodata,
            dtype="float32",
            data_source=f"Derived Slope (degrees) from {dataset.meta.data_source}",
            is_synthetic=dataset.meta.is_synthetic,
        )
        return RasterDataset(data=slope_deg, meta=meta)

    def calculate_aspect_degrees(self, dataset: RasterDataset) -> RasterDataset:
        """
        Calculate terrain aspect in azimuth degrees [0, 360) clockwise from North.
        Flat pixels (dz/dx == 0 and dz/dy == 0) are assigned -1.0. NoData remains np.nan.
        """
        dz_dx, dz_dy = self._horn_gradients(dataset)
        valid = ~(np.isnan(dz_dx) | np.isnan(dz_dy))
        aspect = np.full(dataset.data.shape, np.nan, dtype=np.float32)

        # Standard GIS azimuth from North clockwise:
        # atan2(dz_dy, -dz_dx) gives math angle from East; convert to compass bearing.
        angle_deg = np.degrees(np.arctan2(dz_dy[valid], -dz_dx[valid]))
        compass = np.where(
            angle_deg < 0.0,
            90.0 - angle_deg,
            np.where(angle_deg > 90.0, 360.0 - angle_deg + 90.0, 90.0 - angle_deg),
        )
        compass = np.mod(compass, 360.0)
        flat = (dz_dx[valid] == 0.0) & (dz_dy[valid] == 0.0)
        compass = np.where(flat, -1.0, compass)
        aspect[valid] = compass.astype(np.float32)

        meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            origin_x=dataset.meta.origin_x,
            origin_y=dataset.meta.origin_y,
            nodata=dataset.meta.nodata,
            dtype="float32",
            data_source=f"Derived Aspect (azimuth deg) from {dataset.meta.data_source}",
            is_synthetic=dataset.meta.is_synthetic,
        )
        return RasterDataset(data=aspect, meta=meta)

    def calculate_twi(
        self,
        slope_dataset: RasterDataset,
        flow_accumulation_cells: np.ndarray,
        min_slope_rad: float = 0.001,
    ) -> RasterDataset:
        """
        Calculate Topographic Wetness Index: TWI = ln(a / tan(beta)),
        where a = (flow_accumulation_cells * cell_area_m2) / cell_width_m.

        Requires explicit flow_accumulation_cells array (number of upslope contributing cells >= 1)
        matching slope_dataset.data.shape. Raises ValueError if requirements are not met.
        """
        if flow_accumulation_cells is None:
            raise ValueError("TWI requires an explicit flow_accumulation_cells array.")
        if not isinstance(flow_accumulation_cells, np.ndarray):
            raise ValueError("flow_accumulation_cells must be a NumPy ndarray.")
        if flow_accumulation_cells.shape != slope_dataset.data.shape:
            raise ValueError(
                f"Shape mismatch: slope {slope_dataset.data.shape} vs flow_accumulation {flow_accumulation_cells.shape}."
            )

        valid_fa = ~np.isnan(flow_accumulation_cells)
        if np.any(flow_accumulation_cells[valid_fa] <= 0):
            raise ValueError("flow_accumulation_cells must be strictly positive (>= 1 upslope cell).")

        dx_m, dy_m = self._cell_size_meters(slope_dataset.meta)
        specific_contributing_area = (flow_accumulation_cells.astype(np.float64) * dx_m * dy_m) / dx_m

        slope_rad = np.radians(slope_dataset.data.astype(np.float64))
        tan_beta = np.maximum(np.tan(slope_rad), min_slope_rad)

        with np.errstate(invalid="ignore"):
            twi = np.log(specific_contributing_area / tan_beta).astype(np.float32)
        # Explicitly propagate NaN from either slope or flow accumulation
        invalid_mask = np.isnan(slope_dataset.data) | np.isnan(flow_accumulation_cells)
        twi = np.where(invalid_mask, np.nan, twi).astype(np.float32)

        meta = RasterMetadata(
            crs=slope_dataset.meta.crs,
            width=slope_dataset.meta.width,
            height=slope_dataset.meta.height,
            cell_size_x=slope_dataset.meta.cell_size_x,
            cell_size_y=slope_dataset.meta.cell_size_y,
            origin_x=slope_dataset.meta.origin_x,
            origin_y=slope_dataset.meta.origin_y,
            nodata=slope_dataset.meta.nodata,
            dtype="float32",
            data_source=f"Derived TWI from {slope_dataset.meta.data_source}",
            is_synthetic=slope_dataset.meta.is_synthetic,
            is_hydrologically_conditioned=slope_dataset.meta.is_hydrologically_conditioned,
        )
        return RasterDataset(data=twi, meta=meta)

    def extract_value_at_coordinate(
        self,
        dataset: RasterDataset,
        x: float,
        y: float,
    ) -> Optional[float]:
        """
        Sample a RasterDataset at (x, y) in the raster's CRS.
        Returns None if (x, y) is outside raster bounds or falls on a NoData (NaN) pixel.
        Never converts NoData to 0.0.
        """
        self.validate_raster_metadata(dataset.meta)
        if math.isnan(x) or math.isinf(x) or math.isnan(y) or math.isinf(y):
            raise ValueError("Sample coordinates must be finite numbers.")

        min_x, min_y, max_x, max_y = dataset.meta.bounds
        if x < min_x or x > max_x or y < min_y or y > max_y:
            return None

        col = int(math.floor((x - dataset.meta.origin_x) / dataset.meta.cell_size_x))
        row = int(math.floor((dataset.meta.origin_y - y) / dataset.meta.cell_size_y))
        col = min(dataset.meta.width - 1, max(0, col))
        row = min(dataset.meta.height - 1, max(0, row))

        val = float(dataset.data[row, col])
        return None if math.isnan(val) else val

    def reproject_dataset(self, dataset: RasterDataset, target_crs: str) -> RasterDataset:
        """
        Reproject a RasterDataset to target_crs.
        Uses Rasterio when available; returns a copy if already in target_crs.
        """
        self.validate_raster_metadata(dataset.meta)
        if not target_crs or not target_crs.strip():
            raise ValueError("target_crs must be a non-empty CRS string.")

        if dataset.meta.crs.strip().upper() == target_crs.strip().upper():
            return RasterDataset(
                data=dataset.data.copy(),
                meta=RasterMetadata(**asdict(dataset.meta)),
            )

        if not _HAS_RASTERIO:
            raise RuntimeError(
                f"Rasterio is required to reproject raster from {dataset.meta.crs} to {target_crs}."
            )

        from rasterio.transform import from_origin
        from rasterio.warp import Resampling, calculate_default_transform, reproject

        src_transform = from_origin(
            dataset.meta.origin_x,
            dataset.meta.origin_y,
            dataset.meta.cell_size_x,
            dataset.meta.cell_size_y,
        )
        dst_transform, dst_w, dst_h = calculate_default_transform(
            dataset.meta.crs,
            target_crs,
            dataset.meta.width,
            dataset.meta.height,
            *dataset.meta.bounds,
        )
        dst_arr = np.full((dst_h, dst_w), np.nan, dtype=np.float32)
        reproject(
            source=dataset.data.astype(np.float32),
            destination=dst_arr,
            src_transform=src_transform,
            src_crs=dataset.meta.crs,
            src_nodata=np.nan,
            dst_transform=dst_transform,
            dst_crs=target_crs,
            dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )
        new_meta = RasterMetadata(
            crs=target_crs,
            width=dst_w,
            height=dst_h,
            cell_size_x=abs(float(dst_transform.a)),
            cell_size_y=abs(float(dst_transform.e)),
            origin_x=float(dst_transform.c),
            origin_y=float(dst_transform.f),
            nodata=dataset.meta.nodata,
            dtype="float32",
            data_source=f"{dataset.meta.data_source} [Reprojected to {target_crs}]",
            is_synthetic=dataset.meta.is_synthetic,
        )
        return RasterDataset(data=dst_arr, meta=new_meta)

    def calculate_d8_flow_direction(self, dataset: RasterDataset) -> RasterDataset:
        """
        Compute D8 steepest-descent flow direction (ESRI codes: 1,2,4,8,16,32,64,128; 0=sink/flat).
        NoData pixels remain np.nan and are never treated as zero elevation.
        """
        self.validate_raster_metadata(dataset.meta)
        z = dataset.data.astype(np.float64)
        rows, cols = z.shape
        dx_m, dy_m = self._cell_size_meters(dataset.meta)
        diag_m = math.hypot(dx_m, dy_m)

        # (dr, dc, esri_code, step_distance_m)
        neighbors = [
            (0, 1, 1, dx_m),
            (1, 1, 2, diag_m),
            (1, 0, 4, dy_m),
            (1, -1, 8, diag_m),
            (0, -1, 16, dx_m),
            (-1, -1, 32, diag_m),
            (-1, 0, 64, dy_m),
            (-1, 1, 128, diag_m),
        ]

        valid_center = ~np.isnan(z)
        best_drop = np.zeros((rows, cols), dtype=np.float64)
        best_code = np.zeros((rows, cols), dtype=np.int32)

        for dr, dc, code, dist in neighbors:
            r_src_start = max(0, -dr)
            r_src_end = rows - max(0, dr)
            c_src_start = max(0, -dc)
            c_src_end = cols - max(0, dc)

            r_nb_start = max(0, dr)
            r_nb_end = rows - max(0, -dr)
            c_nb_start = max(0, dc)
            c_nb_end = cols - max(0, -dc)

            center_slice = z[r_src_start:r_src_end, c_src_start:c_src_end]
            nb_slice = z[r_nb_start:r_nb_end, c_nb_start:c_nb_end]
            slope = (center_slice - nb_slice) / dist
            better = (~np.isnan(center_slice)) & (~np.isnan(nb_slice)) & (slope > best_drop[r_src_start:r_src_end, c_src_start:c_src_end])

            drop_view = best_drop[r_src_start:r_src_end, c_src_start:c_src_end]
            code_view = best_code[r_src_start:r_src_end, c_src_start:c_src_end]
            drop_view[better] = slope[better]
            code_view[better] = code

        fdir = np.where(valid_center, best_code.astype(np.float32), np.nan).astype(np.float32)

        meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            origin_x=dataset.meta.origin_x,
            origin_y=dataset.meta.origin_y,
            nodata=dataset.meta.nodata,
            dtype="float32",
            data_source=f"Derived D8 Flow Direction from {dataset.meta.data_source}",
            is_synthetic=dataset.meta.is_synthetic,
        )
        return RasterDataset(data=fdir, meta=meta)

    def condition_dem_priority_flood(
        self,
        dataset: RasterDataset,
        epsilon: float = 1e-5,
    ) -> RasterDataset:
        """
        Hydrologically condition a DEM using Priority-Flood (Barnes, Lehman & Mulla, 2014)
        with epsilon-gradient flat resolution.

        - Seeds priority queue with all valid boundary cells (raster edges and cells adjacent to NoData).
        - Fills local depressions and enforces monotonic epsilon gradient (>= epsilon) across flats.
        - Preserves NoData (np.nan) without treating NoData as 0.0.
        - Returns a new float64 RasterDataset without mutating the original DEM.
        """
        self.validate_raster_metadata(dataset.meta)
        if epsilon < 0.0 or math.isnan(epsilon) or math.isinf(epsilon):
            raise ValueError(f"epsilon must be finite and >= 0, got {epsilon}.")

        z = dataset.data.astype(np.float64).copy()
        rows, cols = z.shape
        total = rows * cols
        z_flat = z.ravel()
        valid = ~np.isnan(z_flat)
        visited = bytearray(total)
        heap: List[Tuple[float, int]] = []

        # 8-neighbor offsets
        offsets = [
            (-1, -1), (-1, 0), (-1, 1),
            (0, -1),           (0, 1),
            (1, -1),  (1, 0),  (1, 1),
        ]

        # Seed valid edge cells and valid cells adjacent to NoData
        for r in range(rows):
            row_off = r * cols
            for c in range(cols):
                idx = row_off + c
                if not valid[idx]:
                    continue
                is_edge = (r == 0 or r == rows - 1 or c == 0 or c == cols - 1)
                if not is_edge:
                    for dr, dc in offsets:
                        nb_idx = (r + dr) * cols + (c + dc)
                        if not valid[nb_idx]:
                            is_edge = True
                            break
                if is_edge:
                    visited[idx] = 1
                    heapq.heappush(heap, (float(z_flat[idx]), idx))

        heappop = heapq.heappop
        heappush = heapq.heappush

        while heap:
            elev, idx = heappop(heap)
            r = idx // cols
            c = idx - r * cols
            for dr, dc in offsets:
                nr = r + dr
                nc = c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    nb_idx = nr * cols + nc
                    if not visited[nb_idx] and valid[nb_idx]:
                        visited[nb_idx] = 1
                        nb_val = float(z_flat[nb_idx])
                        min_allowed = elev + epsilon
                        if nb_val < min_allowed:
                            z_flat[nb_idx] = min_allowed
                            heappush(heap, (min_allowed, nb_idx))
                        else:
                            heappush(heap, (nb_val, nb_idx))

        meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            origin_x=dataset.meta.origin_x,
            origin_y=dataset.meta.origin_y,
            nodata=dataset.meta.nodata,
            dtype="float64",
            data_source=f"{dataset.meta.data_source} [Priority-Flood Conditioned, eps={epsilon}]",
            is_synthetic=dataset.meta.is_synthetic,
            is_hydrologically_conditioned=True,
        )
        return RasterDataset(data=z_flat.reshape((rows, cols)), meta=meta)

    def calculate_flow_accumulation(self, dataset: RasterDataset) -> RasterDataset:
        """
        Compute D8 upslope flow accumulation (contributing cell count >= 1 per valid pixel)
        using a memory-efficient NumPy topological frontier over flat 1D arrays.
        """
        fdir_ds = self.calculate_d8_flow_direction(dataset)
        fdir_flat = fdir_ds.data.ravel()
        rows, cols = fdir_ds.data.shape
        total = rows * cols

        code_to_delta = {
            1: (0, 1),
            2: (1, 1),
            4: (1, 0),
            8: (1, -1),
            16: (0, -1),
            32: (-1, -1),
            64: (-1, 0),
            128: (-1, 1),
        }

        valid = ~np.isnan(fdir_flat)
        target = np.full(total, -1, dtype=np.int32)
        indegree = np.zeros(total, dtype=np.int32)
        fdir_int = np.where(valid, fdir_flat, 0).astype(np.int32)
        del fdir_ds, fdir_flat

        for code, (dr, dc) in code_to_delta.items():
            src_pos = np.flatnonzero(valid & (fdir_int == code))
            if src_pos.size == 0:
                continue
            nr = (src_pos // cols) + dr
            nc = (src_pos % cols) + dc
            in_b = (nr >= 0) & (nr < rows) & (nc >= 0) & (nc < cols)
            if not np.any(in_b):
                continue
            src_pos = src_pos[in_b]
            dst_pos = (nr[in_b] * cols + nc[in_b]).astype(np.int32, copy=False)
            dst_valid = valid[dst_pos]
            src_pos = src_pos[dst_valid]
            dst_pos = dst_pos[dst_valid]
            if src_pos.size > 0:
                target[src_pos] = dst_pos
                np.add.at(indegree, dst_pos, 1)

        del fdir_int

        acc = np.where(valid, 1.0, np.nan)
        frontier = np.flatnonzero(valid & (indegree == 0)).astype(np.int32)
        del valid

        while frontier.size > 0:
            dst = target[frontier]
            has_dst = dst >= 0
            if not np.any(has_dst):
                break
            src_active = frontier[has_dst]
            dst_active = dst[has_dst]
            np.add.at(acc, dst_active, acc[src_active])
            np.add.at(indegree, dst_active, -1)
            uniq_dst = np.unique(dst_active)
            frontier = uniq_dst[indegree[uniq_dst] == 0]

        del target, indegree, frontier
        acc_arr = acc.astype(np.float32).reshape((rows, cols))
        del acc
        meta = RasterMetadata(
            crs=dataset.meta.crs,
            width=dataset.meta.width,
            height=dataset.meta.height,
            cell_size_x=dataset.meta.cell_size_x,
            cell_size_y=dataset.meta.cell_size_y,
            origin_x=dataset.meta.origin_x,
            origin_y=dataset.meta.origin_y,
            nodata=dataset.meta.nodata,
            dtype="float32",
            data_source=f"Derived D8 Flow Accumulation from {dataset.meta.data_source}",
            is_synthetic=dataset.meta.is_synthetic,
            is_hydrologically_conditioned=dataset.meta.is_hydrologically_conditioned,
        )
        return RasterDataset(data=acc_arr, meta=meta)

    def validate_station_coverage(
        self,
        dataset: RasterDataset,
        stations: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Validate whether reference stations fall within DEM extent and have non-NoData pixels."""
        self.validate_raster_metadata(dataset.meta)
        min_x, min_y, max_x, max_y = dataset.meta.bounds
        results: List[Dict[str, Any]] = []
        inside_count = 0
        valid_pixel_count = 0

        for sid, st in stations.items():
            lon = float(st.longitude)
            lat = float(st.latitude)
            in_bounds = (min_x <= lon <= max_x) and (min_y <= lat <= max_y)
            val = self.extract_value_at_coordinate(dataset, lon, lat) if in_bounds else None
            has_valid = val is not None
            if in_bounds:
                inside_count += 1
            if has_valid:
                valid_pixel_count += 1
            results.append({
                "station_id": sid,
                "latitude": lat,
                "longitude": lon,
                "is_verified_physical_gauge": False,
                "inside_raster_bounds": in_bounds,
                "has_valid_elevation_pixel": has_valid,
                "elevation_m": round(val, 2) if val is not None else None,
            })

        return {
            "total_stations": len(stations),
            "stations_inside_bounds": inside_count,
            "stations_with_valid_pixel": valid_pixel_count,
            "stations_missing_or_nodata": len(stations) - valid_pixel_count,
            "station_checks": results,
        }
