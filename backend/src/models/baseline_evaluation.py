"""
ClimateGuard AI - Reproducible Baseline Evaluation Runner

Executes a deterministic baseline evaluation of FloodRiskEngine and LandslideRiskEngine
against currently available local datasets (`data/weather.db`, Copernicus DEM GLO-30,
and verified dataset manifests) without modifying weights, thresholds, or engine logic.

IMPORTANT:
- This evaluates software determinism, input availability, missing-value handling,
  weight re-normalization, and uncertainty reporting.
- It does NOT compute predictive accuracy metrics (zero local physical ground truth).
"""

from __future__ import annotations

import hashlib
import json
import platform
import sqlite3
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import fastapi
import numpy
import pydantic

from backend.config import (
    BASE_DIR,
    DATA_DIR,
    GEO_DIR,
    KALU_GANGA_BBOX,
    KEY_MONITORING_STATIONS,
    NBRO_THRESHOLDS,
)
from backend.src.api.config import load_api_settings
from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.features.feature_schema import FeatureVector, ProvenanceLabel
from backend.src.gis.terrain_service import TerrainService
from backend.src.models.flood_risk_engine import FloodRiskEngine, ProvisionalFloodWeights
from backend.src.models.landslide_risk_engine import (
    LandslideContextInputs,
    LandslideRiskEngine,
    ProvisionalLandslideWeights,
)
from backend.src.models.uncertainty import UncertaintyReporter

BASELINE_MANIFEST_PATH = (
    DATA_DIR / "processed" / "evaluation" / "baseline_evaluation_manifest.json"
)
BASELINE_MANIFEST_V2_PATH = (
    DATA_DIR / "processed" / "evaluation" / "baseline_evaluation_manifest_v2.json"
)
FIXED_EVAL_REFERENCE_TIME = "2026-11-26T22:30:00+05:30"


def compute_file_sha256(path: Path) -> Optional[str]:
    """Compute SHA-256 hex digest for an existing file, or None if missing."""
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_weather_db_coverage(db_path: Path) -> Dict[str, Any]:
    """Extract exact observation coverage metadata from data/weather.db without modifying it."""
    if not db_path.is_file():
        return {
            "available": False,
            "earliest_observation_timestamp": None,
            "latest_observation_timestamp": None,
            "past_observations_count": None,
            "forecast_observations_count": None,
            "timezone_and_timestamp_interpretation": "Unknown (weather.db missing)",
        }
    conn = sqlite3.connect(str(db_path))
    try:
        past_row = conn.execute(
            "SELECT MIN(observation_timestamp), MAX(observation_timestamp), COUNT(*) "
            "FROM weather_observations WHERE is_forecast = 0"
        ).fetchone()
        fcst_row = conn.execute(
            "SELECT COUNT(*) FROM weather_observations WHERE is_forecast = 1"
        ).fetchone()
        return {
            "available": True,
            "earliest_observation_timestamp": past_row[0] if past_row else None,
            "latest_observation_timestamp": past_row[1] if past_row else None,
            "past_observations_count": int(past_row[2]) if past_row else 0,
            "forecast_observations_count": int(fcst_row[0]) if fcst_row else 0,
            "timezone_and_timestamp_interpretation": (
                "ISO-8601 Asia/Colombo (+05:30); past hours have is_forecast=0, future hours have is_forecast=1."
            ),
        }
    except sqlite3.OperationalError:
        return {
            "available": False,
            "earliest_observation_timestamp": None,
            "latest_observation_timestamp": None,
            "past_observations_count": None,
            "forecast_observations_count": None,
            "timezone_and_timestamp_interpretation": "Unknown (table schema unavailable)",
        }
    finally:
        conn.close()


