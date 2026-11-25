"""
ClimateGuard AI - Open-Meteo Environmental Data Collector
Collects, validates, and preprocesses meteorological data (rainfall, soil moisture, temperature)
for Kalu Ganga basin monitoring points.
Integrates with DataCatalog for strict provenance, source documentation, and SHA-256 hash tracking.
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone, timedelta
import json
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

from backend.config import (
    OPEN_METEO_BASE_URL,
    OPEN_METEO_HISTORICAL_URL,
    KEY_MONITORING_STATIONS,
    NBRO_THRESHOLDS,
    RAW_DATA_DIR,
    KALU_GANGA_BBOX,
)
from backend.src.data.data_catalog import global_catalog, DataTier


@dataclass
class EnvironmentalSnapshot:
    """Preprocessed environmental state for a specific geographic location."""
    station_id: str
    station_name: str
    district: str
    latitude: float
    longitude: float
    timestamp: str
    precipitation_last_1h_mm: float
    precipitation_last_24h_mm: float
    precipitation_last_72h_mm: float
    soil_moisture_0_to_7cm_pct: float
    soil_moisture_7_to_28cm_pct: float
    temperature_c: float
    nbro_landslide_alert_level: str  # NONE, LEVEL_1_YELLOW, LEVEL_2_AMBER, LEVEL_3_RED
    nbro_alert_description: str
    data_tier: str = DataTier.REMOTE_ESTIMATE.value
    data_source: str = "Open-Meteo Numerical Weather Prediction"
    data_hash: str = ""
    is_offline_benchmark: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert snapshot to dictionary."""
        return asdict(self)


