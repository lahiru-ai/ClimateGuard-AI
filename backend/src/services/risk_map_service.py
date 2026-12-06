"""
ClimateGuard AI - Dynamic Risk Map Point Assessment Service
Orchestrates coordinate-based weather retrieval (past/current vs. forecast),
source-verified Copernicus DEM terrain extraction, HydroRIVERS proximity,
independent Flood & Landslide risk engines, and temporal input-change tracking.

SCIENTIFIC INTEGRITY SAFEGUARDS:
- Never substitutes 0.0 for missing rainfall, soil moisture, or terrain values.
- Never describes NWP model estimates or forecasts as physical gauge observations.
- Keeps unvalidated hydrological indicators (TWI, flow accumulation) excluded from scoring.
- Keeps provisional, uncalibrated model weights and thresholds unchanged.
- Never fabricates area-wide risk polygons from point assessments.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple
import uuid

from backend.config import (
    DATA_DIR,
    KALU_GANGA_BBOX,
    KEY_MONITORING_STATIONS,
    SYSTEM_DISCLAIMER_NOTICE,
)
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.open_meteo_explorer_client import (
    ExplorerUpstreamError,
    HourlyWeatherPoint,
    OpenMeteoExplorerClient,
    PointWeatherWindowBundle,
)
from backend.src.features.data_quality import DataQualityValidator
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.gis.river_watershed_service import RiverWatershedService
from backend.src.gis.sri_lanka_boundary_validator import SriLankaBoundaryValidator
from backend.src.gis.terrain_service import TerrainService
from backend.src.models.flood_risk_engine import FloodRiskEngine
from backend.src.models.landslide_risk_engine import LandslideContextInputs, LandslideRiskEngine
from backend.src.models.uncertainty import UncertaintyReporter
from backend.src.services.weather_service import WeatherService, _weighted_soil_pct


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.asin(math.sqrt(a)), 2)


def _sum_window_mm(
    points: List[HourlyWeatherPoint],
    window_hours: int,
    min_coverage: float = 0.75,
) -> Optional[float]:
    """Sum precipitation_mm over the last `window_hours` if coverage >= min_coverage; else None."""
    if not points or window_hours <= 0:
        return None
    tail = points[-window_hours:]
    if len(tail) < max(1, math.ceil(window_hours * min_coverage)):
        return None
    vals = [p.precipitation_mm for p in tail if p.precipitation_mm is not None]
    if len(vals) < max(1, math.ceil(window_hours * min_coverage)):
        return None
    return round(sum(vals), 2)


def _max_rolling_mm(
    points: List[HourlyWeatherPoint],
    window_hours: int,
) -> Optional[float]:
    """Compute peak rolling sum over `window_hours` in a forecast series; preserve None."""
    if not points or window_hours <= 0:
        return None
    if window_hours == 1:
        vals = [p.precipitation_mm for p in points if p.precipitation_mm is not None]
        return round(max(vals), 2) if vals else None
    if len(points) < window_hours:
        return None
    best: Optional[float] = None
    for i in range(len(points) - window_hours + 1):
        chunk = [p.precipitation_mm for p in points[i : i + window_hours]]
        if all(v is not None for v in chunk):
            s = sum(float(v) for v in chunk if v is not None)
            if best is None or s > best:
                best = s
    return round(best, 2) if best is not None else None


class RiskMapService:
    """Service layer for time-aware, weather-integrated Risk Map point assessments."""

    def __init__(
        self,
        explorer_client: Optional[OpenMeteoExplorerClient] = None,
        weather_service: Optional[WeatherService] = None,
        terrain_service: Optional[TerrainService] = None,
        river_service: Optional[RiverWatershedService] = None,
        boundary_validator: Optional[SriLankaBoundaryValidator] = None,
    ):
        self.validator = DataQualityValidator()
        self.flood_engine = FloodRiskEngine(validator=self.validator)
        self.landslide_engine = LandslideRiskEngine(validator=self.validator)
        self.uncertainty_reporter = UncertaintyReporter()
        self.explorer_client = explorer_client or OpenMeteoExplorerClient()
        self.weather_service = weather_service or WeatherService(validator=self.validator)
        self.terrain_service = terrain_service or TerrainService()
        self.river_service = river_service or RiverWatershedService()
        self.boundary_validator = boundary_validator or SriLankaBoundaryValidator()
        self._cached_desinventar_summary: Optional[Dict[str, Any]] = None

    def _load_historical_context(self, within_aoi: bool) -> Dict[str, Any]:
        """Load district-level DesInventar summary if available locally, with strict limitations."""
        if self._cached_desinventar_summary is None:
            summary_path = Path(DATA_DIR) / "processed" / "desinventar" / "desinventar_validation_summary.json"
            if summary_path.is_file():
                try:
                    raw = json.loads(summary_path.read_text(encoding="utf-8"))
                    chunks = raw.get("chunk_summaries") or []
                    by_district: Dict[str, Dict[str, int]] = {}
                    for ch in chunks:
                        d = str(ch.get("district") or "Unknown")
                        h = str(ch.get("hazard") or "OTHER")
                        cnt = int(ch.get("exported_rows") or 0)
                        if cnt > 0:
                            by_district.setdefault(d, {})[h] = cnt
                    self._cached_desinventar_summary = {
                        "available": True,
                        "total_records": int(raw.get("total_records") or 0),
                        "period": "1965-2026",
                        "source": "DMC DesInventar Sri Lanka (Ratnapura & Kalutara)",
                        "by_district": by_district,
                    }
                except Exception:
                    self._cached_desinventar_summary = {"available": False}
            else:
                self._cached_desinventar_summary = {"available": False}

        base = self._cached_desinventar_summary
        if not base.get("available"):
            return {
                "available": False,
                "scope": "unavailable",
                "summary_note": "No local historical disaster event archive loaded.",
                "limitations": [
                    "Point-level historical event frequency is unavailable locally."
                ],
            }

        return {
            "available": True,
            "scope": "district_administrative_level" if within_aoi else "ratnapura_kalutara_reference_only",
            "source": base["source"],
            "period": base["period"],
            "total_records_basin_districts": base["total_records"],
            "by_district": base["by_district"],
            "summary_note": (
                "District-level DesInventar records (Ratnapura & Kalutara) provide regional context only; "
                "they are NOT GPS-pinned to this exact coordinate and are NOT used as a point probability."
            ),
            "limitations": [
                "DesInventar records are reported at administrative/GN division level with spatial and reporting-completeness limitations.",
                "Historical event counts do not calibrate or validate the provisional point risk score.",
            ],
        }

    def _nearest_station_reference(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """Find nearest Kalu Ganga monitoring reference point and its stored SQLite weather summary."""
        best_id = None
        best_dist = float("inf")
        for sid, st in KEY_MONITORING_STATIONS.items():
            d = _haversine_km(latitude, longitude, st.latitude, st.longitude)
            if d < best_dist:
                best_dist = d
                best_id = sid

        assert best_id is not None
        st = KEY_MONITORING_STATIONS[best_id]
        try:
            detail = self.weather_service.get_station_weather_detail(best_id)
        except Exception:
            detail = {"data_available": False, "data_freshness": "unavailable"}

        return {
            "station_id": st.id,
            "station_name": st.name_en,
            "district": st.district,
            "distance_km": best_dist,
            "is_verified_physical_gauge": False,
            "data_available": bool(detail.get("data_available", False)),
            "data_freshness": detail.get("data_freshness", "unavailable"),
            "data_age_hours": detail.get("data_age_hours"),
            "latest_observation_timestamp": detail.get("latest_observation_timestamp"),
            "rain_24h_mm": detail.get("rain_24h_mm"),
            "api_7d_mm": detail.get("api_7d_mm"),
            "data_source": detail.get("data_source"),
            "note": (
                "Nearest Kalu Ganga reference locality in local SQLite archive "
                "(Open-Meteo NWP model estimate, NOT a physical rain gauge)."
            ),
        }

    def _format_flood_output(
        self,
        fv: FeatureVector,
        district: Optional[str],
        now_dt: datetime,
        input_basis_note: str,
        is_forecast_projection: bool = False,
    ) -> Tuple[Dict[str, Any], Any]:
        result = self.flood_engine.assess(
            fv,
            district=district,
            is_verified_river_geometry=False,
            is_hydrology_validated=False,
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_flood_assessment(result)
        contributing = [k for k, v in result.indicators.items() if v.get("available")]
        terrain_missing = "elevation_m" in result.missing_features or "slope_degrees" in result.missing_features
        out = {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "risk_category": result.risk_category,
            "is_official_warning": False,
            "is_forecast_projection": is_forecast_projection,
            "provisional_composite_index": result.provisional_composite_index,
            "index_interpretation_note": "Uncalibrated provisional research index (0-1); NOT a probability or official warning.",
            "contributing_indicators": contributing,
            "reduced_capability_due_to_missing_terrain": terrain_missing,
            "indicators": result.indicators,
            "available_features": result.available_features,
            "missing_features": result.missing_features,
            "evidence_quality": result.evidence_quality,
            "evidence_quality_reason": result.evidence_quality_reason,
            "uncertainty_report": uncertainty.to_dict(),
            "data_provenance": result.data_sources,
            "data_freshness": "forecast_projection" if is_forecast_projection else result.data_freshness,
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
            "input_basis_note": input_basis_note,
            "disclaimer": result.disclaimer,
        }
        return out, result

    def _format_landslide_output(
        self,
        fv: FeatureVector,
        soil_moisture_pct: Optional[float],
        district: Optional[str],
        now_dt: datetime,
        input_basis_note: str,
        is_forecast_projection: bool = False,
    ) -> Tuple[Dict[str, Any], Any]:
        ctx = LandslideContextInputs(
            soil_moisture_pct=soil_moisture_pct,
            is_verified_soil_geology=False,
            is_verified_land_cover=False,
        )
        result = self.landslide_engine.assess(
            fv,
            context=ctx,
            district=district,
            is_hydrology_validated=False,
            assessment_time=now_dt,
        )
        uncertainty = self.uncertainty_reporter.build_from_landslide_assessment(result)
        contributing = [k for k, v in result.indicators.items() if v.get("available")]
        terrain_missing = "slope_degrees" in result.missing_features
        nbro_check = dict(result.nbro_reference_check)
        if fv.provenance_by_feature.get("rainfall_features") == ProvenanceLabel.SYNTHETIC_TEST_DATA.value:
            nbro_check = {
                **nbro_check,
                "criterion_level": "NOT_APPLICABLE_SYNTHETIC",
                "criterion_description": (
                    "NBRO rainfall threshold check is disabled in Synthetic Test Mode; "
                    "synthetic inputs cannot generate or imply an official NBRO warning."
                ),
                "is_official_warning": False,
            }
        elif is_forecast_projection:
            nbro_check = {
                **nbro_check,
                "scope_and_limitations": (
                    "Forecast-only NWP rainfall comparison against NBRO reference criteria; "
                    "NOT an active NBRO advisory or observed-rainfall trigger."
                ),
                "is_official_warning": False,
            }
        out = {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "station_id": result.station_id,
            "risk_category": result.risk_category,
            "is_official_warning": False,
            "is_forecast_projection": is_forecast_projection,
            "provisional_composite_index": result.provisional_composite_index,
            "index_interpretation_note": "Uncalibrated provisional research index (0-1); NOT a probability or official NBRO warning.",
            "contributing_indicators": contributing,
            "reduced_capability_due_to_missing_terrain": terrain_missing,
            "nbro_reference_check": nbro_check,
            "indicators": result.indicators,
            "available_features": result.available_features,
            "missing_features": result.missing_features,
            "evidence_quality": result.evidence_quality,
            "evidence_quality_reason": result.evidence_quality_reason,
            "uncertainty_report": uncertainty.to_dict(),
            "data_provenance": result.data_sources,
            "data_freshness": "forecast_projection" if is_forecast_projection else result.data_freshness,
            "excluded_unvalidated_indicators": result.excluded_unvalidated_indicators,
            "input_basis_note": input_basis_note,
            "disclaimer": result.disclaimer,
        }
        return out, result

    @staticmethod
    def _compute_input_signature(payload: Dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    async def assess_point(
        self,
        latitude: float,
        longitude: float,
        mode: Literal["live_weather", "synthetic_test"] = "live_weather",
        rain_1h: Optional[float] = None,
        rain_3h: Optional[float] = None,
        rain_24h: Optional[float] = None,
        rain_72h: Optional[float] = None,
        api_7d: Optional[float] = None,
        soil_moisture_pct: Optional[float] = None,
        previous_input_signature: Optional[str] = None,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Run a time-aware, weather-integrated point risk assessment for a map coordinate."""
        self.explorer_client.validate_wgs84(latitude, longitude)
        boundary = self.boundary_validator.validate(latitude, longitude)
        if not boundary.is_valid:
            raise ValueError(
                f"Coordinates ({latitude:.4f}, {longitude:.4f}) lie outside Sri Lanka land territory: "
                f"{boundary.reason}"
            )

        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        within_aoi = KALU_GANGA_BBOX.contains(latitude, longitude)

        terrain = self.terrain_service.get_point_terrain(latitude, longitude)
        river = self.river_service.get_point_river_context(latitude, longitude)
        nearest_station = self._nearest_station_reference(latitude, longitude)
        historical_context = self._load_historical_context(within_aoi)

        elev_m = terrain.get("elevation_m") if terrain.get("dem_available") else None
        slope_deg = terrain.get("slope_degrees") if terrain.get("dem_available") else None
        aspect_deg = terrain.get("aspect_degrees") if terrain.get("dem_available") else None
        district_hint = nearest_station["district"] if within_aoi else None

        if mode == "synthetic_test":
            obs_iso = now_dt.isoformat()
            prov: Dict[str, str] = {"rainfall_features": ProvenanceLabel.SYNTHETIC_TEST_DATA.value}
            if elev_m is not None or slope_deg is not None:
                prov["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value

            fv = FeatureVector(
                station_id="MAP-POINT-SYNTHETIC",
                latitude=latitude,
                longitude=longitude,
                observation_time=obs_iso,
                rain_1h_mm=rain_1h,
                rain_3h_mm=rain_3h,
                rain_24h_mm=rain_24h,
                rain_72h_mm=rain_72h,
                api_7d_mm=api_7d,
                elevation_m=elev_m,
                slope_degrees=slope_deg,
                aspect_degrees=aspect_deg,
                provenance_by_feature=prov,
            )
            basis_note = (
                "SYNTHETIC TEST MODE: Driven by user-supplied hypothetical rainfall/soil inputs "
                "(not real-world environmental observations)."
            )
            flood_out, raw_flood = self._format_flood_output(
                fv, district_hint, now_dt, basis_note, is_forecast_projection=False
            )
            landslide_out, raw_landslide = self._format_landslide_output(
                fv, soil_moisture_pct, district_hint, now_dt, basis_note, is_forecast_projection=False
            )
            consistency = self.uncertainty_reporter.check_cross_engine_consistency(raw_flood, raw_landslide)

            sig = self._compute_input_signature({
                "mode": mode,
                "lat": round(latitude, 4),
                "lon": round(longitude, 4),
                "rain_1h": rain_1h,
                "rain_3h": rain_3h,
                "rain_24h": rain_24h,
                "rain_72h": rain_72h,
                "api_7d": api_7d,
                "soil_moisture_pct": soil_moisture_pct,
                "elev_m": elev_m,
                "slope_deg": slope_deg,
            })
            unchanged = bool(previous_input_signature and previous_input_signature == sig)

            return {
                "assessment_id": str(uuid.uuid4()),
                "assessment_timestamp": now_dt.isoformat(),
                "mode": mode,
                "location": {
                    "latitude": round(latitude, 4),
                    "longitude": round(longitude, 4),
                    "within_kalu_ganga_aoi": within_aoi,
                    "assessment_scope": (
                        "kalu_ganga_study_area_prototype"
                        if within_aoi
                        else "regional_exploratory_outside_kalu_ganga"
                    ),
                    "boundary_validation": boundary.to_dict(),
                },
                "weather_summary": {
                    "weather_available": False,
                    "data_tier": "synthetic_test_data",
                    "data_source": "User-supplied synthetic test inputs",
                    "is_physical_observation": False,
                    "freshness_status": "synthetic_test",
                    "retrieval_timestamp": None,
                    "latest_observation_timestamp": obs_iso,
                    "rain_1h_mm": rain_1h,
                    "rain_3h_mm": rain_3h,
                    "rain_6h_mm": None,
                    "rain_24h_mm": rain_24h,
                    "rain_72h_mm": rain_72h,
                    "api_7d_mm": api_7d,
                    "soil_moisture_pct": soil_moisture_pct,
                    "temperature_c": None,
                    "relative_humidity_pct": None,
                    "wind_speed_kmh": None,
                    "weather_condition": None,
                    "forecast_next_24h_rain_mm": None,
                    "forecast_peak_1h_mm": None,
                    "forecast_peak_3h_mm": None,
                    "error": None,
                },
                "terrain_context": terrain,
                "river_context": river,
                "nearest_station_reference": nearest_station,
                "historical_context": historical_context,
                "current_assessment": {
                    "flood": flood_out,
                    "landslide": landslide_out,
                    "cross_engine_consistency": consistency,
                },
                "forecast_assessment": None,
                "input_data_timestamps": {
                    "weather_observation_timestamp": obs_iso,
                    "weather_retrieval_timestamp": None,
                    "forecast_window_start": None,
                    "forecast_window_end": None,
                    "dem_processing_timestamp": terrain.get("processing_timestamp"),
                },
                "input_signature": sig,
                "inputs_unchanged": unchanged,
                "change_summary": (
                    "Synthetic test inputs are unchanged since the previous assessment."
                    if unchanged
                    else "Synthetic test assessment computed from user-supplied inputs."
                ),
                "disclaimer": SYSTEM_DISCLAIMER_NOTICE["en"],
            }

        # LIVE WEATHER MODE
        weather_bundle: Optional[PointWeatherWindowBundle] = None
        weather_error: Optional[str] = None
        try:
            weather_bundle = await self.explorer_client.fetch_point_weather_window(
                latitude=latitude,
                longitude=longitude,
                past_days=3,
                forecast_hours=24,
                reference_time=now_dt,
            )
        except ExplorerUpstreamError as exc:
            weather_error = str(exc)
        except Exception as exc:
            weather_error = f"Weather retrieval failed: {exc}"

        if weather_bundle is not None and weather_bundle.past_current_hours:
            past_pts = weather_bundle.past_current_hours
            fc_pts = weather_bundle.forecast_hours
            latest_pt = past_pts[-1]
            obs_iso = latest_pt.timestamp

            r1 = _sum_window_mm(past_pts, 1, min_coverage=1.0)
            r3 = _sum_window_mm(past_pts, 3, min_coverage=0.67)
            r6 = _sum_window_mm(past_pts, 6, min_coverage=0.75)
            r24 = _sum_window_mm(past_pts, 24, min_coverage=0.75)
            r72 = _sum_window_mm(past_pts, 72, min_coverage=0.75)
            sm_pct = _weighted_soil_pct(
                weather_bundle.soil_moisture_0_to_1cm,
                weather_bundle.soil_moisture_1_to_3cm,
            )

            fc_24h = _sum_window_mm(fc_pts, min(24, len(fc_pts)), min_coverage=0.75) if fc_pts else None
            fc_peak_1h = _max_rolling_mm(fc_pts, 1)
            fc_peak_3h = _max_rolling_mm(fc_pts, 3)

            if weather_bundle.is_stale:
                freshness_status = "stale_cached_fallback"
            elif weather_bundle.is_cached:
                freshness_status = "fresh_cached"
            else:
                freshness_status = "fresh_live"

            prov_cur: Dict[str, str] = {"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value}
            if elev_m is not None or slope_deg is not None:
                prov_cur["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value

            fv_current = FeatureVector(
                station_id="MAP-POINT-NWP",
                latitude=latitude,
                longitude=longitude,
                observation_time=obs_iso,
                rain_1h_mm=r1,
                rain_3h_mm=r3,
                rain_24h_mm=r24,
                rain_72h_mm=r72,
                api_7d_mm=None,  # 7-day antecedent requires 192h; not fabricated from 72h window
                elevation_m=elev_m,
                slope_degrees=slope_deg,
                aspect_degrees=aspect_deg,
                provenance_by_feature=prov_cur,
            )
            cur_basis = (
                f"Driven by Open-Meteo NWP past/current model-estimated rainfall ({freshness_status}, "
                "NOT a physical rain gauge) and local Copernicus DEM terrain."
            )
            cur_flood, raw_cur_flood = self._format_flood_output(
                fv_current, district_hint, now_dt, cur_basis, is_forecast_projection=False
            )
            cur_landslide, raw_cur_landslide = self._format_landslide_output(
                fv_current, sm_pct, district_hint, now_dt, cur_basis, is_forecast_projection=False
            )
            cur_consistency = self.uncertainty_reporter.check_cross_engine_consistency(
                raw_cur_flood, raw_cur_landslide
            )

            forecast_assessment_block: Optional[Dict[str, Any]] = None
            fc_start = fc_pts[0].timestamp if fc_pts else None
            fc_end = fc_pts[-1].timestamp if fc_pts else None
            if fc_pts and (fc_24h is not None or fc_peak_1h is not None):
                fv_fc = FeatureVector(
                    station_id="MAP-POINT-FORECAST",
                    latitude=latitude,
                    longitude=longitude,
                    observation_time=now_dt.isoformat(),
                    rain_1h_mm=fc_peak_1h,
                    rain_3h_mm=fc_peak_3h,
                    rain_24h_mm=fc_24h,
                    rain_72h_mm=None,
                    api_7d_mm=None,
                    elevation_m=elev_m,
                    slope_degrees=slope_deg,
                    aspect_degrees=aspect_deg,
                    provenance_by_feature=prov_cur,
                )
                fc_basis = (
                    f"FORECAST PROJECTION ONLY (Next 24h Open-Meteo NWP forecast: {fc_start} to {fc_end}). "
                    "NOT observed rainfall."
                )
                fc_flood, raw_fc_flood = self._format_flood_output(
                    fv_fc, district_hint, now_dt, fc_basis, is_forecast_projection=True
                )
                fc_landslide, raw_fc_landslide = self._format_landslide_output(
                    fv_fc, sm_pct, district_hint, now_dt, fc_basis, is_forecast_projection=True
                )
                fc_consistency = self.uncertainty_reporter.check_cross_engine_consistency(
                    raw_fc_flood, raw_fc_landslide
                )
                forecast_assessment_block = {
                    "window_start": fc_start,
                    "window_end": fc_end,
                    "flood": fc_flood,
                    "landslide": fc_landslide,
                    "cross_engine_consistency": fc_consistency,
                }

            weather_summary = {
                "weather_available": True,
                "data_tier": "remote_estimate",
                "data_source": "Open-Meteo NWP Forecast/Analysis API (Model Estimate, NOT physical gauge)",
                "attribution": self.explorer_client.ATTRIBUTION,
                "is_physical_observation": False,
                "freshness_status": freshness_status,
                "is_cached": weather_bundle.is_cached,
                "is_stale": weather_bundle.is_stale,
                "cache_age_seconds": weather_bundle.cache_age_seconds,
                "retrieval_timestamp": weather_bundle.retrieval_timestamp,
                "latest_observation_timestamp": obs_iso,
                "resolved_grid_coordinates": {
                    "latitude": weather_bundle.resolved_latitude,
                    "longitude": weather_bundle.resolved_longitude,
                },
                "rain_1h_mm": r1,
                "rain_3h_mm": r3,
                "rain_6h_mm": r6,
                "rain_24h_mm": r24,
                "rain_72h_mm": r72,
                "api_7d_mm": None,
                "api_7d_note": "Unavailable for arbitrary coordinates (requires 192h continuous history).",
                "soil_moisture_pct": sm_pct,
                "temperature_c": latest_pt.temperature_c,
                "relative_humidity_pct": latest_pt.relative_humidity_pct,
                "wind_speed_kmh": latest_pt.wind_speed_kmh,
                "weather_condition": latest_pt.weather_condition,
                "forecast_next_24h_rain_mm": fc_24h,
                "forecast_peak_1h_mm": fc_peak_1h,
                "forecast_peak_3h_mm": fc_peak_3h,
                "error": None,
            }
            timestamps_meta = {
                "weather_observation_timestamp": obs_iso,
                "weather_retrieval_timestamp": weather_bundle.retrieval_timestamp,
                "forecast_window_start": fc_start,
                "forecast_window_end": fc_end,
                "dem_processing_timestamp": terrain.get("processing_timestamp"),
            }
        else:
            # Weather unavailable or API failed: preserve missing values as None -> Insufficient Data
            obs_iso = now_dt.isoformat()
            prov_missing: Dict[str, str] = {"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value}
            if elev_m is not None or slope_deg is not None:
                prov_missing["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value
            fv_empty = FeatureVector(
                station_id="MAP-POINT-UNAVAILABLE",
                latitude=latitude,
                longitude=longitude,
                observation_time=obs_iso,
                elevation_m=elev_m,
                slope_degrees=slope_deg,
                aspect_degrees=aspect_deg,
                provenance_by_feature=prov_missing,
            )
            err_note = weather_error or "No weather hours returned by Open-Meteo for this coordinate."
            miss_basis = (
                f"Weather data unavailable ({err_note}); returning Insufficient Data without fabricating rainfall."
            )
            cur_flood, raw_cur_flood = self._format_flood_output(
                fv_empty, district_hint, now_dt, miss_basis, is_forecast_projection=False
            )
            cur_landslide, raw_cur_landslide = self._format_landslide_output(
                fv_empty, None, district_hint, now_dt, miss_basis, is_forecast_projection=False
            )
            cur_consistency = self.uncertainty_reporter.check_cross_engine_consistency(
                raw_cur_flood, raw_cur_landslide
            )
            forecast_assessment_block = None
            weather_summary = {
                "weather_available": False,
                "data_tier": "unavailable",
                "data_source": "Open-Meteo NWP Forecast/Analysis API (Unavailable)",
                "attribution": self.explorer_client.ATTRIBUTION,
                "is_physical_observation": False,
                "freshness_status": "unavailable",
                "is_cached": False,
                "is_stale": False,
                "cache_age_seconds": None,
                "retrieval_timestamp": None,
                "latest_observation_timestamp": None,
                "rain_1h_mm": None,
                "rain_3h_mm": None,
                "rain_6h_mm": None,
                "rain_24h_mm": None,
                "rain_72h_mm": None,
                "api_7d_mm": None,
                "soil_moisture_pct": None,
                "temperature_c": None,
                "relative_humidity_pct": None,
                "wind_speed_kmh": None,
                "weather_condition": None,
                "forecast_next_24h_rain_mm": None,
                "forecast_peak_1h_mm": None,
                "forecast_peak_3h_mm": None,
                "error": err_note,
            }
            timestamps_meta = {
                "weather_observation_timestamp": None,
                "weather_retrieval_timestamp": None,
                "forecast_window_start": None,
                "forecast_window_end": None,
                "dem_processing_timestamp": terrain.get("processing_timestamp"),
            }

        sig = self._compute_input_signature({
            "mode": mode,
            "lat": round(latitude, 4),
            "lon": round(longitude, 4),
            "weather_available": weather_summary["weather_available"],
            "obs_ts": weather_summary["latest_observation_timestamp"],
            "rain_1h": weather_summary["rain_1h_mm"],
            "rain_3h": weather_summary["rain_3h_mm"],
            "rain_24h": weather_summary["rain_24h_mm"],
            "rain_72h": weather_summary["rain_72h_mm"],
            "fc_24h": weather_summary["forecast_next_24h_rain_mm"],
            "sm_pct": weather_summary["soil_moisture_pct"],
            "elev_m": elev_m,
            "slope_deg": slope_deg,
        })
        unchanged = bool(previous_input_signature and previous_input_signature == sig)

        return {
            "assessment_id": str(uuid.uuid4()),
            "assessment_timestamp": now_dt.isoformat(),
            "mode": mode,
            "location": {
                "latitude": round(latitude, 4),
                "longitude": round(longitude, 4),
                "within_kalu_ganga_aoi": within_aoi,
                "assessment_scope": (
                    "kalu_ganga_study_area_prototype"
                    if within_aoi
                    else "regional_exploratory_outside_kalu_ganga"
                ),
                "boundary_validation": boundary.to_dict(),
            },
            "weather_summary": weather_summary,
            "terrain_context": terrain,
            "river_context": river,
            "nearest_station_reference": nearest_station,
            "historical_context": historical_context,
            "current_assessment": {
                "flood": cur_flood,
                "landslide": cur_landslide,
                "cross_engine_consistency": cur_consistency,
            },
            "forecast_assessment": forecast_assessment_block,
            "input_data_timestamps": timestamps_meta,
            "input_signature": sig,
            "inputs_unchanged": unchanged,
            "change_summary": (
                "Assessment inputs have not changed since the previous evaluation."
                if unchanged
                else (
                    "Assessment computed using latest available weather and terrain inputs."
                    if weather_summary["weather_available"]
                    else "Weather unavailable; assessment reflects missing rainfall (Insufficient Data)."
                )
            ),
            "disclaimer": SYSTEM_DISCLAIMER_NOTICE["en"],
        }
