"""
ClimateGuard AI - Route Checkpoint Generator (Journey Weather Phase 1)
Generates ordered road checkpoints with cumulative distance, step-duration-based
elapsed travel time, and Asia/Colombo arrival timestamps.

Approximation note:
- Uses OpenRouteService segment/step durations rather than a constant global speed.
- Within an individual routing step [way_points_start, way_points_end], step
  duration is distributed proportionally by haversine sub-segment length.
- Does NOT fabricate live traffic speeds or road closures.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.src.data.elevation_service import elevation_service
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.data.routing_provider import RouteResult


@dataclass(frozen=True)
class GeneratedCheckpoint:
    """Single ordered checkpoint along a road route."""
    checkpoint_index: int
    checkpoint_type: str  # "origin" | "stop" | "intermediate" | "destination"
    label: str
    latitude: float
    longitude: float
    distance_from_origin_km: float
    estimated_elapsed_minutes: float
    estimated_arrival_timestamp: str  # ISO-8601 +05:30 Asia/Colombo

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class _RawCheckpoint:
    checkpoint_type: str
    label: str
    latitude: float
    longitude: float
    distance_km: float
    elapsed_s: float


class CheckpointGenerator:
    """Adaptive road-route checkpoint sampler using step-level duration profiles."""

    DEFAULT_MAX_CHECKPOINTS = 15
    MIN_SPACING_KM = 2.0
    TARGET_TIME_INTERVAL_S = 1800.0  # 30 minutes

    @staticmethod
    def _target_distance_km(total_distance_km: float) -> float:
        if total_distance_km <= 40.0:
            return 10.0
        if total_distance_km <= 150.0:
            return 20.0
        return max(25.0, total_distance_km / 12.0)

    @staticmethod
    def _normalize_departure(departure_time: Optional[datetime]) -> datetime:
        if departure_time is None:
            return datetime.now(COLOMBO_TZ)
        if departure_time.tzinfo is None:
            return departure_time.replace(tzinfo=COLOMBO_TZ)
        return departure_time.astimezone(COLOMBO_TZ)

    def _compute_edge_profiles(
        self,
        route: RouteResult,
    ) -> Tuple[List[float], List[float]]:
        """
        Compute per-edge haversine distances (km) and step-derived durations (s)
        for each edge (P_k -> P_{k+1}) in route.coordinates.
        """
        coords = route.coordinates
        num_edges = len(coords) - 1
        edge_dist_km: List[float] = [
            elevation_service.haversine_distance_km(
                coords[k][0], coords[k][1], coords[k + 1][0], coords[k + 1][1]
            )
            for k in range(num_edges)
        ]

        edge_dur_s: List[Optional[float]] = [None] * num_edges

        for seg in route.segments:
            for step in seg.steps:
                s_idx, e_idx = step.way_points
                if e_idx <= s_idx:
                    continue
                s_idx = max(0, s_idx)
                e_idx = min(num_edges, e_idx)
                if e_idx <= s_idx:
                    continue
                step_geom_km = sum(edge_dist_km[s_idx:e_idx])
                if step_geom_km > 0.0:
                    for k in range(s_idx, e_idx):
                        edge_dur_s[k] = step.duration_s * (edge_dist_km[k] / step_geom_km)
                else:
                    span = e_idx - s_idx
                    for k in range(s_idx, e_idx):
                        edge_dur_s[k] = step.duration_s / span

        # Fill any uncovered edges (e.g., if provider returned no steps) proportionally
        uncovered = [k for k, d in enumerate(edge_dur_s) if d is None]
        if uncovered:
            assigned_s = sum(d for d in edge_dur_s if d is not None)
            total_s = max(assigned_s, route.estimated_duration_minutes * 60.0)
            remaining_s = max(0.0, total_s - assigned_s)
            uncovered_km = sum(edge_dist_km[k] for k in uncovered)
            for k in uncovered:
                if uncovered_km > 0.0:
                    edge_dur_s[k] = remaining_s * (edge_dist_km[k] / uncovered_km)
                else:
                    edge_dur_s[k] = remaining_s / len(uncovered)

        final_durs = [float(d or 0.0) for d in edge_dur_s]
        return edge_dist_km, final_durs

    @staticmethod
    def _map_stops_to_vertices(
        coords: Sequence[Tuple[float, float]],
        stops: Sequence[Tuple[float, float, Optional[str]]],
    ) -> Dict[int, str]:
        """Map ordered intermediate stops to monotonic route vertex indices."""
        if not stops or len(coords) < 3:
            return {}
        mapped: Dict[int, str] = {}
        min_idx = 1
        max_idx = len(coords) - 2
        for idx_s, (s_lat, s_lon, s_label) in enumerate(stops):
            if min_idx > max_idx:
                break
            best_v = min_idx
            best_d = float("inf")
            for v in range(min_idx, max_idx + 1):
                d = elevation_service.haversine_distance_km(s_lat, s_lon, coords[v][0], coords[v][1])
                if d < best_d:
                    best_d = d
                    best_v = v
            mapped[best_v] = (s_label or "").strip() or f"Stop {idx_s + 1}"
            min_idx = best_v + 1
        return mapped

    def generate(
        self,
        route: RouteResult,
        departure_time: Optional[datetime] = None,
        origin_label: Optional[str] = None,
        destination_label: Optional[str] = None,
        stops: Optional[Sequence[Tuple[float, float, Optional[str]]]] = None,
        max_checkpoints: int = DEFAULT_MAX_CHECKPOINTS,
    ) -> List[GeneratedCheckpoint]:
        """Generate up to max_checkpoints ordered checkpoints along the road route."""
        if len(route.coordinates) < 2:
            raise ValueError("Route must contain at least 2 coordinates.")
        if max_checkpoints < 2:
            raise ValueError("max_checkpoints must be >= 2.")

        dep_dt = self._normalize_departure(departure_time)
        coords = route.coordinates
        edge_dist_km, edge_dur_s = self._compute_edge_profiles(route)

        cum_dist_km = [0.0]
        cum_dur_s = [0.0]
        for d_km, t_s in zip(edge_dist_km, edge_dur_s):
            cum_dist_km.append(cum_dist_km[-1] + d_km)
            cum_dur_s.append(cum_dur_s[-1] + t_s)

        total_geom_km = cum_dist_km[-1]
        target_dist_km = self._target_distance_km(total_geom_km)
        stop_map = self._map_stops_to_vertices(coords, stops or [])

        raw: List[_RawCheckpoint] = [
            _RawCheckpoint(
                checkpoint_type="origin",
                label=(origin_label or "").strip() or "Origin",
                latitude=round(coords[0][0], 5),
                longitude=round(coords[0][1], 5),
                distance_km=0.0,
                elapsed_s=0.0,
            )
        ]

        last_dist_km = 0.0
        last_dur_s = 0.0
        inter_num = 0

        for k in range(len(edge_dist_km)):
            d0, d1 = cum_dist_km[k], cum_dist_km[k + 1]
            t0, t1 = cum_dur_s[k], cum_dur_s[k + 1]
            seg_d = d1 - d0
            seg_t = t1 - t0

            # Sample along edge k while either distance or time threshold is crossed
            frac_cursor = 0.0
            while seg_d > 0.0 or seg_t > 0.0:
                next_d_target = last_dist_km + target_dist_km
                next_t_target = last_dur_s + self.TARGET_TIME_INTERVAL_S

                f_d = (next_d_target - d0) / seg_d if seg_d > 0.0 else float("inf")
                f_t = (next_t_target - t0) / seg_t if seg_t > 0.0 else float("inf")
                f_hit = min(f_d, f_t)

                if f_hit <= frac_cursor or f_hit > 1.0:
                    break

                cand_dist = d0 + f_hit * seg_d
                cand_dur = t0 + f_hit * seg_t
                # Skip if too close to previous checkpoint or final destination
                if (
                    cand_dist - last_dist_km >= self.MIN_SPACING_KM
                    and total_geom_km - cand_dist >= self.MIN_SPACING_KM
                ):
                    lat = coords[k][0] + f_hit * (coords[k + 1][0] - coords[k][0])
                    lon = coords[k][1] + f_hit * (coords[k + 1][1] - coords[k][1])
                    inter_num += 1
                    raw.append(
                        _RawCheckpoint(
                            checkpoint_type="intermediate",
                            label=f"Checkpoint {inter_num}",
                            latitude=round(lat, 5),
                            longitude=round(lon, 5),
                            distance_km=cand_dist,
                            elapsed_s=cand_dur,
                        )
                    )
                    last_dist_km = cand_dist
                    last_dur_s = cand_dur
                    frac_cursor = f_hit
                else:
                    break

            # Emit user-specified intermediate stop if vertex k+1 is a mapped stop
            v_next = k + 1
            if v_next in stop_map:
                # Remove an immediately preceding intermediate checkpoint if within MIN_SPACING_KM
                if (
                    raw[-1].checkpoint_type == "intermediate"
                    and d1 - raw[-1].distance_km < self.MIN_SPACING_KM
                ):
                    raw.pop()
                raw.append(
                    _RawCheckpoint(
                        checkpoint_type="stop",
                        label=stop_map[v_next],
                        latitude=round(coords[v_next][0], 5),
                        longitude=round(coords[v_next][1], 5),
                        distance_km=d1,
                        elapsed_s=t1,
                    )
                )
                last_dist_km = d1
                last_dur_s = t1

        # Remove trailing intermediate checkpoint if within MIN_SPACING_KM of destination
        if (
            raw[-1].checkpoint_type == "intermediate"
            and total_geom_km - raw[-1].distance_km < self.MIN_SPACING_KM
        ):
            raw.pop()

        raw.append(
            _RawCheckpoint(
                checkpoint_type="destination",
                label=(destination_label or "").strip() or "Destination",
                latitude=round(coords[-1][0], 5),
                longitude=round(coords[-1][1], 5),
                distance_km=total_geom_km,
                elapsed_s=cum_dur_s[-1],
            )
        )

        # Enforce max_checkpoints by evenly downsampling intermediate checkpoints only
        if len(raw) > max_checkpoints:
            fixed_indices = [i for i, cp in enumerate(raw) if cp.checkpoint_type != "intermediate"]
            inter_indices = [i for i, cp in enumerate(raw) if cp.checkpoint_type == "intermediate"]
            allowed_inter = max(0, max_checkpoints - len(fixed_indices))
            if allowed_inter == 0:
                kept_indices = set(fixed_indices[:max_checkpoints])
            else:
                step = len(inter_indices) / allowed_inter
                chosen_inter = {inter_indices[int(i * step)] for i in range(allowed_inter)}
                kept_indices = set(fixed_indices) | chosen_inter
            raw = [cp for i, cp in enumerate(raw) if i in kept_indices]

        # Re-number intermediate checkpoint labels sequentially after any pruning/downsampling
        out: List[GeneratedCheckpoint] = []
        seq_inter = 0
        for idx, cp in enumerate(raw):
            label = cp.label
            if cp.checkpoint_type == "intermediate":
                seq_inter += 1
                label = f"Checkpoint {seq_inter}"
            eta_dt = dep_dt + timedelta(seconds=cp.elapsed_s)
            out.append(
                GeneratedCheckpoint(
                    checkpoint_index=idx,
                    checkpoint_type=cp.checkpoint_type,
                    label=label,
                    latitude=cp.latitude,
                    longitude=cp.longitude,
                    distance_from_origin_km=round(cp.distance_km, 2),
                    estimated_elapsed_minutes=round(cp.elapsed_s / 60.0, 1),
                    estimated_arrival_timestamp=eta_dt.isoformat(),
                )
            )
        return out
