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
        """Parse an ESRI ASCII Grid (.asc) and optional .meta.json sidecar."""
        with open(path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]

        if len(lines) < 7:
            raise ValueError(f"Invalid ASCII grid file (too few lines): {path}")

        header: Dict[str, float] = {}
        data_start = 0
        for idx, line in enumerate(lines[:10]):
            parts = line.split()
            if len(parts) == 2 and parts[0].lower() in {
                "ncols", "nrows", "xllcorner", "yllcorner", "xllcenter", "yllcenter", "cellsize", "nodata_value"
            }:
                header[parts[0].lower()] = float(parts[1])
                data_start = idx + 1
            else:
                break

        ncols = int(header["ncols"])
        nrows = int(header["nrows"])
        cellsize = float(header["cellsize"])
        nodata = float(header.get("nodata_value", -9999.0))
        xll = float(header.get("xllcorner", header.get("xllcenter", 0.0)))
        yll = float(header.get("yllcorner", header.get("yllcenter", 0.0)))
        origin_y = yll + nrows * cellsize

        rows = []
        for line in lines[data_start:]:
            rows.append([float(v) for v in line.split()])

        arr = np.array(rows, dtype=np.float32)
        if arr.shape != (nrows, ncols):
            raise ValueError(f"ASCII grid shape mismatch: expected {(nrows, ncols)}, got {arr.shape}.")

        arr = np.where(arr == nodata, np.nan, arr)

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
        )
        return RasterDataset(data=twi, meta=meta)
