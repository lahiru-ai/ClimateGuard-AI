"""
ClimateGuard AI - Open-Meteo Environmental Data Collector
Collects, validates, and preprocesses numerical weather prediction (NWP) estimates
(precipitation, soil moisture, temperature) for Kalu Ganga basin reference locations.
Integrates with DataCatalog for strict provenance, CC-BY 4.0 attribution, and SHA-256 tracking.

IMPORTANT: Open-Meteo provides NWP remote estimates, NOT physical rain-gauge measurements.
"""

from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone, timedelta
import json
import math
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

from backend.config import (
    OPEN_METEO_BASE_URL,
    KEY_MONITORING_STATIONS,
    NBRO_THRESHOLDS,
    RAW_DATA_DIR,
)
from backend.src.data.data_catalog import global_catalog, DataTier

COLOMBO_TZ = timezone(timedelta(hours=5, minutes=30))


class DataFetchError(RuntimeError):
    """Raised when external environmental data acquisition or validation fails."""


@dataclass
class EnvironmentalSnapshot:
    """Preprocessed environmental state for a specific geographic location."""
    station_id: str
    station_name: str
    district: str
    latitude: float
    longitude: float
    timestamp: str  # Timezone-aware ISO-8601 (+05:30 Asia/Colombo)
    precipitation_last_1h_mm: float
    precipitation_last_24h_mm: float
    precipitation_last_72h_mm: float
    soil_moisture_0_to_7cm_pct: float
    soil_moisture_7_to_28cm_pct: float
    temperature_c: float
    nbro_reference_level: str  # NONE, LEVEL_1_YELLOW, LEVEL_2_AMBER, LEVEL_3_RED
    nbro_reference_description: str
    data_tier: str = DataTier.REMOTE_ESTIMATE.value
    data_source: str = "Open-Meteo NWP Forecast/Analysis (Remote Estimate, NOT physical gauge)"
    attribution: str = "Weather data by Open-Meteo.com (CC-BY 4.0)"
    precipitation_unit: str = "mm"
    missing_hours_24h: int = 0
    data_hash: str = ""
    is_synthetic: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert snapshot to dictionary."""
        return asdict(self)


class OpenMeteoCollector:
    """
    Collector for Open-Meteo NWP weather and soil moisture variables.
    Enforces unit verification, Asia/Colombo (+05:30) timestamp alignment,
    explicit error propagation, and strict separation of synthetic test data.
    """

    def __init__(self, cache_dir: Optional[Path] = None, timeout_seconds: float = 8.0):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than 0.")
        self.cache_dir = cache_dir or RAW_DATA_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout_seconds = timeout_seconds

    def _build_url(self, latitude: float, longitude: float, past_days: int = 3, forecast_days: int = 2) -> str:
        """Construct the Open-Meteo forecast endpoint query with explicit metric units."""
        params = {
            "latitude": f"{latitude:.4f}",
            "longitude": f"{longitude:.4f}",
            "hourly": (
                "precipitation,rain,soil_moisture_0_to_1cm,"
                "soil_moisture_1_to_3cm,soil_moisture_3_to_9cm,"
                "soil_moisture_9_to_27cm,temperature_2m"
            ),
            "precipitation_unit": "mm",
            "temperature_unit": "celsius",
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": "Asia/Colombo",
        }
        return f"{OPEN_METEO_BASE_URL}?{urllib.parse.urlencode(params)}"

    def fetch_raw_payload(self, station_id: str, past_days: int = 3) -> Tuple[Dict[str, Any], bytes]:
        """
        Fetch and validate raw JSON payload from Open-Meteo for a registered station.
        Raises KeyError for unknown station_id and DataFetchError on network/API failure.
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station = KEY_MONITORING_STATIONS[station_id]
        url = self._build_url(station.latitude, station.longitude, past_days=past_days)

        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "ClimateGuard-AI/1.0 (Disaster-Risk-Intelligence-SriLanka)"}
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw_bytes = response.read()
                data = json.loads(raw_bytes.decode("utf-8"))

                global_catalog.update_fetch_audit(
                    "open-meteo-weather",
                    raw_bytes,
                    len(data.get("hourly", {}).get("time", []))
                )

                cache_file = self.cache_dir / f"{station_id}_latest.json"
                with open(cache_file, "wb") as f:
                    f.write(raw_bytes)

                return data, raw_bytes

        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
            raise DataFetchError(f"Failed to fetch Open-Meteo data for {station_id}: {e}") from e

    def fetch_station_weather(
        self,
        station_id: str,
        allow_synthetic_fallback: bool = False,
        reference_time: Optional[datetime] = None,
    ) -> EnvironmentalSnapshot:
        """
        Fetch meteorological NWP estimates for a registered Kalu Ganga reference location.
        Raises DataFetchError on network/API failure unless allow_synthetic_fallback=True.
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        try:
            data, raw_bytes = self.fetch_raw_payload(station_id)
            return self.parse_api_response(station_id, data, raw_bytes, reference_time=reference_time)
        except DataFetchError as e:
            if allow_synthetic_fallback:
                return self.generate_synthetic_test_snapshot(
                    station_id,
                    scenario="SYNTHETIC_MONSOON",
                    note=f"Fallback after fetch failure ({type(e.__cause__ or e).__name__})"
                )
            raise

    def _resolve_current_hour_index(
        self,
        times: List[str],
        reference_time: Optional[datetime] = None
    ) -> Tuple[int, str]:
        """
        Find the hourly index matching reference_time (or current Asia/Colombo hour).
        Returns (index, timezone-aware ISO-8601 timestamp string).
        """
        ref = reference_time or datetime.now(COLOMBO_TZ)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=COLOMBO_TZ)
        else:
            ref = ref.astimezone(COLOMBO_TZ)

        target_prefix = ref.strftime("%Y-%m-%dT%H:00")
        for idx, t_str in enumerate(times):
            if t_str == target_prefix:
                return idx, f"{t_str}+05:30"

        # If exact hour not present, pick latest past/current timestamp <= target_prefix
        best_idx = 0
        for idx, t_str in enumerate(times):
            if t_str <= target_prefix:
                best_idx = idx
            else:
                break

        selected_str = times[best_idx]
        if "+" not in selected_str and "Z" not in selected_str:
            selected_str = f"{selected_str}+05:30"
        return best_idx, selected_str

    def parse_api_response(
        self,
        station_id: str,
        payload: Dict[str, Any],
        raw_bytes: bytes,
        reference_time: Optional[datetime] = None,
    ) -> EnvironmentalSnapshot:
        """Parse and validate raw Open-Meteo hourly arrays into aggregate indicators."""
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station = KEY_MONITORING_STATIONS[station_id]
        hourly = payload.get("hourly")
        if not isinstance(hourly, dict):
            raise DataFetchError("Invalid Open-Meteo payload: missing 'hourly' object.")

        hourly_units = payload.get("hourly_units", {})
        precip_unit = hourly_units.get("precipitation", "mm")
        if precip_unit not in ("mm",):
            raise DataFetchError(f"Unsupported precipitation unit '{precip_unit}'; expected 'mm'.")

        times = hourly.get("time", [])
        precip = hourly.get("precipitation", [])
        soil_0_1 = hourly.get("soil_moisture_0_to_1cm", [])
        soil_1_3 = hourly.get("soil_moisture_1_to_3cm", [])
        soil_3_9 = hourly.get("soil_moisture_3_to_9cm", [])
        soil_9_27 = hourly.get("soil_moisture_9_to_27cm", [])
        temps = hourly.get("temperature_2m", [])

        if not times or not precip or len(times) != len(precip):
            raise DataFetchError("Invalid Open-Meteo payload: 'time' and 'precipitation' arrays missing or mismatched.")

        now_idx, iso_timestamp = self._resolve_current_hour_index(times, reference_time=reference_time)

        def safe_precip(val: Any) -> Optional[float]:
            if val is None:
                return None
            fval = float(val)
            if math.isnan(fval) or math.isinf(fval) or fval < 0.0:
                raise DataFetchError(f"Invalid precipitation value encountered: {val}")
            return fval

        # 1-hour, 24-hour, and 72-hour precipitation accumulations up to now_idx (inclusive)
        p_now = safe_precip(precip[now_idx])
        precip_1h = p_now if p_now is not None else 0.0

        start_24h = max(0, now_idx - 23)
        window_24h = [safe_precip(p) for p in precip[start_24h : now_idx + 1]]
        missing_24h = sum(1 for p in window_24h if p is None)
        precip_24h = float(sum(p for p in window_24h if p is not None))

        start_72h = max(0, now_idx - 71)
        window_72h = [safe_precip(p) for p in precip[start_72h : now_idx + 1]]
        precip_72h = float(sum(p for p in window_72h if p is not None))

        # Soil moisture saturation (m³/m³ converted to percentage of nominal 0.45 m³/m³)
        def to_pct(val: Optional[float]) -> float:
            if val is None:
                return 0.0
            return min(100.0, max(0.0, (float(val) / 0.45) * 100.0))

        s_0_7 = (
            to_pct(soil_0_1[now_idx] if now_idx < len(soil_0_1) else None) * 0.4 +
            to_pct(soil_1_3[now_idx] if now_idx < len(soil_1_3) else None) * 0.6
        )
        s_7_28 = (
            to_pct(soil_3_9[now_idx] if now_idx < len(soil_3_9) else None) * 0.4 +
            to_pct(soil_9_27[now_idx] if now_idx < len(soil_9_27) else None) * 0.6
        )

        temp_val = temps[now_idx] if now_idx < len(temps) else None
        temp_c = float(temp_val) if temp_val is not None else 0.0

        alert_level, alert_desc = self.evaluate_nbro_alert(rain_1h=precip_1h, rain_24h=precip_24h)
        data_hash = global_catalog.compute_payload_hash(raw_bytes)

        return EnvironmentalSnapshot(
            station_id=station_id,
            station_name=station.name_en,
            district=station.district,
            latitude=station.latitude,
            longitude=station.longitude,
            timestamp=iso_timestamp,
            precipitation_last_1h_mm=round(precip_1h, 2),
            precipitation_last_24h_mm=round(precip_24h, 2),
            precipitation_last_72h_mm=round(precip_72h, 2),
            soil_moisture_0_to_7cm_pct=round(s_0_7, 1),
            soil_moisture_7_to_28cm_pct=round(s_7_28, 1),
            temperature_c=round(temp_c, 1),
            nbro_reference_level=alert_level,
            nbro_reference_description=alert_desc,
            data_tier=DataTier.REMOTE_ESTIMATE.value,
            data_source="Open-Meteo NWP Forecast/Analysis (Remote Estimate, NOT physical gauge)",
            attribution="Weather data by Open-Meteo.com (CC-BY 4.0)",
            precipitation_unit=precip_unit,
            missing_hours_24h=missing_24h,
            data_hash=data_hash,
            is_synthetic=False,
        )

    def evaluate_nbro_alert(self, rain_1h: float, rain_24h: float) -> Tuple[str, str]:
        """
        Evaluate NBRO reference rainfall criteria (informational indicator only, strict '>'):
        - LEVEL_3_RED: Rain 24h > 150mm OR Rain 1h > 75mm
        - LEVEL_2_AMBER: Rain 24h > 100mm
        - LEVEL_1_YELLOW: Rain 24h > 75mm
        - NONE: <= 75mm / 24h and <= 75mm / 1h
        """
        for name, val in (("rain_1h", rain_1h), ("rain_24h", rain_24h)):
            if math.isnan(val) or math.isinf(val) or val < 0.0:
                raise ValueError(f"{name} must be a non-negative finite number, got {val}.")

        if (
            rain_24h > NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_24h_mm"]
            or rain_1h > NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_1h_mm"]
        ):
            return "LEVEL_3_RED", NBRO_THRESHOLDS["LEVEL_3_RED"]["action_en"]
        if rain_24h > NBRO_THRESHOLDS["LEVEL_2_AMBER"]["rainfall_24h_mm"]:
            return "LEVEL_2_AMBER", NBRO_THRESHOLDS["LEVEL_2_AMBER"]["action_en"]
        if rain_24h > NBRO_THRESHOLDS["LEVEL_1_YELLOW"]["rainfall_24h_mm"]:
            return "LEVEL_1_YELLOW", NBRO_THRESHOLDS["LEVEL_1_YELLOW"]["action_en"]
        return "NONE", "At or below NBRO 75 mm/24h reference threshold."

    def generate_synthetic_test_snapshot(
        self,
        station_id: str,
        scenario: str = "SYNTHETIC_MONSOON",
        note: str = ""
    ) -> EnvironmentalSnapshot:
        """
        Generate explicitly labelled SYNTHETIC test data for unit testing or offline UI demos.
        NEVER represents historical observations or real measurements, and must NEVER be
        used as evidence of prediction accuracy.
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station = KEY_MONITORING_STATIONS[station_id]

        if scenario == "SYNTHETIC_MONSOON":
            if station.district == "Ratnapura":
                precip_1h = 14.5
                precip_24h = 118.0
                precip_72h = 215.0
                sm_surface = 88.5
                sm_deep = 92.0
            else:
                precip_1h = 9.2
                precip_24h = 82.0
                precip_72h = 165.0
                sm_surface = 82.0
                sm_deep = 85.0
            temp = 26.2
        elif scenario == "SYNTHETIC_EXTREME":
            precip_1h = 76.0
            precip_24h = 186.0
            precip_72h = 340.0
            sm_surface = 98.0
            sm_deep = 99.0
            temp = 24.5
        else:  # SYNTHETIC_BASELINE
            precip_1h = 0.0
            precip_24h = 12.0
            precip_72h = 24.0
            sm_surface = 45.0
            sm_deep = 52.0
            temp = 29.0

        alert_level, alert_desc = self.evaluate_nbro_alert(rain_1h=precip_1h, rain_24h=precip_24h)
        payload_hash = global_catalog.compute_payload_hash({
            "synthetic": True,
            "station_id": station_id,
            "scenario": scenario,
            "precip_24h": precip_24h,
            "note": note,
        })

        return EnvironmentalSnapshot(
            station_id=station_id,
            station_name=station.name_en,
            district=station.district,
            latitude=station.latitude,
            longitude=station.longitude,
            timestamp=datetime.now(COLOMBO_TZ).isoformat(),
            precipitation_last_1h_mm=precip_1h,
            precipitation_last_24h_mm=precip_24h,
            precipitation_last_72h_mm=precip_72h,
            soil_moisture_0_to_7cm_pct=sm_surface,
            soil_moisture_7_to_28cm_pct=sm_deep,
            temperature_c=temp,
            nbro_reference_level=alert_level,
            nbro_reference_description=alert_desc,
            data_tier=DataTier.REMOTE_ESTIMATE.value,
            data_source=f"SYNTHETIC TEST DATA (Scenario: {scenario}; NOT historical observations)",
            attribution="Synthetic test fixture — not for operational use",
            precipitation_unit="mm",
            missing_hours_24h=0,
            data_hash=payload_hash,
            is_synthetic=True,
        )

    def fetch_basin_summary(self, allow_synthetic_fallback: bool = False) -> Dict[str, Any]:
        """Fetch environmental snapshots across all primary reference locations in Kalu Ganga Basin."""
        snapshots = {}
        for station_id in KEY_MONITORING_STATIONS.keys():
            snapshots[station_id] = self.fetch_station_weather(
                station_id,
                allow_synthetic_fallback=allow_synthetic_fallback
            ).to_dict()

        return {
            "basin": "Kalu Ganga Basin (Approximate AOI), Sri Lanka",
            "stations_count": len(snapshots),
            "generated_at": datetime.now(COLOMBO_TZ).isoformat(),
            "stations": snapshots,
        }
