"""
ClimateGuard AI - Bounded TTL Cache & Coordinate Grid Utilities
Provides thread-safe, bounded-size LRU+TTL caching for coordinate-based
weather forecasts and geocoding queries without unbounded memory growth.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta
import threading
import time
from typing import Callable, Generic, Hashable, Optional, Tuple, TypeVar

from backend.src.data.open_meteo_collector import COLOMBO_TZ

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


def snap_coordinates_to_grid(
    latitude: float,
    longitude: float,
    grid_step_deg: float = 0.05,
) -> Tuple[float, float]:
    """
    Snap WGS84 coordinates to a regular grid (default 0.05 deg ~ 5.5 km)
    for efficient forecast cache sharing across nearby clicks.
    """
    if grid_step_deg <= 0:
        raise ValueError("grid_step_deg must be positive.")
    snapped_lat = round(round(latitude / grid_step_deg) * grid_step_deg, 4)
    snapped_lon = round(round(longitude / grid_step_deg) * grid_step_deg, 4)
    return snapped_lat, snapped_lon


@dataclass(frozen=True)
class CacheLookupResult(Generic[V]):
    """Result of a TTL cache lookup with explicit freshness and retrieval metadata."""
    hit: bool
    value: Optional[V]
    is_stale: bool
    retrieved_at: Optional[str]
    age_seconds: Optional[float]


@dataclass
class _CacheEntry(Generic[V]):
    value: V
    created_monotonic: float
    expires_monotonic: float
    stale_until_monotonic: float
    retrieved_at: str


class BoundedTTLCache(Generic[K, V]):
    """
    Thread-safe bounded LRU + TTL cache.
    - Evicts least-recently-used entries when max_entries is reached.
    - Preserves original retrieval_timestamp for every cached item.
    - Supports optional stale-while-error window (stale_ttl_seconds) while
      clearly flagging is_stale=True.
    - Never caches errors/None unless explicitly passed by caller (set() rejects None).
    """

    def __init__(
        self,
        max_entries: int = 500,
        ttl_seconds: float = 2700.0,
        stale_ttl_seconds: float = 0.0,
        clock: Optional[Callable[[], float]] = None,
    ):
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1.")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0.")
        if stale_ttl_seconds < 0:
            raise ValueError("stale_ttl_seconds must be >= 0.")

        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self.stale_ttl_seconds = stale_ttl_seconds
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._entries: OrderedDict[K, _CacheEntry[V]] = OrderedDict()

    def get(self, key: K, allow_stale: bool = False) -> CacheLookupResult[V]:
        """Retrieve a cached entry if fresh (or within stale window when allow_stale=True)."""
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return CacheLookupResult(
                    hit=False,
                    value=None,
                    is_stale=False,
                    retrieved_at=None,
                    age_seconds=None,
                )

            age = max(0.0, round(now - entry.created_monotonic, 2))
            if now <= entry.expires_monotonic:
                self._entries.move_to_end(key)
                return CacheLookupResult(
                    hit=True,
                    value=entry.value,
                    is_stale=False,
                    retrieved_at=entry.retrieved_at,
                    age_seconds=age,
                )

            if allow_stale and now <= entry.stale_until_monotonic:
                self._entries.move_to_end(key)
                return CacheLookupResult(
                    hit=True,
                    value=entry.value,
                    is_stale=True,
                    retrieved_at=entry.retrieved_at,
                    age_seconds=age,
                )

            if now > entry.stale_until_monotonic:
                # Expired beyond usable stale window
                del self._entries[key]

            return CacheLookupResult(
                hit=False,
                value=None,
                is_stale=False,
                retrieved_at=None,
                age_seconds=None,
            )

    def set(
        self,
        key: K,
        value: V,
        retrieved_at: Optional[str] = None,
    ) -> str:
        """Store a non-None value with its retrieval timestamp, evicting LRU if full."""
        if value is None:
            raise ValueError("Cannot cache None values.")

        now = self._clock()
        ts = retrieved_at or datetime.now(COLOMBO_TZ).isoformat()
        entry = _CacheEntry(
            value=value,
            created_monotonic=now,
            expires_monotonic=now + self.ttl_seconds,
            stale_until_monotonic=now + self.ttl_seconds + self.stale_ttl_seconds,
            retrieved_at=ts,
        )
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = entry
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)
        return ts

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def size(self) -> int:
        with self._lock:
            return len(self._entries)