def _load_latest_station_weather_from_db(db_path: Path) -> Dict[str, Dict[str, Any]]:
    """Read the latest persisted NWP snapshot per station from data/weather.db without modifying it."""
    if not db_path.exists():
        return {}
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT w.*
            FROM weather_observations w
            INNER JOIN (
                SELECT station_id, MAX(timestamp) AS max_ts
                FROM weather_observations
                WHERE is_forecast = 0
                GROUP BY station_id
            ) m ON w.station_id = m.station_id AND w.timestamp = m.max_ts
            WHERE w.is_forecast = 0
            ORDER BY w.station_id
            """
        ).fetchall()
        # Fallback if table is named hourly_weather or similar: check schema if empty
        return {r["station_id"]: dict(r) for r in rows}
    except sqlite3.OperationalError:
        return {}
    finally:
        conn.close()


def _compute_station_windows_from_db(db_path: Path, station_id: str) -> Dict[str, Any]:
    """Compute causal 1h, 3h, 24h, 72h, api_7d, and latest soil moisture from SQLite."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        table = "weather_records" if "weather_records" in tables else (
            "weather_observations" if "weather_observations" in tables else None
        )
        if not table:
            return {}
        rows = conn.execute(
            f"SELECT * FROM {table} WHERE station_id = ? AND is_forecast = 0 ORDER BY observation_timestamp ASC",
            (station_id,),
        ).fetchall()
        if not rows:
            return {}
        latest = dict(rows[-1])
        precips = [r["precipitation_mm"] for r in rows]

        def _sum_last(n: int) -> Optional[float]:
            if len(precips) < n:
                return None
            sl = precips[-n:]
            if any(v is None for v in sl):
                return None
            return round(float(sum(sl)), 3)

        sm_raw = latest.get("soil_moisture_0_to_1cm")
        sm_pct = (
            round(min(100.0, max(0.0, (float(sm_raw) / 0.45) * 100.0)), 2)
            if sm_raw is not None
            else None
        )

        return {
            "latest_observation_timestamp": latest.get("observation_timestamp"),
            "rain_1h_mm": _sum_last(1),
            "rain_3h_mm": _sum_last(3),
            "rain_24h_mm": _sum_last(24),
            "rain_72h_mm": _sum_last(72),
            "api_7d_mm": None if len(precips) < 192 else _sum_last(168),
            "soil_moisture_pct": sm_pct,
            "hourly_records_count": len(rows),
        }
    except sqlite3.OperationalError:
        return {}
    finally:
        conn.close()


def _collect_dataset_coverage_snapshot() -> Dict[str, Any]:
    """Summarize verified local dataset coverage and missing official ground truth."""
    return {
        "chirps_v3_rnl": {
            "evidence_tier": "satellite_and_reanalysis_estimate",
            "is_ground_truth": False,
            "coverage": "1981-01-01 to 2026-10-31 (16,740 days, 100.0% complete)",
            "resolution": "0.05 deg (~5.5 km), daily",
            "local_path": "data/processed/chirps_v3/chirps_v3_historical_features_rnl.csv",
        },
        "chirps_v3_sat": {
            "evidence_tier": "satellite_estimate",
            "is_ground_truth": False,
            "coverage": "1998-01-01 to 2026-10-31 (10,531 days, 100.0% of sat availability)",
            "resolution": "0.05 deg (~5.5 km), daily",
            "local_path": "data/processed/chirps_v3/chirps_v3_historical_features_sat.csv",
        },
        "open_meteo_nwp": {
            "evidence_tier": "model_estimated",
            "is_ground_truth": False,
            "coverage": "Live 72h past + 24h forecast on demand; station weather.db snapshot ends 2026-11-26 (stale)",
            "resolution": "~9-11 km NWP grid, hourly",
            "local_path": "data/weather.db",
        },
        "desinventar_lka": {
            "evidence_tier": "historical_administrative_event_record",
            "is_ground_truth": False,
            "coverage": "1974-10-01 to 2019-12-31 (2,300 rows; 1,014 spatially eligible / 293 unique episodes; 6 verified inside-basin coords; 2020-2026 missing)",
            "resolution": "DSD/GN administrative units (99.43% ungeocoded)",
            "local_path": "data/processed/desinventar/desinventar_chirps_spatial_evidence.json",
        },
        "copernicus_dem_glo30": {
            "evidence_tier": "satellite_estimated_dsm",
            "is_ground_truth": False,
            "coverage": "Kalu Ganga AOI (79.90E-80.70E, 6.40N-6.95N; 2880x1980; elevation & slope verified; D8/TWI unvalidated)",
            "resolution": "~30.8 m (0.000278 deg)",
            "local_path": "data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif",
        },
        "hydrosheds_candidates": {
            "evidence_tier": "derived_candidate_model_data",
            "is_ground_truth": False,
            "coverage": "403 HydroRIVERS segments + 9 HydroBASINS L08 sub-basins (MAIN_BAS=4080049010, candidate_unverified)",
            "resolution": "~500 m (15 arc-sec)",
            "local_path": "data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson",
        },
        "esa_worldcover_2021": {
            "evidence_tier": "satellite_derived_land_cover",
            "is_ground_truth": False,
            "coverage": "Kalu Ganga AOI (6600x9600, 2021 epoch, 0 NoData)",
            "resolution": "10 m (0.000083 deg)",
            "local_path": "data/processed/worldcover_2021/worldcover_2021_v200_kalu_ganga_aoi_epsg4326.tif",
        },
        "isric_soilgrids_250m": {
            "evidence_tier": "model_predicted_soil_properties",
            "is_ground_truth": False,
            "coverage": "94/129 WCS layers acquired (244x356, 0-100 cm; 35 upstream WCS read failures)",
            "resolution": "~250 m (0.00225 deg)",
            "local_path": "data/processed/soilgrids/soilgrids_validation_summary.json",
        },
        "missing_official_ground_truth": {
            "evidence_tier": "measured",
            "available_locally": False,
            "missing_datasets": [
                "Department of Irrigation river stage, discharge, rating curves & official basin GIS (REQ-IRR-2026-01)",
                "Department of Meteorology 08:30 SLST & sub-daily rain-gauge observations (REQ-MET-2026-01)",
                "NBRO verified historical landslide inventory & 1:10k/1:50k hazard zonation GIS (REQ-NBRO-2026-01)",
                "DMC 2020-2026 structured disaster records (desinventar.lk HTTP 500)",
                "GSMB 1:100,000 / 1:50,000 digital geology sheets",
            ],
        },
    }


