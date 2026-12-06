"""
ClimateGuard AI - Persistent Weather Data Repository (Day 15)
Provides an abstract WeatherRepository interface (for future PostgreSQL/Supabase migration)
and a SQLiteWeatherRepository implementation for prototype persistence.

IMPORTANT:
- Enforces uniqueness on (station_id, observation_timestamp) to prevent duplicates.
- Separates past/current estimates (is_forecast=0) from future forecasts (is_forecast=1).
- Never stores synthetic test data as verified real weather data.
- Never converts NULL/missing values into 0.0.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, List, Optional
import uuid

from backend.config import DATA_DIR


DEFAULT_WEATHER_DB_PATH = DATA_DIR / "weather.db"


@dataclass(frozen=True)
class WeatherObservationRecord:
    """Single hourly weather record persisted in the repository."""
    station_id: str
    latitude: float
    longitude: float
    observation_timestamp: str  # ISO-8601 +05:30
    collection_timestamp: str   # ISO-8601 +05:30
    precipitation_mm: Optional[float]
    rain_mm: Optional[float]
    soil_moisture_0_to_1cm: Optional[float]
    soil_moisture_1_to_3cm: Optional[float]
    soil_moisture_3_to_9cm: Optional[float]
    soil_moisture_9_to_27cm: Optional[float]
    temperature_2m_c: Optional[float]
    data_source: str
    provenance: str
    is_synthetic: bool
    validation_status: str
    is_forecast: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CollectionRunRecord:
    """Audit record for a single basin-wide collection run."""
    run_id: str
    started_at: str
    completed_at: Optional[str]
    trigger_type: str  # "scheduled" | "manual_admin"
    stations_attempted: int
    stations_succeeded: int
    stations_failed: int
    status: str  # "running" | "success" | "partial_failure" | "failed"
    error_summary: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StationCollectionLogRecord:
    """Audit record for a single station's collection attempt within a run."""
    run_id: str
    station_id: str
    collected_at: str
    status: str  # "success" | "failed"
    records_stored: int
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WeatherRepository(ABC):
    """Abstract repository interface enabling future PostgreSQL/Supabase migration."""

    def ping(self) -> bool:
        """Lightweight non-destructive check that the repository is reachable."""
        return True

    @abstractmethod
    def initialize(self) -> None:
        """Create required tables and indexes if they do not exist."""

    @abstractmethod
    def upsert_observations(self, records: List[WeatherObservationRecord]) -> int:
        """Persist non-synthetic weather observations, preventing duplicates."""

    @abstractmethod
    def get_observations(
        self,
        station_id: str,
        is_forecast: Optional[bool] = None,
        limit: int = 168,
    ) -> List[WeatherObservationRecord]:
        """Retrieve stored observations for a station ordered by observation_timestamp DESC."""

    @abstractmethod
    def get_latest_observation(
        self,
        station_id: str,
        is_forecast: bool = False,
    ) -> Optional[WeatherObservationRecord]:
        """Return the most recent observation (or forecast) for a station."""

    @abstractmethod
    def record_collection_run(self, run: CollectionRunRecord) -> None:
        """Insert or update a collection run audit record."""

    @abstractmethod
    def record_station_log(self, log: StationCollectionLogRecord) -> None:
        """Record an individual station collection attempt."""

    @abstractmethod
    def get_latest_collection_run(self) -> Optional[CollectionRunRecord]:
        """Return the most recent collection run."""

    @abstractmethod
    def get_latest_successful_collection_run(self) -> Optional[CollectionRunRecord]:
        """Return the most recent collection run with at least one succeeded station."""

    @abstractmethod
    def get_recent_station_logs(self, limit: int = 27) -> List[StationCollectionLogRecord]:
        """Return recent station collection logs ordered newest first."""


