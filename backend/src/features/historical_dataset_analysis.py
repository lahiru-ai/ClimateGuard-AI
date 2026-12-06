"""
ClimateGuard AI - Historical Dataset Exploratory Analysis & Bias Assessment

Deterministic, reproducible exploratory analysis of the integrated DesInventar + CHIRPS v3.0
spatial evidence dataset (`desinventar_chirps_spatial_evidence.json`) and background CHIRPS
daily feature series (`rnl` and `sat`, kept strictly separate).

STRICT SCIENTIFIC & INTEGRITY RULES:
- Does NOT train, fit, or calibrate flood/landslide models or modify weights/thresholds.
- Preserves missing values as None/NaN; never substitutes unknown values with 0.0.
- Distinguishes DataCard rows from unique `(event_date, event_type)` episodes and `serial` codes.
- Never infers causation from temporal overlap or converts polygon matches into point coordinates.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from backend.config import DATA_DIR
from backend.src.features.historical_evidence_integration import (
    CHIRPS_RNL_CSV,
    CHIRPS_SAT_CSV,
    OUTPUT_EVIDENCE_JSON,
    load_chirps_feature_csv,
)

SPATIAL_VERIFIED_JSON = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_spatial_verified_research_dataset.json"
)
ANALYSIS_SUMMARY_JSON = (
    DATA_DIR / "processed" / "desinventar" / "historical_dataset_analysis_summary.json"
)

RAINFALL_METRICS: Tuple[str, ...] = (
    "event_date_rain_mm",
    "prev_1d_rain_mm",
    "prev_3d_rain_mm",
    "prev_7d_rain_mm",
    "prev_14d_rain_mm",
    "api_7d_mm",
)


def compute_descriptive_stats(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    """
    Compute deterministic descriptive statistics over a sequence containing floats and/or None.
    Missing (None / non-finite) values are counted explicitly and excluded from numeric stats.
    """
    total = len(values)
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    missing = total - len(clean)
    if not clean:
        return {
            "total_records": total,
            "valid_count": 0,
            "missing_count": missing,
            "missing_pct": round(100.0 * missing / total, 2) if total > 0 else 0.0,
            "mean": None,
            "std": None,
            "min": None,
            "p10": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "p95": None,
            "p99": None,
            "max": None,
        }
    arr = np.sort(np.array(clean, dtype=np.float64))
    pcts = np.percentile(arr, [10, 25, 50, 75, 90, 95, 99])
    return {
        "total_records": total,
        "valid_count": int(arr.size),
        "missing_count": missing,
        "missing_pct": round(100.0 * missing / total, 2),
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr, ddof=1)), 4) if arr.size > 1 else 0.0,
        "min": round(float(arr[0]), 4),
        "p10": round(float(pcts[0]), 4),
        "p25": round(float(pcts[1]), 4),
        "p50": round(float(pcts[2]), 4),
        "p75": round(float(pcts[3]), 4),
        "p90": round(float(pcts[4]), 4),
        "p95": round(float(pcts[5]), 4),
        "p99": round(float(pcts[6]), 4),
        "max": round(float(arr[-1]), 4),
    }


def _summarize_rainfall_block(
    records: Sequence[Dict[str, Any]], product_key: str
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for metric in RAINFALL_METRICS:
        vals = [
            (r.get(product_key) or {}).get(metric)
            for r in records
        ]
        out[metric] = compute_descriptive_stats(vals)
    return out


def run_historical_dataset_analysis(
    evidence_path: Path = OUTPUT_EVIDENCE_JSON,
    spatial_path: Path = SPATIAL_VERIFIED_JSON,
    rnl_csv_path: Path = CHIRPS_RNL_CSV,
    sat_csv_path: Path = CHIRPS_SAT_CSV,
) -> Dict[str, Any]:
    """Run full deterministic exploratory analysis and bias assessment."""
    evidence_data = json.loads(evidence_path.read_text(encoding="utf-8"))
    spatial_data = json.loads(spatial_path.read_text(encoding="utf-8"))
    rnl_bg = load_chirps_feature_csv(rnl_csv_path)
    sat_bg = load_chirps_feature_csv(sat_csv_path)

    records: List[Dict[str, Any]] = evidence_data["records"]
    spatial_records: List[Dict[str, Any]] = spatial_data["records"]
    assert len(records) == len(spatial_records) == 2300

    # 1. Inventory & Missingness
    spatial_conf_counts = Counter(r["confidence_classification"] for r in records)
    evidence_class_counts = Counter(r["evidence_classification"] for r in records)
    basin_status_counts = Counter(r["candidate_basin_intersection_status"] for r in records)
    missing_fields = {
        "division": sum(1 for r in records if not (r.get("division") or "").strip()),
        "location": sum(1 for r in records if not (r.get("original_location_description") or "").strip()),
        "coordinates": sum(
            1 for r in records if (r.get("original_coordinates") or {}).get("latitude") is None
        ),
        "invalid_dates": sum(1 for r in records if not r["date_valid"]),
        "duplicate_flagged": sum(1 for r in records if r["duplicate_review_flag"]),
    }

    # 2. Temporal Analysis & Event-Independence (DataCard rows vs unique date-event episodes vs serials)
    valid_recs = [r for r in records if r["date_valid"]]
    eligible_recs = [r for r in records if r["spatially_eligible_for_evidence"]]

    annual_all = Counter()
    annual_eligible = Counter()
    monthly_all = Counter()
    monthly_eligible = Counter()
    decade_all = Counter()
    decade_eligible = Counter()
    episodes_all = set()
    episodes_eligible = set()
    serials_all = set()
    serials_eligible = set()

    for r in valid_recs:
        d = date.fromisoformat(r["event_date"])
        annual_all[str(d.year)] += 1
        monthly_all[f"{d.month:02d}"] += 1
        decade_all[f"{(d.year // 10) * 10}s"] += 1
        episodes_all.add((r["event_date"], r["event_type"]))
        if r.get("serial"):
            serials_all.add(r["serial"])

    for r in eligible_recs:
        d = date.fromisoformat(r["event_date"])
        annual_eligible[str(d.year)] += 1
        monthly_eligible[f"{d.month:02d}"] += 1
        decade_eligible[f"{(d.year // 10) * 10}s"] += 1
        episodes_eligible.add((r["event_date"], r["event_type"]))
        if r.get("serial"):
            serials_eligible.add(r["serial"])

    # 3. Spatial Analysis
    by_district_all = Counter(r["district"] for r in records)
    by_district_eligible = Counter(r["district"] for r in eligible_recs)
    by_hazard_all = Counter(r["event_type"] for r in records)
    by_hazard_eligible = Counter(r["event_type"] for r in eligible_recs)

    # 4. Rainfall Analysis (RNL and SAT strictly separate)
    eligible_rnl_stats = _summarize_rainfall_block(eligible_recs, "rnl_rainfall_evidence")
    eligible_sat_stats = _summarize_rainfall_block(eligible_recs, "sat_rainfall_evidence")

    by_hazard_rnl: Dict[str, Any] = {}
    by_hazard_sat: Dict[str, Any] = {}
    for haz in ("FLOOD", "LANDSLIDE", "HEAVY RAINS"):
        sub = [r for r in eligible_recs if r["event_type"] == haz]
        by_hazard_rnl[haz] = _summarize_rainfall_block(sub, "rnl_rainfall_evidence")
        by_hazard_sat[haz] = _summarize_rainfall_block(sub, "sat_rainfall_evidence")

    # Background CHIRPS daily climatology
    bg_rnl_stats = compute_descriptive_stats([v["daily_rain_mm"] for v in rnl_bg.values()])
    bg_sat_stats = compute_descriptive_stats([v["daily_rain_mm"] for v in sat_bg.values()])

    # 5. Evidence-Quality Comparisons across Spatial Confidence Classes
    coord_recs = [
        r for r in eligible_recs if r["evidence_classification"] == "COORDINATE_VERIFIED_RAINFALL_AVAILABLE"
    ]
    admin_contained_recs = [
        r for r in eligible_recs if r["evidence_classification"] == "ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE"
    ]
    boundary_recs = [
        r
        for r in eligible_recs
        if r["evidence_classification"] == "BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE"
    ]

    evidence_class_comparisons = {
        "COORDINATE_VERIFIED_RAINFALL_AVAILABLE": {
            "count": len(coord_recs),
            "rnl": _summarize_rainfall_block(coord_recs, "rnl_rainfall_evidence"),
            "sat": _summarize_rainfall_block(coord_recs, "sat_rainfall_evidence"),
        },
        "ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE": {
            "count": len(admin_contained_recs),
            "rnl": _summarize_rainfall_block(admin_contained_recs, "rnl_rainfall_evidence"),
            "sat": _summarize_rainfall_block(admin_contained_recs, "sat_rainfall_evidence"),
        },
        "BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE": {
            "count": len(boundary_recs),
            "rnl": _summarize_rainfall_block(boundary_recs, "rnl_rainfall_evidence"),
            "sat": _summarize_rainfall_block(boundary_recs, "sat_rainfall_evidence"),
        },
        "statistical_interpretability_note": (
            "Coordinate-verified sample (n=6, all from 2007-2008) is far too small for parametric "
            "hypothesis testing against polygon-verified records (n=877) or boundary-uncertain "
            "records (n=123). Differences reflect reporting/selection structure, not physical causation."
        ),
    }

    return {
        "inventory": {
            "desinventar_total_records": len(records),
            "desinventar_valid_date_records": len(valid_recs),
            "desinventar_eligible_records": len(eligible_recs),
            "desinventar_date_range": {
                "min": min(r["event_date"] for r in valid_recs),
                "max": max(r["event_date"] for r in valid_recs),
            },
            "chirps_rnl_rows": len(rnl_bg),
            "chirps_rnl_range": {"min": min(rnl_bg.keys()), "max": max(rnl_bg.keys())},
            "chirps_sat_rows": len(sat_bg),
            "chirps_sat_range": {"min": min(sat_bg.keys()), "max": max(sat_bg.keys())},
            "missing_fields": missing_fields,
            "spatial_confidence_counts": dict(spatial_conf_counts),
            "evidence_classification_counts": dict(evidence_class_counts),
            "candidate_basin_intersection_counts": dict(basin_status_counts),
        },
        "temporal_analysis": {
            "annual_all": dict(sorted(annual_all.items())),
            "annual_eligible": dict(sorted(annual_eligible.items())),
            "monthly_all": dict(sorted(monthly_all.items())),
            "monthly_eligible": dict(sorted(monthly_eligible.items())),
            "decade_all": dict(sorted(decade_all.items())),
            "decade_eligible": dict(sorted(decade_eligible.items())),
            "independence_audit": {
                "all_datacard_rows": len(valid_recs),
                "all_unique_date_event_episodes": len(episodes_all),
                "all_unique_serial_codes": len(serials_all),
                "eligible_datacard_rows": len(eligible_recs),
                "eligible_unique_date_event_episodes": len(episodes_eligible),
                "eligible_unique_serial_codes": len(serials_eligible),
            },
            "post_2019_status": "MISSING_ARCHIVE (0 records; desinventar.lk HTTP 500, NOT confirmed zero-event period).",
        },
        "spatial_analysis": {
            "by_district_all": dict(by_district_all),
            "by_district_eligible": dict(by_district_eligible),
            "by_hazard_all": dict(by_hazard_all),
            "by_hazard_eligible": dict(by_hazard_eligible),
        },
        "rainfall_analysis": {
            "background_chirps_daily": {
                "rnl_1981_2026_10": bg_rnl_stats,
                "sat_1998_2026_10": bg_sat_stats,
            },
            "eligible_overall": {
                "rnl": eligible_rnl_stats,
                "sat": eligible_sat_stats,
            },
            "eligible_by_hazard": {
                "rnl": by_hazard_rnl,
                "sat": by_hazard_sat,
            },
        },
        "evidence_quality_comparisons": evidence_class_comparisons,
    }


def export_analysis_summary() -> Dict[str, Any]:
    summary = run_historical_dataset_analysis()
    ANALYSIS_SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)
    tmp = ANALYSIS_SUMMARY_JSON.with_suffix(".json.part")
    tmp.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    tmp.replace(ANALYSIS_SUMMARY_JSON)
    return summary


if __name__ == "__main__":
    res = export_analysis_summary()
    print(json.dumps({
        "inventory": res["inventory"],
        "independence": res["temporal_analysis"]["independence_audit"],
        "decades_eligible": res["temporal_analysis"]["decade_eligible"],
        "eligible_rnl_event_day": res["rainfall_analysis"]["eligible_overall"]["rnl"]["event_date_rain_mm"],
        "eligible_sat_event_day": res["rainfall_analysis"]["eligible_overall"]["sat"]["event_date_rain_mm"],
    }, indent=2))