def run_baseline_evaluation(
    assessment_time_iso: str = FIXED_EVAL_REFERENCE_TIME,
) -> Dict[str, Any]:
    """Execute deterministic baseline evaluation of FloodRiskEngine and LandslideRiskEngine."""
    eval_dt = datetime.fromisoformat(assessment_time_iso).astimezone(COLOMBO_TZ)

    flood_weights = ProvisionalFloodWeights()
    landslide_weights = ProvisionalLandslideWeights()
    flood_engine = FloodRiskEngine(weights=flood_weights)
    landslide_engine = LandslideRiskEngine(weights=landslide_weights)
    uncertainty_reporter = UncertaintyReporter()
    terrain_service = TerrainService()

    terrain_summary = terrain_service.get_terrain_summary()
    station_terrain_map = {
        s["station_id"]: s for s in terrain_summary.get("stations", [])
    }

    db_path = DATA_DIR / "weather.db"
    station_results: List[Dict[str, Any]] = []

    for st_id, st_info in KEY_MONITORING_STATIONS.items():
        w = _compute_station_windows_from_db(db_path, st_id)
        t_st = station_terrain_map.get(st_id, {})

        obs_ts = w.get("latest_observation_timestamp") or assessment_time_iso
        prov_map = {
            "rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value,
        }
        if t_st.get("elevation_m") is not None:
            prov_map["terrain_dem_features"] = ProvenanceLabel.SATELLITE_ESTIMATED.value

        fv = FeatureVector(
            station_id=st_id,
            latitude=st_info.latitude,
            longitude=st_info.longitude,
            observation_time=obs_ts,
            rain_1h_mm=w.get("rain_1h_mm"),
            rain_3h_mm=w.get("rain_3h_mm"),
            rain_24h_mm=w.get("rain_24h_mm"),
            rain_72h_mm=w.get("rain_72h_mm"),
            api_7d_mm=w.get("api_7d_mm"),
            elevation_m=t_st.get("elevation_m"),
            slope_degrees=t_st.get("slope_degrees"),
            aspect_degrees=t_st.get("aspect_degrees"),
            flow_accumulation_cells=t_st.get("flow_accumulation_cells"),
            twi=t_st.get("twi"),
            provenance_by_feature=prov_map,
        )

        flood_res = flood_engine.assess(
            fv,
            district=st_info.district,
            is_verified_river_geometry=False,
            is_hydrology_validated=False,
            assessment_time=eval_dt,
        )
        ls_ctx = LandslideContextInputs(
            soil_moisture_pct=w.get("soil_moisture_pct"),
            is_verified_soil_geology=False,
            is_verified_land_cover=False,
        )
        ls_res = landslide_engine.assess(
            fv,
            context=ls_ctx,
            district=st_info.district,
            is_hydrology_validated=False,
            assessment_time=eval_dt,
        )
        f_unc = uncertainty_reporter.build_from_flood_assessment(flood_res)
        l_unc = uncertainty_reporter.build_from_landslide_assessment(ls_res)

        station_results.append(
            {
                "station_id": st_id,
                "station_name": st_info.name_en,
                "district": st_info.district,
                "coordinates_note": "Approximate town/slope reference (NOT surveyed gauge GPS)",
                "inputs": {
                    "latest_observation_timestamp": obs_ts,
                    "rain_1h_mm": fv.rain_1h_mm,
                    "rain_3h_mm": fv.rain_3h_mm,
                    "rain_24h_mm": fv.rain_24h_mm,
                    "rain_72h_mm": fv.rain_72h_mm,
                    "api_7d_mm": fv.api_7d_mm,
                    "soil_moisture_pct": ls_ctx.soil_moisture_pct,
                    "elevation_m": fv.elevation_m,
                    "slope_degrees": fv.slope_degrees,
                    "flow_accumulation_cells_raw": fv.flow_accumulation_cells,
                    "twi_raw": fv.twi,
                },
                "flood_assessment": {
                    "risk_category": flood_res.risk_category,
                    "provisional_composite_index": flood_res.provisional_composite_index,
                    "is_official_warning": flood_res.is_official_warning,
                    "evidence_quality": flood_res.evidence_quality,
                    "model_uncertainty_level": f_unc.model_uncertainty_level,
                    "excluded_unvalidated_indicators": flood_res.excluded_unvalidated_indicators,
                    "missing_features": flood_res.missing_features,
                },
                "landslide_assessment": {
                    "risk_category": ls_res.risk_category,
                    "provisional_composite_index": ls_res.provisional_composite_index,
                    "is_official_warning": ls_res.is_official_warning,
                    "nbro_reference_level": ls_res.nbro_reference_check["criterion_level"],
                    "evidence_quality": ls_res.evidence_quality,
                    "model_uncertainty_level": l_unc.model_uncertainty_level,
                    "excluded_unvalidated_indicators": ls_res.excluded_unvalidated_indicators,
                    "missing_features": ls_res.missing_features,
                },
            }
        )

    # Edge-case baseline checks: (1) Missing terrain (outside AOI reduced capability), (2) Missing rainfall
    fv_no_terrain = FeatureVector(
        station_id="EDGE-OUTSIDE-AOI",
        latitude=6.9271,
        longitude=79.8612,
        observation_time=assessment_time_iso,
        rain_1h_mm=5.0,
        rain_3h_mm=12.0,
        rain_24h_mm=30.0,
        rain_72h_mm=60.0,
        provenance_by_feature={"rainfall_features": ProvenanceLabel.MODEL_ESTIMATED.value},
    )
    f_edge_noterr = flood_engine.assess(fv_no_terrain, assessment_time=eval_dt)
    l_edge_noterr = landslide_engine.assess(fv_no_terrain, assessment_time=eval_dt)

    fv_no_rain = FeatureVector(
        station_id="EDGE-NO-RAIN",
        latitude=6.6828,
        longitude=80.4034,
        observation_time=assessment_time_iso,
        elevation_m=44.04,
        slope_degrees=15.61,
        provenance_by_feature={"terrain_dem_features": ProvenanceLabel.SATELLITE_ESTIMATED.value},
    )
    f_edge_norain = flood_engine.assess(fv_no_rain, assessment_time=eval_dt)
    l_edge_norain = landslide_engine.assess(fv_no_rain, assessment_time=eval_dt)

    return {
        "evaluation_metadata": {
            "evaluation_type": "DETERMINISTIC_SOFTWARE_AND_INPUT_BASELINE",
            "predictive_validation_status": "UNVALIDATED_NO_LOCAL_GROUND_TRUTH",
            "reference_assessment_time": assessment_time_iso,
            "python_version": platform.python_version(),
            "kalu_ganga_aoi_bbox": asdict(KALU_GANGA_BBOX),
            "hydrology_validated": False,
            "verified_river_geometry": False,
        },
        "model_configuration": {
            "flood_weights": asdict(flood_weights),
            "landslide_weights": asdict(landslide_weights),
            "category_cutoffs": {
                "Low": "< 0.25",
                "Moderate": "0.25 to < 0.50",
                "Elevated": "0.50 to < 0.75",
                "High": ">= 0.75",
            },
            "nbro_reference_criteria": NBRO_THRESHOLDS,
        },
        "dataset_coverage": _collect_dataset_coverage_snapshot(),
        "station_baseline_assessments": station_results,
        "edge_case_behaviour": {
            "missing_terrain_reduced_capability": {
                "flood_category": f_edge_noterr.risk_category,
                "flood_index": f_edge_noterr.provisional_composite_index,
                "flood_evidence_quality": f_edge_noterr.evidence_quality,
                "landslide_category": l_edge_noterr.risk_category,
                "landslide_index": l_edge_noterr.provisional_composite_index,
                "landslide_evidence_quality": l_edge_noterr.evidence_quality,
            },
            "missing_rainfall_insufficient_data": {
                "flood_category": f_edge_norain.risk_category,
                "flood_index": f_edge_norain.provisional_composite_index,
                "landslide_category": l_edge_norain.risk_category,
                "landslide_index": l_edge_norain.provisional_composite_index,
            },
        },
    }