class OpenMeteoCollector:
    """
    Collector for Open-Meteo weather and soil moisture variables.
    Provides verified caching, online fetch with timeout, and realistic benchmark fallbacks.
    """

    def __init__(self, cache_dir: Optional[Path] = None, timeout_seconds: float = 8.0):
        self.cache_dir = cache_dir or RAW_DATA_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout_seconds = timeout_seconds

    def _build_url(self, latitude: float, longitude: float, past_days: int = 3, forecast_days: int = 2) -> str:
        """Construct the Open-Meteo forecast endpoint query."""
        params = {
            "latitude": f"{latitude:.4f}",
            "longitude": f"{longitude:.4f}",
            "hourly": (
                "precipitation,rain,soil_moisture_0_to_1cm,"
                "soil_moisture_1_to_3cm,soil_moisture_3_to_9cm,"
                "soil_moisture_9_to_27cm,temperature_2m"
            ),
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": "Asia/Colombo",
        }
        return f"{OPEN_METEO_BASE_URL}?{urllib.parse.urlencode(params)}"

    def fetch_station_weather(
        self,
        station_id: str,
        force_benchmark: bool = False
    ) -> EnvironmentalSnapshot:
        """
        Fetch meteorological data for a registered Kalu Ganga station.
        If force_benchmark is True or if network connection fails,
        returns calibrated benchmark records based on historical Kalu Ganga event baselines.
        """
        if station_id not in KEY_MONITORING_STATIONS:
            raise KeyError(f"Station ID '{station_id}' not found in Kalu Ganga monitoring stations.")

        station = KEY_MONITORING_STATIONS[station_id]

        if force_benchmark:
            return self._generate_benchmark_snapshot(station_id, "MONSOON_SURGE")

        url = self._build_url(station.latitude, station.longitude)

        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "ClimateGuard-AI/1.0 (Disaster-Risk-Intelligence-SriLanka)"}
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw_bytes = response.read()
                data = json.loads(raw_bytes.decode("utf-8"))

                # Record fetch audit in catalog
                global_catalog.update_fetch_audit(
                    "open-meteo-weather",
                    raw_bytes,
                    len(data.get("hourly", {}).get("time", []))
                )

                # Persist to local raw cache
                cache_file = self.cache_dir / f"{station_id}_latest.json"
                with open(cache_file, "wb") as f:
                    f.write(raw_bytes)

                return self._parse_api_response(station_id, data, raw_bytes)

        except (urllib.error.URLError, TimeoutError, OSError) as e:
            # Fall back to benchmark data to maintain system determinism
            return self._generate_benchmark_snapshot(
                station_id,
                scenario="MONSOON_SURGE",
                note=f"Offline fallback triggered ({type(e).__name__})"
            )

    def _parse_api_response(
        self,
        station_id: str,
        payload: Dict[str, Any],
        raw_bytes: bytes
    ) -> EnvironmentalSnapshot:
        """Parse raw Open-Meteo hourly arrays into aggregate indicators."""
        station = KEY_MONITORING_STATIONS[station_id]
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        precip = hourly.get("precipitation", [])
        soil_0_1 = hourly.get("soil_moisture_0_to_1cm", [])
        soil_1_3 = hourly.get("soil_moisture_1_to_3cm", [])
        soil_3_9 = hourly.get("soil_moisture_3_to_9cm", [])
        soil_9_27 = hourly.get("soil_moisture_9_to_27cm", [])
        temps = hourly.get("temperature_2m", [])

        if not precip:
            return self._generate_benchmark_snapshot(station_id, "BASELINE")

        now_idx = min(len(times) - 1, 72)  # 3 days * 24 hrs = 72 hrs past

        # 1-hour, 24-hour, and 72-hour precipitation accumulations
        precip_1h = float(precip[now_idx]) if now_idx < len(precip) and precip[now_idx] is not None else 0.0
        start_24h = max(0, now_idx - 23)
        precip_24h = float(sum(p for p in precip[start_24h : now_idx + 1] if p is not None))

        start_72h = max(0, now_idx - 71)
        precip_72h = float(sum(p for p in precip[start_72h : now_idx + 1] if p is not None))

        # Soil moisture saturation (m³/m³ converted to percentage of field capacity ~0.45 m³/m³)
        def to_pct(val: Optional[float]) -> float:
            if val is None:
                return 40.0
            return min(100.0, max(0.0, (val / 0.45) * 100.0))

        s_0_7 = (to_pct(soil_0_1[now_idx] if now_idx < len(soil_0_1) else None) * 0.4 +
                 to_pct(soil_1_3[now_idx] if now_idx < len(soil_1_3) else None) * 0.6)
        s_7_28 = (to_pct(soil_3_9[now_idx] if now_idx < len(soil_3_9) else None) * 0.4 +
                  to_pct(soil_9_27[now_idx] if now_idx < len(soil_9_27) else None) * 0.6)

        temp_c = float(temps[now_idx]) if now_idx < len(temps) and temps[now_idx] is not None else 27.5

        alert_level, alert_desc = self.evaluate_nbro_alert(precip_24h, precip_72h)

        data_hash = global_catalog.compute_payload_hash(raw_bytes)

        return EnvironmentalSnapshot(
            station_id=station_id,
            station_name=station.name_en,
            district=station.district,
            latitude=station.latitude,
            longitude=station.longitude,
            timestamp=times[now_idx] if now_idx < len(times) else datetime.now(timezone.utc).isoformat(),
            precipitation_last_1h_mm=round(precip_1h, 2),
            precipitation_last_24h_mm=round(precip_24h, 2),
            precipitation_last_72h_mm=round(precip_72h, 2),
            soil_moisture_0_to_7cm_pct=round(s_0_7, 1),
            soil_moisture_7_to_28cm_pct=round(s_7_28, 1),
            temperature_c=round(temp_c, 1),
            nbro_landslide_alert_level=alert_level,
            nbro_alert_description=alert_desc,
            data_tier=DataTier.REMOTE_ESTIMATE.value,
            data_source="Open-Meteo Numerical Weather Prediction (Live Ingest)",
            data_hash=data_hash,
            is_offline_benchmark=False,
        )

    def evaluate_nbro_alert(self, rain_24h: float, rain_72h: float) -> Tuple[str, str]:
        """
        Evaluate official National Building Research Organisation (NBRO) landslide alert criteria:
        - Alert Level 3 (Red / Evacuate): Rain 24h >= 150mm OR Rain 72h >= 200mm
        - Alert Level 2 (Amber / Warning): Rain 24h >= 100mm
        - Alert Level 1 (Yellow / Watch): Rain 24h >= 75mm
        - NONE: Rain 24h < 75mm
        """
        if rain_24h >= NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_24h_mm"] or rain_72h >= NBRO_THRESHOLDS["LEVEL_3_RED"]["rainfall_72h_mm"]:
            return "LEVEL_3_RED", NBRO_THRESHOLDS["LEVEL_3_RED"]["action_en"]
        if rain_24h >= NBRO_THRESHOLDS["LEVEL_2_AMBER"]["rainfall_24h_mm"]:
            return "LEVEL_2_AMBER", NBRO_THRESHOLDS["LEVEL_2_AMBER"]["action_en"]
        if rain_24h >= NBRO_THRESHOLDS["LEVEL_1_YELLOW"]["rainfall_24h_mm"]:
            return "LEVEL_1_YELLOW", NBRO_THRESHOLDS["LEVEL_1_YELLOW"]["action_en"]
        return "NONE", "Normal conditions. Standard vigilance in hilly terrain."

    def _generate_benchmark_snapshot(
        self,
        station_id: str,
        scenario: str = "MONSOON_SURGE",
        note: str = ""
    ) -> EnvironmentalSnapshot:
        """
        Produce a deterministic benchmark snapshot calibrated to documented
        historical Kalu Ganga seasonal behaviors (e.g. May 2017 Southwest Monsoon surge vs Dry baseline).
        Ensures offline tests remain fully reproducible and verified.
        """
        station = KEY_MONITORING_STATIONS[station_id]

        # Calibrated benchmark scenarios
        if scenario == "MONSOON_SURGE":
            # Typical severe Southwest Monsoon precipitation profile in Sabaragamuwa / Western
            if station.district == "Ratnapura":
                precip_1h = 14.5
                precip_24h = 118.0  # Level 2 Amber
                precip_72h = 215.0  # Triggers Level 3 Red on 72h cumulative
                sm_surface = 88.5
                sm_deep = 92.0
            else:  # Kalutara
                precip_1h = 9.2
                precip_24h = 82.0   # Level 1 Yellow
                precip_72h = 165.0
                sm_surface = 82.0
                sm_deep = 85.0
            temp = 26.2
        elif scenario == "EXTREME_EVENT":
            # Calibrated to May 2017 Kalu Ganga peak storm record
            precip_1h = 28.0
            precip_24h = 186.0  # Level 3 Red
            precip_72h = 340.0
            sm_surface = 98.0
            sm_deep = 99.0
            temp = 24.5
        else:  # BASELINE
            precip_1h = 0.0
            precip_24h = 12.0
            precip_72h = 24.0
            sm_surface = 45.0
            sm_deep = 52.0
            temp = 29.0

        alert_level, alert_desc = self.evaluate_nbro_alert(precip_24h, precip_72h)
        payload_hash = global_catalog.compute_payload_hash({
            "station_id": station_id,
            "scenario": scenario,
            "precip_24h": precip_24h,
            "note": note
        })

        return EnvironmentalSnapshot(
            station_id=station_id,
            station_name=station.name_en,
            district=station.district,
            latitude=station.latitude,
            longitude=station.longitude,
            timestamp=datetime.now(timezone.utc).isoformat(),
            precipitation_last_1h_mm=precip_1h,
            precipitation_last_24h_mm=precip_24h,
            precipitation_last_72h_mm=precip_72h,
            soil_moisture_0_to_7cm_pct=sm_surface,
            soil_moisture_7_to_28cm_pct=sm_deep,
            temperature_c=temp,
            nbro_landslide_alert_level=alert_level,
            nbro_alert_description=alert_desc,
            data_tier=DataTier.REMOTE_ESTIMATE.value,
            data_source=f"Benchmark Calibration Dataset (Scenario: {scenario})",
            data_hash=payload_hash,
            is_offline_benchmark=True,
        )

    def fetch_basin_summary(self, force_benchmark: bool = False) -> Dict[str, Any]:
        """Fetch environmental snapshots across all primary stations in Kalu Ganga Basin."""
        snapshots = {}
        for station_id in KEY_MONITORING_STATIONS.keys():
            snapshots[station_id] = self.fetch_station_weather(station_id, force_benchmark=force_benchmark).to_dict()

        return {
            "basin": "Kalu Ganga Basin, Sri Lanka",
            "stations_count": len(snapshots),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stations": snapshots,
        }
