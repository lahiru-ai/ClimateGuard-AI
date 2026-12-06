"""
ClimateGuard AI - Automated Weather Collection & Feature Bridge Service (Day 15)
Connects OpenMeteoCollector -> SQLite/PostgreSQL WeatherRepository -> DataQualityValidator
-> CausalFeatureEngineer without fabricating observations or mixing forecasts into history.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
import math
import os
from typing import Any, Dict, List, Optional, Tuple
import uuid

from backend.config import KEY_MONITORING_STATIONS, StationInfo
from backend.src.data.elevation_service import elevation_service
from backend.src.data.open_meteo_collector import (
    COLOMBO_TZ,
    DataFetchError,
    OpenMeteoCollector,
)
from backend.src.data.weather_repository import (
    CollectionRunRecord,
    SQLiteWeatherRepository,
    StationCollectionLogRecord,
    WeatherObservationRecord,
    WeatherRepository,
)
from backend.src.features.data_quality import (
    DataQualityError,
    DataQualityValidator,
    RainfallObservation,
)
from backend.src.features.feature_engineer import CausalFeatureEngineer
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel

logger = logging.getLogger(__name__)


def _to_soil_pct(val: Optional[float]) -> Optional[float]:
    """Convert volumetric soil moisture (m3/m3) to % of nominal 0.45 m3/m3; preserve None."""
    if val is None:
        return None
    return round(min(100.0, max(0.0, (float(val) / 0.45) * 100.0)), 1)


def _weighted_soil_pct(v1: Optional[float], v2: Optional[float]) -> Optional[float]:
    """Combine two depth layers (0.4 / 0.6) without treating missing as 0.0."""
    p1 = _to_soil_pct(v1)
    p2 = _to_soil_pct(v2)
    if p1 is not None and p2 is not None:
        return round(p1 * 0.4 + p2 * 0.6, 1)
    if p1 is not None:
        return p1
    if p2 is not None:
        return p2
    return None


class WeatherService:
    """Orchestrates automated Open-Meteo collection, validation, storage, and feature extraction."""

    DATA_SOURCE_LABEL = "Open-Meteo NWP Forecast/Analysis (Model Estimate, NOT physical rain gauge)"
    ATTRIBUTION = "Weather data by Open-Meteo.com (CC-BY 4.0)"

    def __init__(
        self,
        repository: Optional[WeatherRepository] = None,
        collector: Optional[OpenMeteoCollector] = None,
        validator: Optional[DataQualityValidator] = None,
        feature_engineer: Optional[CausalFeatureEngineer] = None,
        stale_after_hours: Optional[float] = None,
        past_days: Optional[int] = None,
    ):
        self.repository = repository or SQLiteWeatherRepository()
        self.collector = collector or OpenMeteoCollector(timeout_seconds=8.0)
        self.validator = validator or DataQualityValidator()
        self.feature_engineer = feature_engineer or CausalFeatureEngineer(validator=self.validator)
        self.stale_after_hours = (
            stale_after_hours
            if stale_after_hours is not None
            else float(os.getenv("CG_WEATHER_STALE_HOURS", "3.0"))
        )
        raw_past = past_days if past_days is not None else int(os.getenv("CG_WEATHER_PAST_DAYS", "8"))
        self.past_days = max(1, min(92, raw_past))

    def _validate_soil_moisture(self, val: Any, field_name: str) -> Optional[float]:
        if val is None:
            return None
        if not isinstance(val, (int, float)):
            raise DataQualityError(f"Invalid {field_name} type: {type(val).__name__}")
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return None
        if fval < 0.0 or fval > 1.0:
            raise DataQualityError(f"Out-of-range {field_name} value: {fval} m3/m3")
        return round(fval, 4)

    def _validate_temperature(self, val: Any) -> Optional[float]:
        if val is None:
            return None
        if not isinstance(val, (int, float)):
            raise DataQualityError(f"Invalid temperature_2m type: {type(val).__name__}")
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return None
        if fval < -50.0 or fval > 60.0:
            raise DataQualityError(f"Unrealistic temperature_2m value: {fval} C")
        return round(fval, 2)

    def validate_and_split_payload(
        self,
        station_id: str,
        payload: Dict[str, Any],
        collection_time: Optional[datetime] = None,
        reference_time: Optional[datetime] = None,
    ) -> List[WeatherObservationRecord]:
        """
        Validate raw Open-Meteo hourly payload and split into past/current (is_forecast=False)
        and future forecast (is_forecast=True) WeatherObservationRecords.
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station: StationInfo = KEY_MONITORING_STATIONS[station_id]
        elevation_service.validate_coordinates(station.latitude, station.longitude)

        hourly = payload.get("hourly")
        if not isinstance(hourly, dict):
            raise DataFetchError("Invalid Open-Meteo payload: missing 'hourly' object.")

        hourly_units = payload.get("hourly_units", {})
        precip_unit = hourly_units.get("precipitation", "mm")
        if precip_unit != "mm":
            raise DataQualityError(f"Unsupported precipitation unit '{precip_unit}'; expected 'mm'.")

        temp_unit = hourly_units.get("temperature_2m", "°C")
        if temp_unit not in ("°C", "C", "celsius"):
            raise DataQualityError(f"Unsupported temperature unit '{temp_unit}'; expected Celsius.")

        times = hourly.get("time", [])
        precip_arr = hourly.get("precipitation", [])
        rain_arr = hourly.get("rain", [])
        sm_0_1 = hourly.get("soil_moisture_0_to_1cm", [])
        sm_1_3 = hourly.get("soil_moisture_1_to_3cm", [])
        sm_3_9 = hourly.get("soil_moisture_3_to_9cm", [])
        sm_9_27 = hourly.get("soil_moisture_9_to_27cm", [])
        temp_arr = hourly.get("temperature_2m", [])

        if not times or not precip_arr or len(times) != len(precip_arr):
            raise DataFetchError(
                "Invalid Open-Meteo payload: 'time' and 'precipitation' arrays missing or mismatched."
            )

        col_dt = (collection_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        ref_dt = (reference_time or col_dt).astimezone(COLOMBO_TZ)
        ref_hour = ref_dt.replace(minute=0, second=0, microsecond=0)

        records: List[WeatherObservationRecord] = []
        seen_ts: set[str] = set()

        for idx, t_raw in enumerate(times):
            obs_dt = self.validator.parse_and_normalize_timestamp(t_raw)
            obs_iso = obs_dt.isoformat()
            if obs_iso in seen_ts:
                continue
            seen_ts.add(obs_iso)

            precip_mm = self.validator.convert_rainfall_to_mm(
                precip_arr[idx], unit=precip_unit, temporal_resolution="hourly"
            )
            rain_mm = (
                self.validator.convert_rainfall_to_mm(
                    rain_arr[idx], unit=precip_unit, temporal_resolution="hourly"
                )
                if idx < len(rain_arr)
                else None
            )

            s_0_1 = self._validate_soil_moisture(
                sm_0_1[idx] if idx < len(sm_0_1) else None, "soil_moisture_0_to_1cm"
            )
            s_1_3 = self._validate_soil_moisture(
                sm_1_3[idx] if idx < len(sm_1_3) else None, "soil_moisture_1_to_3cm"
            )
            s_3_9 = self._validate_soil_moisture(
                sm_3_9[idx] if idx < len(sm_3_9) else None, "soil_moisture_3_to_9cm"
            )
            s_9_27 = self._validate_soil_moisture(
                sm_9_27[idx] if idx < len(sm_9_27) else None, "soil_moisture_9_to_27cm"
            )
            temp_c = self._validate_temperature(temp_arr[idx] if idx < len(temp_arr) else None)

            is_forecast = obs_dt > ref_hour
            records.append(
                WeatherObservationRecord(
                    station_id=station_id,
                    latitude=station.latitude,
                    longitude=station.longitude,
                    observation_timestamp=obs_iso,
                    collection_timestamp=col_dt.isoformat(),
                    precipitation_mm=precip_mm,
                    rain_mm=rain_mm,
                    soil_moisture_0_to_1cm=s_0_1,
                    soil_moisture_1_to_3cm=s_1_3,
                    soil_moisture_3_to_9cm=s_3_9,
                    soil_moisture_9_to_27cm=s_9_27,
                    temperature_2m_c=temp_c,
                    data_source=self.DATA_SOURCE_LABEL,
                    provenance=ProvenanceLabel.MODEL_ESTIMATED.value,
                    is_synthetic=False,
                    validation_status="VALIDATED",
                    is_forecast=is_forecast,
                )
            )

        return records

    def collect_station(
        self,
        station_id: str,
        reference_time: Optional[datetime] = None,
    ) -> int:
        """
        Fetch, validate, and persist weather observations + forecasts for one station.
        Never uses synthetic fallback and never converts errors into zero rainfall.
        """
        col_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        payload, _ = self.collector.fetch_raw_payload(station_id, past_days=self.past_days)
        records = self.validate_and_split_payload(
            station_id=station_id,
            payload=payload,
            collection_time=col_dt,
            reference_time=reference_time,
        )
        return self.repository.upsert_observations(records)

    def collect_all_stations(
        self,
        trigger_type: str = "scheduled",
        reference_time: Optional[datetime] = None,
    ) -> CollectionRunRecord:
        """
        Collect weather data across all 9 configured Kalu Ganga reference locations.
        Records individual station successes/failures without fabricating data on failure.
        """
        run_id = str(uuid.uuid4())
        started_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        station_ids = list(KEY_MONITORING_STATIONS.keys())
        succeeded = 0
        failed = 0
        errors: List[str] = []

        for station_id in station_ids:
            attempt_dt = datetime.now(COLOMBO_TZ)
            try:
                count = self.collect_station(station_id, reference_time=reference_time)
                succeeded += 1
                self.repository.record_station_log(
                    StationCollectionLogRecord(
                        run_id=run_id,
                        station_id=station_id,
                        collected_at=attempt_dt.isoformat(),
                        status="success",
                        records_stored=count,
                        error_message=None,
                    )
                )
            except (DataFetchError, DataQualityError, ValueError, KeyError) as exc:
                failed += 1
                msg = f"{station_id}: {exc}"
                errors.append(msg)
                logger.warning("Weather collection failed for %s: %s", station_id, exc)
                self.repository.record_station_log(
                    StationCollectionLogRecord(
                        run_id=run_id,
                        station_id=station_id,
                        collected_at=attempt_dt.isoformat(),
                        status="failed",
                        records_stored=0,
                        error_message=str(exc),
                    )
                )

        completed_dt = datetime.now(COLOMBO_TZ)
        if failed == 0:
            status = "success"
        elif succeeded > 0:
            status = "partial_failure"
        else:
            status = "failed"

        run = CollectionRunRecord(
            run_id=run_id,
            started_at=started_dt.isoformat(),
            completed_at=completed_dt.isoformat(),
            trigger_type=trigger_type,
            stations_attempted=len(station_ids),
            stations_succeeded=succeeded,
            stations_failed=failed,
            status=status,
            error_summary="; ".join(errors) if errors else None,
        )
        self.repository.record_collection_run(run)
        return run

    def compute_freshness(
        self,
        observation_timestamp: Optional[str],
        now: Optional[datetime] = None,
    ) -> Tuple[str, Optional[float]]:
        """Evaluate data age and freshness ('fresh', 'aging', 'stale', 'future_timestamp', 'unavailable')."""
        if not observation_timestamp:
            return "unavailable", None
        obs_dt = self.validator.parse_and_normalize_timestamp(observation_timestamp)
        now_dt = (now or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        age_hours = round((now_dt - obs_dt).total_seconds() / 3600.0, 2)
        if age_hours < -0.25:
            return "future_timestamp", age_hours
        if age_hours <= self.stale_after_hours:
            return "fresh", max(0.0, age_hours)
        if age_hours <= max(self.stale_after_hours * 2.0, 6.0):
            return "aging", age_hours
        return "stale", age_hours

    def build_station_features(
        self,
        station_id: str,
        reference_time: Optional[datetime] = None,
    ) -> Tuple[Optional[FeatureVector], Dict[str, Any]]:
        """
        Bridge stored past/current WeatherObservationRecords -> CausalFeatureEngineer -> FeatureVector.
        Strictly excludes future forecast rows (is_forecast=False and obs_dt <= current_hour).
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        current_hour = now_dt.replace(minute=0, second=0, microsecond=0)

        stored_past = self.repository.get_observations(station_id, is_forecast=False, limit=240)
        causal_records: List[WeatherObservationRecord] = []
        for rec in stored_past:
            if rec.is_synthetic or rec.is_forecast:
                continue
            obs_dt = self.validator.parse_and_normalize_timestamp(rec.observation_timestamp)
            if obs_dt <= current_hour:
                causal_records.append(rec)

        if not causal_records:
            return None, {
                "data_available": False,
                "data_freshness": "unavailable",
                "data_age_hours": None,
                "history_hours_count": 0,
                "api_7d_available": False,
                "api_7d_status_reason": "Unavailable: no past/current weather observations stored.",
                "soil_moisture_0_to_7cm_pct": None,
                "soil_moisture_7_to_28cm_pct": None,
                "soil_moisture_0_to_1cm": None,
                "soil_moisture_1_to_3cm": None,
                "soil_moisture_3_to_9cm": None,
                "soil_moisture_9_to_27cm": None,
                "temperature_2m_c": None,
                "latest_observation_timestamp": None,
                "latest_collection_timestamp": None,
                "data_source": self.DATA_SOURCE_LABEL,
                "provenance": ProvenanceLabel.MODEL_ESTIMATED.value,
                "is_synthetic": False,
            }

        rainfall_obs: List[RainfallObservation] = []
        for rec in causal_records:
            obs_dt = self.validator.parse_and_normalize_timestamp(rec.observation_timestamp)
            rainfall_obs.append(
                RainfallObservation(
                    station_id=rec.station_id,
                    timestamp=obs_dt,
                    latitude=rec.latitude,
                    longitude=rec.longitude,
                    rainfall_mm=rec.precipitation_mm,
                    temporal_resolution="hourly",
                    spatial_resolution="~11 km (Open-Meteo NWP grid)",
                    provenance_label=ProvenanceLabel.MODEL_ESTIMATED,
                    source=rec.data_source,
                )
            )

        vectors = self.feature_engineer.build_feature_vectors(rainfall_obs)
        latest_fv = vectors[-1] if vectors else None

        # causal_records is ordered DESC by observation_timestamp
        latest_rec = max(
            causal_records,
            key=lambda r: self.validator.parse_and_normalize_timestamp(r.observation_timestamp),
        )
        freshness, age_hours = self.compute_freshness(latest_rec.observation_timestamp, now=now_dt)

        sm_surface = _weighted_soil_pct(
            latest_rec.soil_moisture_0_to_1cm, latest_rec.soil_moisture_1_to_3cm
        )
        sm_deep = _weighted_soil_pct(
            latest_rec.soil_moisture_3_to_9cm, latest_rec.soil_moisture_9_to_27cm
        )
        history_hours_count = len(causal_records)
        api_7d_available = latest_fv is not None and latest_fv.api_7d_mm is not None
        if api_7d_available:
            api_7d_reason = f"Available (7 prior 24h blocks computed from {history_hours_count}h history)."
        else:
            api_7d_reason = (
                f"Unavailable: 7-day API requires 192h (7 prior 24h blocks <=25% missing); "
                f"currently {history_hours_count}h stored."
            )

        meta = {
            "data_available": True,
            "data_freshness": freshness,
            "data_age_hours": age_hours,
            "history_hours_count": history_hours_count,
            "api_7d_available": api_7d_available,
            "api_7d_status_reason": api_7d_reason,
            "soil_moisture_0_to_7cm_pct": sm_surface,
            "soil_moisture_7_to_28cm_pct": sm_deep,
            "soil_moisture_0_to_1cm": latest_rec.soil_moisture_0_to_1cm,
            "soil_moisture_1_to_3cm": latest_rec.soil_moisture_1_to_3cm,
            "soil_moisture_3_to_9cm": latest_rec.soil_moisture_3_to_9cm,
            "soil_moisture_9_to_27cm": latest_rec.soil_moisture_9_to_27cm,
            "temperature_2m_c": latest_rec.temperature_2m_c,
            "latest_observation_timestamp": latest_rec.observation_timestamp,
            "latest_collection_timestamp": latest_rec.collection_timestamp,
            "data_source": latest_rec.data_source,
            "provenance": latest_rec.provenance,
            "is_synthetic": False,
        }
        return latest_fv, meta

    def get_station_weather_detail(
        self,
        station_id: str,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Return latest weather summary, engineered rainfall accumulations, and forecast preview for one station."""
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station = KEY_MONITORING_STATIONS[station_id]
        fv, meta = self.build_station_features(station_id, reference_time=reference_time)
        forecast_rows = self.get_station_forecast(station_id, limit=24, reference_time=reference_time)

        forecast_next_24h_vals = [
            r["precipitation_mm"] for r in forecast_rows if r["precipitation_mm"] is not None
        ]
        forecast_next_24h_mm = (
            round(sum(forecast_next_24h_vals), 2) if forecast_next_24h_vals else None
        )

        if not meta["data_available"]:
            quality_status = "UNAVAILABLE"
        elif meta["data_freshness"] == "stale":
            quality_status = "STALE"
        elif (fv and (fv.missing_hours_24h > 0 or fv.missing_hours_72h > 0)) or not meta["api_7d_available"]:
            quality_status = "PARTIAL_MISSING"
        else:
            quality_status = "VALID"

        return {
            "station_id": station.id,
            "station_name": station.name_en,
            "district": station.district,
            "latitude": station.latitude,
            "longitude": station.longitude,
            "is_verified_physical_gauge": False,
            "is_physical_gauge": False,
            "location_note": "Approximate town/locality reference point (not a surveyed physical gauge).",
            "data_available": meta["data_available"],
            "data_quality_status": quality_status,
            "data_freshness": meta["data_freshness"],
            "data_age_hours": meta["data_age_hours"],
            "history_hours_count": meta["history_hours_count"],
            "latest_observation_timestamp": meta["latest_observation_timestamp"],
            "latest_collection_timestamp": meta["latest_collection_timestamp"],
            "temperature_2m_c": meta["temperature_2m_c"],
            "rain_1h_mm": fv.rain_1h_mm if fv else None,
            "rain_3h_mm": fv.rain_3h_mm if fv else None,
            "rain_6h_mm": fv.rain_6h_mm if fv else None,
            "rain_24h_mm": fv.rain_24h_mm if fv else None,
            "rain_72h_mm": fv.rain_72h_mm if fv else None,
            "api_7d_mm": fv.api_7d_mm if fv else None,
            "api_7d_available": meta["api_7d_available"],
            "api_7d_status_reason": meta["api_7d_status_reason"],
            "missing_hours_24h": fv.missing_hours_24h if fv else None,
            "missing_hours_72h": fv.missing_hours_72h if fv else None,
            "soil_moisture_0_to_7cm_pct": meta["soil_moisture_0_to_7cm_pct"],
            "soil_moisture_7_to_28cm_pct": meta["soil_moisture_7_to_28cm_pct"],
            "soil_moisture_0_to_1cm": meta["soil_moisture_0_to_1cm"],
            "soil_moisture_1_to_3cm": meta["soil_moisture_1_to_3cm"],
            "soil_moisture_3_to_9cm": meta["soil_moisture_3_to_9cm"],
            "soil_moisture_9_to_27cm": meta["soil_moisture_9_to_27cm"],
            "soil_moisture_unit_raw": "m³/m³",
            "soil_moisture_pct_basis": "% of nominal 0.45 m³/m³ porosity (uncalibrated)",
            "forecast_next_24h_rain_mm": forecast_next_24h_mm,
            "forecast_hours_count": len(forecast_rows),
            "data_tier": "remote_estimate",
            "data_source": meta["data_source"],
            "provenance": meta["provenance"],
            "data_label": "model_estimated" if meta["data_available"] else "unavailable",
            "is_synthetic": False,
            "attribution": self.ATTRIBUTION,
        }

    def get_stations_overview(self, reference_time: Optional[datetime] = None) -> Dict[str, Any]:
        """Return all 9 configured Kalu Ganga reference stations with availability and missing-data flags."""
        stations = [
            self.get_station_weather_detail(sid, reference_time=reference_time)
            for sid in KEY_MONITORING_STATIONS.keys()
        ]
        available_count = sum(1 for s in stations if s["data_available"])
        return {
            "total_stations": len(stations),
            "stations_with_data": available_count,
            "stations_unavailable": len(stations) - available_count,
            "stations": stations,
        }

    def get_basin_summary(self, reference_time: Optional[datetime] = None) -> Dict[str, Any]:
        """Return basin-level weather summary across all 9 configured stations."""
        overview = self.get_stations_overview(reference_time=reference_time)
        stations = overview["stations"]
        status = self.get_collection_status(reference_time=reference_time)

        available_stations = [s for s in stations if s["data_available"]]
        temps = [s["temperature_2m_c"] for s in available_stations if s["temperature_2m_c"] is not None]
        r24_vals = [s["rain_24h_mm"] for s in available_stations if s["rain_24h_mm"] is not None]
        r1_vals = [s["rain_1h_mm"] for s in available_stations if s["rain_1h_mm"] is not None]
        fc_vals = [
            s["forecast_next_24h_rain_mm"]
            for s in available_stations
            if s["forecast_next_24h_rain_mm"] is not None
        ]

        return {
            "basin": "Kalu Ganga Basin (Ratnapura & Kalutara Approximate AOI), Sri Lanka",
            "generated_at": (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ).isoformat(),
            "total_stations": overview["total_stations"],
            "stations_with_data": overview["stations_with_data"],
            "stations_unavailable": overview["stations_unavailable"],
            "basin_avg_temperature_c": round(sum(temps) / len(temps), 1) if temps else None,
            "basin_max_rain_1h_mm": round(max(r1_vals), 2) if r1_vals else None,
            "basin_max_rain_24h_mm": round(max(r24_vals), 2) if r24_vals else None,
            "basin_max_forecast_24h_mm": round(max(fc_vals), 2) if fc_vals else None,
            "data_freshness": status["data_freshness"],
            "data_age_hours": status["data_age_hours"],
            "last_successful_collection": status["last_successful_collection"],
            "data_source": self.DATA_SOURCE_LABEL,
            "provenance": ProvenanceLabel.MODEL_ESTIMATED.value,
            "attribution": self.ATTRIBUTION,
            "stations": stations,
        }

    def get_station_history(
        self,
        station_id: str,
        limit: int = 72,
        reference_time: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Return stored past/current weather observations (strictly excluding forecasts and synthetic data)."""
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")
        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        current_hour = now_dt.replace(minute=0, second=0, microsecond=0)
        rows = self.repository.get_observations(station_id, is_forecast=False, limit=limit)
        result: List[Dict[str, Any]] = []
        for r in rows:
            obs_dt = self.validator.parse_and_normalize_timestamp(r.observation_timestamp)
            if obs_dt <= current_hour and not r.is_synthetic and not r.is_forecast:
                d = r.to_dict()
                d["data_label"] = "historical_model_estimated"
                result.append(d)
        return result

    def get_station_forecast(
        self,
        station_id: str,
        limit: int = 48,
        reference_time: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Return stored future forecast hours (strictly separated from past/current observations)."""
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")
        now_dt = (reference_time or datetime.now(COLOMBO_TZ)).astimezone(COLOMBO_TZ)
        current_hour = now_dt.replace(minute=0, second=0, microsecond=0)
        rows = self.repository.get_observations(station_id, is_forecast=True, limit=limit)
        result: List[Dict[str, Any]] = []
        for r in rows:
            obs_dt = self.validator.parse_and_normalize_timestamp(r.observation_timestamp)
            if obs_dt > current_hour and not r.is_synthetic:
                d = r.to_dict()
                d["data_label"] = "forecast"
                result.append(d)
        result.sort(key=lambda x: x["observation_timestamp"])
        return result

    def get_collection_status(self, reference_time: Optional[datetime] = None) -> Dict[str, Any]:
        """Return latest collection run status, freshness, source availability, and recent failures."""
        latest_run = self.repository.get_latest_collection_run()
        last_success_run = self.repository.get_latest_successful_collection_run()
        recent_logs = self.repository.get_recent_station_logs(limit=27)

        # Freshness is based on the most recent past/current observation across stations
        latest_obs_ts: Optional[str] = None
        for sid in KEY_MONITORING_STATIONS.keys():
            rec = self.repository.get_latest_observation(sid, is_forecast=False)
            if rec is not None:
                if latest_obs_ts is None or rec.observation_timestamp > latest_obs_ts:
                    latest_obs_ts = rec.observation_timestamp

        freshness, age_hours = self.compute_freshness(latest_obs_ts, now=reference_time)
        failures = [log.to_dict() for log in recent_logs if log.status == "failed"]

        per_station_quality = []
        for sid in KEY_MONITORING_STATIONS.keys():
            detail = self.get_station_weather_detail(sid, reference_time=reference_time)
            per_station_quality.append({
                "station_id": sid,
                "data_available": detail["data_available"],
                "data_quality_status": detail["data_quality_status"],
                "data_freshness": detail["data_freshness"],
                "history_hours_count": detail["history_hours_count"],
                "missing_hours_24h": detail["missing_hours_24h"],
                "api_7d_available": detail["api_7d_available"],
            })

        return {
            "provider": "Open-Meteo NWP Forecast API",
            "endpoint": "https://api.open-meteo.com/v1/forecast",
            "data_source": self.DATA_SOURCE_LABEL,
            "collection_interval_minutes": int(os.getenv("CG_WEATHER_COLLECTION_INTERVAL_MINUTES", "60")),
            "auto_collection_enabled": os.getenv("CG_WEATHER_AUTO_COLLECT_ENABLED", "false").strip().lower() in ("1", "true", "yes"),
            "latest_run": latest_run.to_dict() if latest_run else None,
            "last_successful_collection": last_success_run.completed_at if last_success_run else None,
            "latest_observation_timestamp": latest_obs_ts,
            "data_freshness": freshness,
            "data_age_hours": age_hours,
            "source_available": latest_run is not None and latest_run.stations_succeeded > 0,
            "recent_failures": failures[:9],
            "per_station_quality": per_station_quality,
        }


class WeatherBackgroundScheduler:
    """Non-blocking asyncio background worker for periodic Open-Meteo collection."""

    def __init__(
        self,
        weather_service: WeatherService,
        interval_minutes: Optional[int] = None,
    ):
        self.weather_service = weather_service
        env_interval = int(os.getenv("CG_WEATHER_COLLECTION_INTERVAL_MINUTES", "60"))
        self.interval_minutes = max(5, interval_minutes if interval_minutes is not None else env_interval)
        self._task: Optional[asyncio.Task] = None
        self._stop_event: Optional[asyncio.Event] = None

    async def _run_loop(self) -> None:
        assert self._stop_event is not None
        # Initial non-blocking collection shortly after startup, then every interval_minutes
        while not self._stop_event.is_set():
            try:
                await asyncio.to_thread(self.weather_service.collect_all_stations, "scheduled")
            except Exception as exc:  # pragma: no cover - defensive guard for background loop
                logger.exception("Scheduled weather collection cycle failed: %s", exc)

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.interval_minutes * 60,
                )
            except asyncio.TimeoutError:
                continue

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop(), name="weather-collection-scheduler")

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
