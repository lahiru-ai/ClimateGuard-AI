"""
ClimateGuard AI - Causal Feature Engineering Pipeline (Day 3)
Computes rolling rainfall totals (1h, 3h, 6h, 24h, 72h), 7-day Antecedent
Precipitation Index (API), and valid terrain attributes while retaining strict
provenance and zero future data leakage.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from backend.src.data.elevation_service import elevation_service
from backend.src.features.data_quality import DataQualityValidator, RainfallObservation
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel


class CausalFeatureEngineer:
    """Builds strictly causal FeatureVectors from validated environmental series."""

    def __init__(self, validator: Optional[DataQualityValidator] = None):
        self.validator = validator or DataQualityValidator()

    def _rolling_sum(
        self,
        obs_by_time: Dict[datetime, Optional[float]],
        target_time: datetime,
        window_hours: int,
        max_missing_fraction: float = 0.25,
    ) -> Tuple[Optional[float], int]:
        """
        Compute backward-looking causal sum over [target_time - (window_hours - 1)h, target_time].
        Returns (sum_mm or None if missingness exceeds threshold, missing_hours_count).
        """
        values: List[float] = []
        missing = 0
        for h in range(window_hours):
            t = target_time - timedelta(hours=h)
            val = obs_by_time.get(t, None)
            if val is None:
                missing += 1
            else:
                values.append(val)

        if missing == window_hours or (missing / window_hours) > max_missing_fraction:
            return None, missing
        return round(float(sum(values)), 3), missing

    def _compute_api_7d(
        self,
        obs_by_time: Dict[datetime, Optional[float]],
        target_time: datetime,
        decay_k: float = 0.85,
    ) -> Optional[float]:
        """
        Compute 7-day Antecedent Precipitation Index:
        API = sum_{d=1..7} (k^d * R_day(t - d)), strictly using prior 24h blocks.
        Returns None if any of the 7 prior 24h blocks has >25% missing hours.
        """
        api_val = 0.0
        for day in range(1, 8):
            day_end = target_time - timedelta(hours=24 * day)
            day_sum, _ = self._rolling_sum(obs_by_time, day_end, window_hours=24, max_missing_fraction=0.25)
            if day_sum is None:
                return None
            api_val += (decay_k ** day) * day_sum
        return round(api_val, 3)

    def build_feature_vectors(
        self,
        observations: List[RainfallObservation],
        terrain_overrides: Optional[Dict[str, Optional[float]]] = None,
    ) -> List[FeatureVector]:
        """
        Generate causal FeatureVectors for each station's validated hourly observations.
        Terrain overrides may supply real DEM-derived values (elevation_m, slope_degrees,
        aspect_degrees, flow_accumulation_cells, twi); unavailable fields remain None.
        """
        by_station: Dict[str, List[RainfallObservation]] = {}
        for obs in observations:
            by_station.setdefault(obs.station_id, []).append(obs)

        t_ovr = terrain_overrides or {}
        elev = t_ovr.get("elevation_m")
        slope = t_ovr.get("slope_degrees")
        aspect = t_ovr.get("aspect_degrees")
        flow_acc = t_ovr.get("flow_accumulation_cells")
        twi = t_ovr.get("twi")

        # Enforce physical validity: TWI must be None unless slope and positive flow_acc exist
        if twi is not None and (slope is None or flow_acc is None or flow_acc <= 0):
            twi = None

        vectors: List[FeatureVector] = []
        for station_id, st_obs in by_station.items():
            st_obs.sort(key=lambda o: o.timestamp)
            obs_by_time = {o.timestamp: o.rainfall_mm for o in st_obs}
            lat = st_obs[0].latitude
            lon = st_obs[0].longitude
            dist_river = elevation_service.get_distance_to_river_km(lat, lon)

            for obs in st_obs:
                t = obs.timestamp
                r1, m1 = self._rolling_sum(obs_by_time, t, 1, max_missing_fraction=0.0)
                r3, _ = self._rolling_sum(obs_by_time, t, 3, max_missing_fraction=0.34)
                r6, _ = self._rolling_sum(obs_by_time, t, 6, max_missing_fraction=0.25)
                r24, m24 = self._rolling_sum(obs_by_time, t, 24, max_missing_fraction=0.25)
                r72, m72 = self._rolling_sum(obs_by_time, t, 72, max_missing_fraction=0.25)
                api7 = self._compute_api_7d(obs_by_time, t)

                prov_map = {
                    "rainfall_features": obs.provenance_label.value,
                    "distance_to_river_km": ProvenanceLabel.MODEL_ESTIMATED.value,
                }
                if elev is not None:
                    prov_map["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value

                fv = FeatureVector(
                    station_id=station_id,
                    latitude=lat,
                    longitude=lon,
                    observation_time=t.isoformat(),
                    rain_1h_mm=r1,
                    rain_3h_mm=r3,
                    rain_6h_mm=r6,
                    rain_24h_mm=r24,
                    rain_72h_mm=r72,
                    api_7d_mm=api7,
                    missing_hours_24h=m24,
                    missing_hours_72h=m72,
                    elevation_m=elev,
                    slope_degrees=slope,
                    aspect_degrees=aspect,
                    distance_to_river_km=dist_river,
                    flow_accumulation_cells=flow_acc,
                    twi=twi,
                    provenance_by_feature=prov_map,
                )
                self.validator.assert_no_feature_leakage(fv)
                vectors.append(fv)

        return vectors