def export_baseline_manifest() -> Dict[str, Any]:
    res = run_baseline_evaluation()
    BASELINE_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = BASELINE_MANIFEST_PATH.with_suffix(".json.part")
    tmp.write_text(json.dumps(res, indent=2), encoding="utf-8")
    tmp.replace(BASELINE_MANIFEST_PATH)
    return res


def build_provenance_complete_manifest_v2(
    generation_timestamp_iso: Optional[str] = None,
    assessment_time_iso: str = FIXED_EVAL_REFERENCE_TIME,
) -> Dict[str, Any]:
    """
    Build provenance-complete v2 baseline manifest preserving v1 outputs untouched.
    Records source file SHA-256s, script hash, dependency versions, separate generation vs.
    reference timestamps, and exact weather.db coverage metadata.
    """
    base = run_baseline_evaluation(assessment_time_iso=assessment_time_iso)
    gen_ts = generation_timestamp_iso or datetime.now(COLOMBO_TZ).isoformat()
    settings = load_api_settings()

    consumed_files = [
        ("weather_db", DATA_DIR / "weather.db", "Open-Meteo NWP SQLite station archive"),
        ("terrain_summary_cache", GEO_DIR / "dem" / "kalu_ganga_terrain_summary.json", "Copernicus DEM GLO-30 cached station terrain summary"),
        ("copernicus_dem_ascii", GEO_DIR / "dem" / "kalu_ganga_copernicus_glo30_clipped.asc", "Copernicus DEM GLO-30 clipped raster"),
        ("copernicus_dem_meta", GEO_DIR / "dem" / "kalu_ganga_copernicus_glo30_clipped.asc.meta.json", "Copernicus DEM GLO-30 raster metadata"),
    ]
    source_hashes = {}
    for key, path, desc in consumed_files:
        sha = compute_file_sha256(path)
        source_hashes[key] = {
            "path": str(path.relative_to(BASE_DIR)).replace("\\", "/"),
            "description": desc,
            "exists": path.is_file(),
            "size_bytes": path.stat().st_size if path.is_file() else None,
            "sha256": sha,
        }

    v1_match: Optional[bool] = None
    if BASELINE_MANIFEST_PATH.is_file():
        v1_data = json.loads(BASELINE_MANIFEST_PATH.read_text(encoding="utf-8"))
        v1_match = (
            v1_data.get("station_baseline_assessments") == base["station_baseline_assessments"]
            and v1_data.get("edge_case_behaviour") == base["edge_case_behaviour"]
            and v1_data.get("model_configuration") == base["model_configuration"]
        )

    return {
        "manifest_version": "2.0",
        "baseline_v1_link": {
            "v1_manifest_path": "data/processed/evaluation/baseline_evaluation_manifest.json",
            "v1_manifest_sha256": compute_file_sha256(BASELINE_MANIFEST_PATH),
            "reproduces_v1_baseline_outputs": v1_match,
        },
        "execution_provenance": {
            "generation_timestamp": gen_ts,
            "reference_assessment_timestamp": assessment_time_iso,
            "evaluation_script_path": "backend/src/models/baseline_evaluation.py",
            "evaluation_script_sha256": compute_file_sha256(Path(__file__).resolve()),
            "application_name": settings.app_name,
            "application_version": settings.app_version,
            "python_version": platform.python_version(),
            "dependency_versions": {
                "numpy": numpy.__version__,
                "pydantic": pydantic.__version__,
                "fastapi": fastapi.__version__,
                "sqlite3": sqlite3.sqlite_version,
            },
        },
        "source_file_hashes": source_hashes,
        "weather_db_coverage": inspect_weather_db_coverage(DATA_DIR / "weather.db"),
        **base,
    }


def export_baseline_manifest_v2() -> Dict[str, Any]:
    res = build_provenance_complete_manifest_v2()
    BASELINE_MANIFEST_V2_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = BASELINE_MANIFEST_V2_PATH.with_suffix(".json.part")
    tmp.write_text(json.dumps(res, indent=2), encoding="utf-8")
    tmp.replace(BASELINE_MANIFEST_V2_PATH)
    return res


if __name__ == "__main__":
    out = export_baseline_manifest_v2()
    print(json.dumps({
        "manifest_version": out["manifest_version"],
        "v1_reproduced": out["baseline_v1_link"]["reproduces_v1_baseline_outputs"],
        "generation_timestamp": out["execution_provenance"]["generation_timestamp"],
        "reference_assessment_timestamp": out["execution_provenance"]["reference_assessment_timestamp"],
        "weather_db_coverage": out["weather_db_coverage"],
        "hashed_files": {k: v["sha256"] for k, v in out["source_file_hashes"].items()},
    }, indent=2))
