"""
ClimateGuard AI - Terrain Intelligence Service
Manages real DEM discovery, validation, derivative computation (slope, aspect,
D8 flow accumulation, TWI), and per-station terrain extraction.

IMPORTANT:
- Never fabricates elevation, slope, aspect, flow accumulation, or TWI values.
- Never promotes synthetic test rasters or analytical proxies to verified DEM data.
- Missing or NoData terrain values remain None (never converted to 0.0).
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

from backend.config import GEO_DIR, KEY_MONITORING_STATIONS
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.gis.spatial_processor import (
    DEMInspectionReport,
    RasterDataset,
    SpatialTerrainProcessor,
)
from backend.src.gis.study_area_validator import StudyAreaValidator


DEFAULT_DEM_DIR = GEO_DIR / "dem"


class TerrainService:
    """Loads verified DEM tiles when available and extracts station terrain derivatives."""

    def __init__(
        self,
        dem_dir: Optional[Path] = None,
        processor: Optional[SpatialTerrainProcessor] = None,
        study_area_validator: Optional[StudyAreaValidator] = None,
    ):
        self.dem_dir = Path(dem_dir) if dem_dir else DEFAULT_DEM_DIR
        self.processor = processor or SpatialTerrainProcessor()
        self.study_area_validator = study_area_validator or StudyAreaValidator()
        self._cached_summary: Optional[Dict[str, Any]] = None
        self._cached_stations: Dict[str, Dict[str, Any]] = {}

    def discover_dem_files(self) -> List[Path]:
        """Return sorted list of supported DEM files in dem_dir, preferring clipped Kalu Ganga mosaics."""
        if not self.dem_dir.exists():
            return []
        from backend.src.gis.spatial_processor import _HAS_RASTERIO

        files: List[Path] = []
        for p in sorted(self.dem_dir.iterdir()):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext not in self.processor.SUPPORTED_EXTENSIONS:
                continue
            if ext in {".tif", ".tiff"} and not _HAS_RASTERIO:
                continue
            files.append(p)

        # Prefer clipped mosaic covering both E079 and E080 over individual 1x1 degree tiles
        files.sort(key=lambda p: (0 if "clipped" in p.name.lower() else 1, p.name))
        return files

    def _unavailable_station(self, station_id: str, reason: str) -> Dict[str, Any]:
        st = KEY_MONITORING_STATIONS[station_id]
        return {
            "station_id": station_id,
            "station_name": st.name_en,
            "district": st.district,
            "latitude": st.latitude,
            "longitude": st.longitude,
            "is_verified_physical_gauge": False,
            "dem_available": False,
            "dem_source": None,
            "resolution": None,
            "elevation_m": None,
            "slope_degrees": None,
            "aspect_degrees": None,
            "flow_accumulation_available": False,
            "flow_accumulation_cells": None,
            "twi_available": False,
            "twi": None,
            "hydrologically_conditioned": False,
            "hydrology_validated": False,
            "source_dataset_status": "UNAVAILABLE",
            "raster_processing_status": "UNAVAILABLE",
            "hydrological_derivatives_status": "UNAVAILABLE",
            "research_suitability_status": "RESEARCH_PROTOTYPE_NOT_VALIDATED",
            "terrain_data_quality": "UNAVAILABLE",
            "is_synthetic": False,
            "processing_timestamp": None,
            "missing_reasons": [reason],
        }

    @staticmethod
    def _compute_file_sha256(path: Path) -> str:
        """Compute streaming SHA-256 checksum of a DEM file for content-based cache validation."""
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    def refresh_terrain_cache(self, allow_synthetic_for_testing: bool = False) -> Dict[str, Any]:
        """
        Inspect dem_dir and compute terrain derivatives if a valid non-synthetic DEM exists.
        """
        dem_files = self.discover_dem_files()
        now_iso = datetime.now(COLOMBO_TZ).isoformat()

        if not dem_files:
            reason = (
                f"No DEM files found in {self.dem_dir}. "
                "Download Copernicus DEM GLO-30 tiles (N06E079, N06E080) to enable DEM-derived terrain features."
            )
            self._cached_stations = {
                sid: self._unavailable_station(sid, reason)
                for sid in KEY_MONITORING_STATIONS.keys()
            }
            self._cached_summary = {
                "cache_schema_version": 2,
                "dem_available": False,
                "dem_source": None,
                "dem_files_found": [],
                "crs": None,
                "resolution": None,
                "aoi_verified_watershed": False,
                "flow_accumulation_available": False,
                "twi_available": False,
                "hydrologically_conditioned": False,
                "hydrology_validated": False,
                "source_dataset_status": "UNAVAILABLE",
                "raster_processing_status": "UNAVAILABLE",
                "hydrological_derivatives_status": "UNAVAILABLE",
                "research_suitability_status": "RESEARCH_PROTOTYPE_NOT_VALIDATED",
                "terrain_data_quality": "UNAVAILABLE",
                "processing_timestamp": now_iso,
                "missing_reasons": [reason],
                "product_metadata": {},
                "stations": list(self._cached_stations.values()),
            }
            return self._cached_summary

        dem_path = dem_files[0]
        cache_path = self.dem_dir / "kalu_ganga_terrain_summary.json"
        dem_stat = dem_path.stat()
        dem_sha256 = self._compute_file_sha256(dem_path)
        if cache_path.exists():
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                inspection_meta = cached.get("inspection")
                has_valid_meta = (
                    isinstance(inspection_meta, dict)
                    and isinstance(inspection_meta.get("width"), int)
                    and isinstance(inspection_meta.get("height"), int)
                    and bool(inspection_meta.get("crs"))
                )
                cached_sha = cached.get("cache_dem_sha256")
                content_matches = (
                    cached_sha == dem_sha256
                    if isinstance(cached_sha, str) and cached_sha
                    else cached.get("cache_dem_mtime_ns") == dem_stat.st_mtime_ns
                )
                if (
                    cached.get("cache_schema_version") == 2
                    and cached.get("cache_dem_file") == dem_path.name
                    and cached.get("cache_dem_size") == dem_stat.st_size
                    and content_matches
                    and has_valid_meta
                    and isinstance(cached.get("stations"), list)
                ):
                    cached.setdefault("hydrology_validated", False)
                    for st_item in cached["stations"]:
                        st_item.setdefault("hydrology_validated", False)
                    self._cached_stations = {s["station_id"]: s for s in cached["stations"]}
                    self._cached_summary = cached
                    return self._cached_summary
            except Exception:
                pass

        try:
            dem_ds = self.processor.load_dem(dem_path)
            if dem_ds.meta.is_synthetic and not allow_synthetic_for_testing:
                raise ValueError(
                    f"DEM file {dem_path.name} is marked is_synthetic=True and cannot be used as real terrain."
                )
            if "4326" not in dem_ds.meta.crs.upper() and "CRS84" not in dem_ds.meta.crs.upper():
                dem_ds = self.processor.reproject_dataset(dem_ds, "EPSG:4326")

            inspection: DEMInspectionReport = self.processor.inspect_dem(dem_ds)
            dem_meta = dem_ds.meta
            dx_m, dy_m = self.processor._cell_size_meters(dem_meta)
            res_str = f"~{round((dx_m + dy_m) / 2.0, 1)} m ({dem_meta.cell_size_x:.6f}°)"

            station_vals: Dict[str, Dict[str, Optional[float]]] = {
                sid: {
                    "elev": self.processor.extract_value_at_coordinate(dem_ds, st.longitude, st.latitude),
                    "slope": None,
                    "aspect": None,
                    "flow_acc": None,
                    "twi": None,
                }
                for sid, st in KEY_MONITORING_STATIONS.items()
            }

            slope_available = False
            flow_acc_available = False
            twi_available = False
            is_conditioned = False
            missing_reasons: List[str] = []

            if dem_meta.width >= 3 and dem_meta.height >= 3:
                aspect_ds = self.processor.calculate_aspect_degrees(dem_ds)
                for sid, st in KEY_MONITORING_STATIONS.items():
                    station_vals[sid]["aspect"] = self.processor.extract_value_at_coordinate(
                        aspect_ds, st.longitude, st.latitude
                    )
                del aspect_ds

                slope_ds = self.processor.calculate_slope_degrees(dem_ds)
                slope_available = True
                for sid, st in KEY_MONITORING_STATIONS.items():
                    station_vals[sid]["slope"] = self.processor.extract_value_at_coordinate(
                        slope_ds, st.longitude, st.latitude
                    )

                conditioned_ds = self.processor.condition_dem_priority_flood(dem_ds, epsilon=1e-5)
                is_conditioned = True
                del dem_ds

                flow_acc_ds = self.processor.calculate_flow_accumulation(conditioned_ds)
                del conditioned_ds
                flow_acc_available = True
                for sid, st in KEY_MONITORING_STATIONS.items():
                    station_vals[sid]["flow_acc"] = self.processor.extract_value_at_coordinate(
                        flow_acc_ds, st.longitude, st.latitude
                    )

                valid_fa = flow_acc_ds.data[~np.isnan(flow_acc_ds.data)]
                can_compute_twi = (
                    valid_fa.size > 0
                    and np.all(valid_fa > 0)
                    and flow_acc_ds.meta.is_hydrologically_conditioned
                )
                del valid_fa

                if can_compute_twi:
                    twi_ds = self.processor.calculate_twi(slope_ds, flow_acc_ds.data)
                    twi_available = True
                    for sid, st in KEY_MONITORING_STATIONS.items():
                        station_vals[sid]["twi"] = self.processor.extract_value_at_coordinate(
                            twi_ds, st.longitude, st.latitude
                        )
                    del twi_ds
                else:
                    missing_reasons.append("TWI unavailable: no valid conditioned positive flow accumulation cells.")

                del slope_ds, flow_acc_ds
            else:
                del dem_ds
                missing_reasons.append("DEM dimensions smaller than 3x3; slope/aspect/TWI unavailable.")

            stations_out: Dict[str, Dict[str, Any]] = {}
            for sid, st in KEY_MONITORING_STATIONS.items():
                vals = station_vals[sid]
                elev = vals["elev"]
                slope = vals["slope"]
                aspect = vals["aspect"]
                flow_acc = vals["flow_acc"]
                twi = vals["twi"]

                st_missing: List[str] = []
                if elev is None:
                    st_missing.append("Station coordinate outside DEM extent or falls on NoData pixel.")
                if slope is None:
                    st_missing.append("Slope unavailable (border or NoData neighborhood).")
                if flow_acc is None:
                    st_missing.append("Flow accumulation unavailable.")
                if twi is None:
                    st_missing.append("TWI unavailable (requires valid slope and flow accumulation).")

                st_quality = (
                    "SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY"
                    if elev is not None and slope is not None and twi is not None
                    else ("PARTIAL_TERRAIN" if elev is not None else "UNAVAILABLE")
                )

                stations_out[sid] = {
                    "station_id": sid,
                    "station_name": st.name_en,
                    "district": st.district,
                    "latitude": st.latitude,
                    "longitude": st.longitude,
                    "is_verified_physical_gauge": False,
                    "dem_available": elev is not None,
                    "dem_source": dem_meta.data_source,
                    "resolution": res_str,
                    "elevation_m": round(elev, 2) if elev is not None else None,
                    "slope_degrees": round(slope, 2) if slope is not None else None,
                    "aspect_degrees": round(aspect, 2) if aspect is not None else None,
                    "flow_accumulation_available": flow_acc is not None,
                    "flow_accumulation_cells": round(flow_acc, 1) if flow_acc is not None else None,
                    "twi_available": twi is not None,
                    "twi": round(twi, 3) if twi is not None else None,
                    "hydrologically_conditioned": is_conditioned,
                    "hydrology_validated": False,
                    "source_dataset_status": "SOURCE_VERIFIED" if elev is not None else "UNAVAILABLE",
                    "raster_processing_status": "COMPLETED" if elev is not None else "UNAVAILABLE",
                    "hydrological_derivatives_status": (
                        "CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING"
                        if flow_acc is not None
                        else "UNAVAILABLE"
                    ),
                    "research_suitability_status": "RESEARCH_PROTOTYPE_NOT_VALIDATED",
                    "terrain_data_quality": st_quality,
                    "is_synthetic": dem_meta.is_synthetic,
                    "processing_timestamp": now_iso,
                    "missing_reasons": st_missing,
                }

            any_valid = any(s["dem_available"] for s in stations_out.values())
            all_valid = all(s["dem_available"] for s in stations_out.values())
            overall_quality = (
                "SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY"
                if all_valid
                else ("PARTIAL_TERRAIN" if any_valid else "UNAVAILABLE")
            )
            sw_ver = f"NumPy {np.__version__} (SpatialTerrainProcessor)"
            nodata_policy = f"NoData ({dem_meta.nodata}) mapped to np.nan; never converted to 0.0"
            product_metadata = {
                "elevation": {
                    "source_dem": dem_meta.data_source,
                    "processing_method": "Direct DEM pixel extraction",
                    "software_version": sw_ver,
                    "resolution": res_str,
                    "crs": dem_meta.crs,
                    "nodata_policy": nodata_policy,
                    "processing_timestamp": now_iso,
                    "validation_status": "SOURCE_VERIFIED" if any_valid else "UNAVAILABLE",
                },
                "slope_aspect": {
                    "source_dem": dem_meta.data_source,
                    "processing_method": "Horn (1981) 3x3 finite difference",
                    "software_version": sw_ver,
                    "resolution": res_str,
                    "crs": dem_meta.crs,
                    "nodata_policy": nodata_policy,
                    "processing_timestamp": now_iso,
                    "validation_status": "RASTER_PROCESSED_UNVALIDATED_FIELD" if slope_available else "UNAVAILABLE",
                },
                "flow_direction_accumulation": {
                    "source_dem": dem_meta.data_source,
                    "processing_method": "Priority-Flood (Barnes et al. 2014, eps=1e-5) + D8 topological accumulation",
                    "software_version": sw_ver,
                    "resolution": res_str,
                    "crs": dem_meta.crs,
                    "nodata_policy": nodata_policy,
                    "processing_timestamp": now_iso,
                    "validation_status": "CONDITIONED_UNVALIDATED_HYDROLOGY" if flow_acc_available else "UNAVAILABLE",
                },
                "twi": {
                    "source_dem": dem_meta.data_source,
                    "processing_method": "ln(a / tan(beta)), min_slope_rad=0.001",
                    "software_version": sw_ver,
                    "resolution": res_str,
                    "crs": dem_meta.crs,
                    "nodata_policy": nodata_policy,
                    "processing_timestamp": now_iso,
                    "validation_status": "CONDITIONED_UNVALIDATED_RESEARCH_PROTOTYPE" if twi_available else "UNAVAILABLE",
                },
            }

            self._cached_stations = stations_out
            self._cached_summary = {
                "cache_schema_version": 2,
                "cache_dem_file": dem_path.name,
                "cache_dem_size": dem_stat.st_size,
                "cache_dem_sha256": dem_sha256,
                "cache_dem_mtime_ns": dem_stat.st_mtime_ns,
                "dem_available": any_valid,
                "dem_source": dem_meta.data_source,
                "dem_files_found": [p.name for p in dem_files],
                "crs": dem_meta.crs,
                "resolution": res_str,
                "inspection": inspection.to_dict(),
                "aoi_verified_watershed": False,
                "flow_accumulation_available": flow_acc_available,
                "twi_available": twi_available,
                "hydrologically_conditioned": is_conditioned,
                "hydrology_validated": False,
                "source_dataset_status": "SOURCE_VERIFIED" if any_valid else "UNAVAILABLE",
                "raster_processing_status": "COMPLETED" if any_valid else "UNAVAILABLE",
                "hydrological_derivatives_status": (
                    "CONDITIONED_PRIORITY_FLOOD_UNVALIDATED_ROUTING"
                    if flow_acc_available
                    else "UNAVAILABLE"
                ),
                "research_suitability_status": "RESEARCH_PROTOTYPE_NOT_VALIDATED",
                "terrain_data_quality": overall_quality,
                "processing_timestamp": now_iso,
                "missing_reasons": missing_reasons,
                "product_metadata": product_metadata,
                "stations": list(stations_out.values()),
            }
            if not dem_meta.is_synthetic:
                try:
                    cache_path.write_text(json.dumps(self._cached_summary, indent=2), encoding="utf-8")
                except OSError:
                    pass
            return self._cached_summary

        except Exception as exc:
            err_reason = f"Failed to load/process DEM '{dem_path.name}': {exc}"
            self._cached_stations = {
                sid: self._unavailable_station(sid, err_reason)
                for sid in KEY_MONITORING_STATIONS.keys()
            }
            self._cached_summary = {
                "dem_available": False,
                "dem_source": None,
                "dem_files_found": [p.name for p in dem_files],
                "crs": None,
                "resolution": None,
                "aoi_verified_watershed": False,
                "flow_accumulation_available": False,
                "twi_available": False,
                "terrain_data_quality": "UNAVAILABLE",
                "processing_timestamp": now_iso,
                "missing_reasons": [err_reason],
                "stations": list(self._cached_stations.values()),
            }
            return self._cached_summary

    def get_terrain_summary(self) -> Dict[str, Any]:
        if self._cached_summary is None:
            return self.refresh_terrain_cache()
        return self._cached_summary

    def get_station_terrain(self, station_id: str) -> Dict[str, Any]:
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")
        if not self._cached_stations:
            self.refresh_terrain_cache()
        return self._cached_stations[station_id]

    def get_point_terrain(
        self,
        latitude: float,
        longitude: float,
        allow_synthetic_for_testing: bool = False,
    ) -> Dict[str, Any]:
        """
        Extract source-verified DEM elevation, slope, and aspect at an arbitrary (lat, lon)
        coordinate using a fast 3x3 windowed read when GeoTIFF + rasterio are available.
        Hydrological routing derivatives (flow accumulation, TWI) remain excluded (unvalidated).
        """
        dem_files = self.discover_dem_files()
        now_iso = datetime.now(COLOMBO_TZ).isoformat()
        if not dem_files:
            return {
                "latitude": latitude,
                "longitude": longitude,
                "dem_available": False,
                "dem_source": None,
                "resolution": None,
                "elevation_m": None,
                "slope_degrees": None,
                "aspect_degrees": None,
                "hydrologically_conditioned": False,
                "hydrology_validated": False,
                "source_dataset_status": "UNAVAILABLE",
                "terrain_data_quality": "UNAVAILABLE",
                "processing_timestamp": now_iso,
                "missing_reasons": [
                    "No DEM files found locally; elevation and slope remain unavailable."
                ],
            }

        dem_path = dem_files[0]
        from backend.src.gis.spatial_processor import RasterMetadata, _HAS_RASTERIO

        try:
            elev: Optional[float] = None
            slope: Optional[float] = None
            aspect: Optional[float] = None
            dem_source = "Copernicus DEM GLO-30 (ESA / Airbus, EGM2008, clipped to Kalu Ganga AOI)"
            res_str = None
            is_synthetic = False

            if dem_path.suffix.lower() in {".tif", ".tiff"} and _HAS_RASTERIO:
                import rasterio
                from rasterio.windows import Window

                with rasterio.open(dem_path) as src:
                    crs_str = str(src.crs) if src.crs else "EPSG:4326"
                    tags = src.tags()
                    if str(tags.get("is_synthetic", "")).lower() == "true":
                        is_synthetic = True
                    if is_synthetic and not allow_synthetic_for_testing:
                        raise ValueError(f"DEM file {dem_path.name} is synthetic and cannot be used operationally.")
                    if tags.get("data_source"):
                        dem_source = str(tags["data_source"])

                    bounds = src.bounds
                    if not (bounds.left <= longitude <= bounds.right and bounds.bottom <= latitude <= bounds.top):
                        return {
                            "latitude": latitude,
                            "longitude": longitude,
                            "dem_available": False,
                            "dem_source": dem_source,
                            "resolution": None,
                            "elevation_m": None,
                            "slope_degrees": None,
                            "aspect_degrees": None,
                            "hydrologically_conditioned": False,
                            "hydrology_validated": False,
                            "source_dataset_status": "OUTSIDE_DEM_EXTENT",
                            "terrain_data_quality": "UNAVAILABLE",
                            "processing_timestamp": now_iso,
                            "missing_reasons": [
                                "Selected coordinate is outside the clipped Kalu Ganga Copernicus DEM extent."
                            ],
                        }

                    row, col = src.index(longitude, latitude)
                    if not (0 <= row < src.height and 0 <= col < src.width):
                        return {
                            "latitude": latitude,
                            "longitude": longitude,
                            "dem_available": False,
                            "dem_source": dem_source,
                            "resolution": None,
                            "elevation_m": None,
                            "slope_degrees": None,
                            "aspect_degrees": None,
                            "hydrologically_conditioned": False,
                            "hydrology_validated": False,
                            "source_dataset_status": "OUTSIDE_DEM_EXTENT",
                            "terrain_data_quality": "UNAVAILABLE",
                            "processing_timestamp": now_iso,
                            "missing_reasons": [
                                "Selected coordinate is outside the clipped Kalu Ganga Copernicus DEM pixel grid."
                            ],
                        }

                    cell_x = abs(float(src.transform.a))
                    cell_y = abs(float(src.transform.e))
                    nodata = float(src.nodata) if src.nodata is not None else None
                    has_3x3 = 1 <= row < src.height - 1 and 1 <= col < src.width - 1

                    if has_3x3:
                        win = Window(col - 1, row - 1, 3, 3)
                        arr = src.read(1, window=win).astype(np.float32)
                        if nodata is not None:
                            arr = np.where(arr == nodata, np.nan, arr)
                        win_transform = src.window_transform(win)
                        patch_meta = RasterMetadata(
                            crs=crs_str,
                            width=3,
                            height=3,
                            cell_size_x=cell_x,
                            cell_size_y=cell_y,
                            origin_x=float(win_transform.c),
                            origin_y=float(win_transform.f),
                            nodata=nodata,
                            dtype="float32",
                            data_source=dem_source,
                            is_synthetic=is_synthetic,
                        )
                        patch_ds = RasterDataset(data=arr, meta=patch_meta)
                        dx_m, dy_m = self.processor._cell_size_meters(patch_meta)
                        res_str = f"~{round((dx_m + dy_m) / 2.0, 1)} m ({cell_x:.6f}°)"
                        center_val = float(arr[1, 1])
                        if not np.isnan(center_val):
                            elev = round(center_val, 2)
                            slope_ds = self.processor.calculate_slope_degrees(patch_ds)
                            aspect_ds = self.processor.calculate_aspect_degrees(patch_ds)
                            s_val = float(slope_ds.data[1, 1])
                            a_val = float(aspect_ds.data[1, 1])
                            if not np.isnan(s_val):
                                slope = round(s_val, 2)
                            if not np.isnan(a_val):
                                aspect = round(a_val, 2)
                    else:
                        win = Window(col, row, 1, 1)
                        arr = src.read(1, window=win).astype(np.float32)
                        val = float(arr[0, 0])
                        if nodata is not None and val == nodata:
                            val = float("nan")
                        if not np.isnan(val):
                            elev = round(val, 2)
            else:
                dem_ds = self.processor.load_dem(dem_path)
                if dem_ds.meta.is_synthetic and not allow_synthetic_for_testing:
                    raise ValueError(f"DEM file {dem_path.name} is synthetic and cannot be used operationally.")
                dem_source = dem_ds.meta.data_source
                dx_m, dy_m = self.processor._cell_size_meters(dem_ds.meta)
                res_str = f"~{round((dx_m + dy_m) / 2.0, 1)} m ({dem_ds.meta.cell_size_x:.6f}°)"
                raw_elev = self.processor.extract_value_at_coordinate(dem_ds, longitude, latitude)
                if raw_elev is not None:
                    elev = round(raw_elev, 2)
                if elev is not None and dem_ds.meta.width >= 3 and dem_ds.meta.height >= 3:
                    slope_ds = self.processor.calculate_slope_degrees(dem_ds)
                    aspect_ds = self.processor.calculate_aspect_degrees(dem_ds)
                    raw_s = self.processor.extract_value_at_coordinate(slope_ds, longitude, latitude)
                    raw_a = self.processor.extract_value_at_coordinate(aspect_ds, longitude, latitude)
                    if raw_s is not None:
                        slope = round(raw_s, 2)
                    if raw_a is not None:
                        aspect = round(raw_a, 2)

            missing_reasons: List[str] = []
            if elev is None:
                missing_reasons.append("DEM pixel is NoData or outside valid coverage at this coordinate.")
            if slope is None:
                missing_reasons.append("Slope unavailable (border or NoData neighborhood).")

            return {
                "latitude": latitude,
                "longitude": longitude,
                "dem_available": elev is not None,
                "dem_source": dem_source,
                "resolution": res_str,
                "elevation_m": elev,
                "slope_degrees": slope,
                "aspect_degrees": aspect,
                "hydrologically_conditioned": False,
                "hydrology_validated": False,
                "source_dataset_status": "SOURCE_VERIFIED" if elev is not None else "UNAVAILABLE",
                "terrain_data_quality": (
                    "SOURCE_VERIFIED_UNVALIDATED_HYDROLOGY"
                    if elev is not None and slope is not None
                    else ("PARTIAL_TERRAIN" if elev is not None else "UNAVAILABLE")
                ),
                "processing_timestamp": now_iso,
                "missing_reasons": missing_reasons,
            }
        except Exception as exc:
            return {
                "latitude": latitude,
                "longitude": longitude,
                "dem_available": False,
                "dem_source": None,
                "resolution": None,
                "elevation_m": None,
                "slope_degrees": None,
                "aspect_degrees": None,
                "hydrologically_conditioned": False,
                "hydrology_validated": False,
                "source_dataset_status": "UNAVAILABLE",
                "terrain_data_quality": "UNAVAILABLE",
                "processing_timestamp": now_iso,
                "missing_reasons": [f"Failed to extract DEM terrain: {exc}"],
            }