class SQLiteWeatherRepository(WeatherRepository):
    """SQLite-backed WeatherRepository suitable for single-node prototype deployments."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_WEATHER_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ping(self) -> bool:
        """Lightweight non-destructive check that the SQLite database is reachable."""
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=2.0)
            try:
                conn.execute("SELECT 1;").fetchone()
                return True
            finally:
                conn.close()
        except sqlite3.Error:
            return False

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS weather_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    station_id TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    observation_timestamp TEXT NOT NULL,
                    collection_timestamp TEXT NOT NULL,
                    precipitation_mm REAL,
                    rain_mm REAL,
                    soil_moisture_0_to_1cm REAL,
                    soil_moisture_1_to_3cm REAL,
                    soil_moisture_3_to_9cm REAL,
                    soil_moisture_9_to_27cm REAL,
                    temperature_2m_c REAL,
                    data_source TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    is_synthetic INTEGER NOT NULL DEFAULT 0 CHECK (is_synthetic IN (0, 1)),
                    validation_status TEXT NOT NULL,
                    is_forecast INTEGER NOT NULL DEFAULT 0 CHECK (is_forecast IN (0, 1)),
                    UNIQUE(station_id, observation_timestamp)
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_weather_obs_station_forecast_ts
                ON weather_observations (station_id, is_forecast, observation_timestamp DESC);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS collection_runs (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    trigger_type TEXT NOT NULL,
                    stations_attempted INTEGER NOT NULL,
                    stations_succeeded INTEGER NOT NULL,
                    stations_failed INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    error_summary TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS station_collection_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    station_id TEXT NOT NULL,
                    collected_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    records_stored INTEGER NOT NULL,
                    error_message TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_station_logs_collected_at
                ON station_collection_logs (collected_at DESC);
                """
            )

    def upsert_observations(self, records: List[WeatherObservationRecord]) -> int:
        """
        Persist validated non-synthetic observations.
        - Raises ValueError if any record has is_synthetic=True (synthetic data must never enter real storage).
        - Past/current estimates (is_forecast=0) can replace prior forecast rows (is_forecast=1)
          for the same (station_id, observation_timestamp), but a forecast row never overwrites
          an existing past/current estimate.
        """
        if not records:
            return 0
        for rec in records:
            if rec.is_synthetic:
                raise ValueError(
                    f"Refusing to persist synthetic weather record for {rec.station_id} at {rec.observation_timestamp}."
                )

        stored = 0
        with self._connect() as conn:
            for rec in records:
                conn.execute(
                    """
                    INSERT INTO weather_observations (
                        station_id, latitude, longitude, observation_timestamp,
                        collection_timestamp, precipitation_mm, rain_mm,
                        soil_moisture_0_to_1cm, soil_moisture_1_to_3cm,
                        soil_moisture_3_to_9cm, soil_moisture_9_to_27cm,
                        temperature_2m_c, data_source, provenance,
                        is_synthetic, validation_status, is_forecast
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(station_id, observation_timestamp) DO UPDATE SET
                        latitude = excluded.latitude,
                        longitude = excluded.longitude,
                        collection_timestamp = excluded.collection_timestamp,
                        precipitation_mm = excluded.precipitation_mm,
                        rain_mm = excluded.rain_mm,
                        soil_moisture_0_to_1cm = excluded.soil_moisture_0_to_1cm,
                        soil_moisture_1_to_3cm = excluded.soil_moisture_1_to_3cm,
                        soil_moisture_3_to_9cm = excluded.soil_moisture_3_to_9cm,
                        soil_moisture_9_to_27cm = excluded.soil_moisture_9_to_27cm,
                        temperature_2m_c = excluded.temperature_2m_c,
                        data_source = excluded.data_source,
                        provenance = excluded.provenance,
                        is_synthetic = excluded.is_synthetic,
                        validation_status = excluded.validation_status,
                        is_forecast = excluded.is_forecast
                    WHERE weather_observations.is_forecast = 1 OR excluded.is_forecast = 0;
                    """,
                    (
                        rec.station_id,
                        rec.latitude,
                        rec.longitude,
                        rec.observation_timestamp,
                        rec.collection_timestamp,
                        rec.precipitation_mm,
                        rec.rain_mm,
                        rec.soil_moisture_0_to_1cm,
                        rec.soil_moisture_1_to_3cm,
                        rec.soil_moisture_3_to_9cm,
                        rec.soil_moisture_9_to_27cm,
                        rec.temperature_2m_c,
                        rec.data_source,
                        rec.provenance,
                        0,
                        rec.validation_status,
                        1 if rec.is_forecast else 0,
                    ),
                )
                stored += 1
        return stored

    def _row_to_observation(self, row: sqlite3.Row) -> WeatherObservationRecord:
        return WeatherObservationRecord(
            station_id=row["station_id"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            observation_timestamp=row["observation_timestamp"],
            collection_timestamp=row["collection_timestamp"],
            precipitation_mm=row["precipitation_mm"],
            rain_mm=row["rain_mm"],
            soil_moisture_0_to_1cm=row["soil_moisture_0_to_1cm"],
            soil_moisture_1_to_3cm=row["soil_moisture_1_to_3cm"],
            soil_moisture_3_to_9cm=row["soil_moisture_3_to_9cm"],
            soil_moisture_9_to_27cm=row["soil_moisture_9_to_27cm"],
            temperature_2m_c=row["temperature_2m_c"],
            data_source=row["data_source"],
            provenance=row["provenance"],
            is_synthetic=bool(row["is_synthetic"]),
            validation_status=row["validation_status"],
            is_forecast=bool(row["is_forecast"]),
        )

    def get_observations(
        self,
        station_id: str,
        is_forecast: Optional[bool] = None,
        limit: int = 168,
    ) -> List[WeatherObservationRecord]:
        query = """
            SELECT * FROM weather_observations
            WHERE station_id = ? AND is_synthetic = 0
        """
        params: List[Any] = [station_id]
        if is_forecast is not None:
            query += " AND is_forecast = ?"
            params.append(1 if is_forecast else 0)
        query += " ORDER BY observation_timestamp DESC LIMIT ?"
        params.append(max(1, int(limit)))

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_observation(r) for r in rows]

    def get_latest_observation(
        self,
        station_id: str,
        is_forecast: bool = False,
    ) -> Optional[WeatherObservationRecord]:
        rows = self.get_observations(station_id, is_forecast=is_forecast, limit=1)
        return rows[0] if rows else None

    def record_collection_run(self, run: CollectionRunRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO collection_runs (
                    run_id, started_at, completed_at, trigger_type,
                    stations_attempted, stations_succeeded, stations_failed,
                    status, error_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    completed_at = excluded.completed_at,
                    stations_attempted = excluded.stations_attempted,
                    stations_succeeded = excluded.stations_succeeded,
                    stations_failed = excluded.stations_failed,
                    status = excluded.status,
                    error_summary = excluded.error_summary;
                """,
                (
                    run.run_id,
                    run.started_at,
                    run.completed_at,
                    run.trigger_type,
                    run.stations_attempted,
                    run.stations_succeeded,
                    run.stations_failed,
                    run.status,
                    run.error_summary,
                ),
            )

    def record_station_log(self, log: StationCollectionLogRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO station_collection_logs (
                    run_id, station_id, collected_at, status, records_stored, error_message
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    log.run_id,
                    log.station_id,
                    log.collected_at,
                    log.status,
                    log.records_stored,
                    log.error_message,
                ),
            )

    def _row_to_run(self, row: sqlite3.Row) -> CollectionRunRecord:
        return CollectionRunRecord(
            run_id=row["run_id"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            trigger_type=row["trigger_type"],
            stations_attempted=row["stations_attempted"],
            stations_succeeded=row["stations_succeeded"],
            stations_failed=row["stations_failed"],
            status=row["status"],
            error_summary=row["error_summary"],
        )

    def get_latest_collection_run(self) -> Optional[CollectionRunRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM collection_runs ORDER BY started_at DESC LIMIT 1;"
            ).fetchone()
        return self._row_to_run(row) if row else None

    def get_latest_successful_collection_run(self) -> Optional[CollectionRunRecord]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM collection_runs
                WHERE stations_succeeded > 0
                ORDER BY completed_at DESC, started_at DESC
                LIMIT 1;
                """
            ).fetchone()
        return self._row_to_run(row) if row else None

    def get_recent_station_logs(self, limit: int = 27) -> List[StationCollectionLogRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM station_collection_logs
                ORDER BY id DESC
                LIMIT ?;
                """,
                (max(1, int(limit)),),
            ).fetchall()
        return [
            StationCollectionLogRecord(
                run_id=r["run_id"],
                station_id=r["station_id"],
                collected_at=r["collected_at"],
                status=r["status"],
                records_stored=r["records_stored"],
                error_message=r["error_message"],
            )
            for r in rows
        ]
