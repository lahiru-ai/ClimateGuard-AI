"""
ClimateGuard AI - Historical Disaster Evidence Integration & Spatial Research Dataset

Integrates completed CHIRPS v3.0 daily/rolling rainfall features (kept strictly separate
for `rnl` and `sat`) with the spatially classified DesInventar dataset under explicit
spatial-eligibility, antecedent-window, and data-availability rules.

STRICT SCIENTIFIC & INTEGRITY RULES:
- Never treat an administrative polygon match as an exact event point coordinate.
- Never claim rainfall caused an event.
- Never mix `rnl` and `sat` or fabricate missing coordinates/rainfall.
- Do not modify FloodRiskEngine or LandslideRiskEngine weights or thresholds.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.config import DATA_DIR

CHIRPS_RNL_CSV = DATA_DIR / "processed" / "chirps_v3" / "chirps_v3_historical_features_rnl.csv"
CHIRPS_SAT_CSV = DATA_DIR / "processed" / "chirps_v3" / "chirps_v3_historical_features_sat.csv"
SPATIAL_DESINVENTAR_JSON = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_spatial_verified_research_dataset.json"
)
OUTPUT_EVIDENCE_JSON = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_chirps_spatial_evidence.json"
)


def _to_float_or_none(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    return float(val)


def load_chirps_feature_csv(path: Path) -> Dict[str, Dict[str, Optional[float]]]:
    """Load CHIRPS historical feature CSV keyed by ISO date string."""
    by_date: Dict[str, Dict[str, Optional[float]]] = {}
    with path.open("r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d_str = row["date"]
            by_date[d_str] = {
                "daily_rain_mm": _to_float_or_none(row.get("daily_rain_mm")),
                "aoi_max_mm": _to_float_or_none(row.get("aoi_max_mm")),
                "roll_1d_mm": _to_float_or_none(row.get("roll_1d_mm")),
                "roll_3d_mm": _to_float_or_none(row.get("roll_3d_mm")),
                "roll_7d_mm": _to_float_or_none(row.get("roll_7d_mm")),
                "ant_3d_mm": _to_float_or_none(row.get("ant_3d_mm")),
                "ant_7d_mm": _to_float_or_none(row.get("ant_7d_mm")),
                "ant_14d_mm": _to_float_or_none(row.get("ant_14d_mm")),
                "api_7d_mm": _to_float_or_none(row.get("api_7d_mm")),
                "daily_percentile": _to_float_or_none(row.get("daily_percentile")),
            }
    return by_date


def _extract_antecedent_evidence(
    feat_map: Dict[str, Dict[str, Optional[float]]],
    event_date_str: str,
    product: str,
) -> Dict[str, Any]:
    """
    Extract rainfall evidence for `event_date_str` from one CHIRPS product (`rnl` or `sat`).
    Window boundary definitions:
    - event_date_rain_mm: R(t) on event date t (event date INCLUDED)
    - prev_1d_rain_mm: R(t - 1 day) (event date EXCLUDED)
    - prev_3d_rain_mm: sum R(t-3..t-1) (event date EXCLUDED)
    - prev_7d_rain_mm: sum R(t-7..t-1) (event date EXCLUDED)
    - prev_14d_rain_mm: sum R(t-14..t-1) (event date EXCLUDED)
    - api_7d_mm: sum_{d=1..7} 0.85^d * R(t-d) (event date EXCLUDED)
    """
    ev_row = feat_map.get(event_date_str)
    prev_date_str = (date.fromisoformat(event_date_str) - timedelta(days=1)).isoformat()
    prev_row = feat_map.get(prev_date_str)

    event_day_rain = ev_row["daily_rain_mm"] if ev_row else None
    prev_1d = prev_row["daily_rain_mm"] if prev_row else None
    prev_3d = ev_row["ant_3d_mm"] if ev_row else None
    prev_7d = ev_row["ant_7d_mm"] if ev_row else None
    prev_14d = ev_row["ant_14d_mm"] if ev_row else None
    api_7d = ev_row["api_7d_mm"] if ev_row else None

    full_14d_available = all(
        v is not None for v in (event_day_rain, prev_1d, prev_3d, prev_7d, prev_14d, api_7d)
    )
    return {
        "product": f"chirps_v3_daily_{product}",
        "event_date_included_for_event_day": True,
        "event_date_excluded_for_antecedent_windows": True,
        "event_date_rain_mm": event_day_rain,
        "prev_1d_rain_mm": prev_1d,
        "prev_3d_rain_mm": prev_3d,
        "prev_7d_rain_mm": prev_7d,
        "prev_14d_rain_mm": prev_14d,
        "api_7d_mm": api_7d,
        "full_14d_window_available": full_14d_available,
    }


def build_spatial_evidence_dataset(
    spatial_json_path: Path = SPATIAL_DESINVENTAR_JSON,
    rnl_csv_path: Path = CHIRPS_RNL_CSV,
    sat_csv_path: Path = CHIRPS_SAT_CSV,
) -> Dict[str, Any]:
    """Integrate spatial DesInventar classifications with separate `rnl` and `sat` rainfall evidence."""
    spatial_data = json.loads(spatial_json_path.read_text(encoding="utf-8"))
    records: List[Dict[str, Any]] = spatial_data["records"]

    rnl_map = load_chirps_feature_csv(rnl_csv_path)
    sat_map = load_chirps_feature_csv(sat_csv_path)

    evidence_counts: Counter = Counter()
    spatial_conf_counts: Counter = Counter()
    decade_counts: Counter = Counter()
    eligible_decade_counts: Counter = Counter()
    hazard_counts_eligible: Counter = Counter()

    integrated_records: List[Dict[str, Any]] = []

    for rec in records:
        conf = rec["confidence_classification"]
        basin_status = rec["candidate_basin_intersection_status"]
        is_dup = bool(rec.get("duplicate_review_flag"))
        d_str = str(rec.get("date_ymd") or "")

        spatial_conf_counts[conf] += 1

        date_valid = True
        try:
            ev_date = date.fromisoformat(d_str)
            decade = f"{(ev_date.year // 10) * 10}s"
            decade_counts[decade] += 1
        except ValueError:
            date_valid = False
            decade = "invalid_date"
            decade_counts["invalid_date"] += 1

        is_spatially_eligible = conf in ("VERIFIED_COORDINATES", "VERIFIED_ADMINISTRATIVE_LOCALITY")

        rnl_ev: Optional[Dict[str, Any]] = None
        sat_ev: Optional[Dict[str, Any]] = None

        if not date_valid:
            ev_class = "INVALID_DATE_EXCLUDED"
            excl_reason = "invalid_calendar_date"
        elif is_dup:
            ev_class = "DUPLICATE_EXCLUDED"
            excl_reason = "duplicate_review_flag"
        elif conf == "VERIFIED_OUTSIDE_CANDIDATE_BASIN":
            ev_class = "OUTSIDE_CANDIDATE_BASIN"
            excl_reason = rec.get("exclusion_reason") or "outside_candidate_basin"
        elif not is_spatially_eligible:
            ev_class = "SPATIALLY_UNRESOLVED"
            excl_reason = rec.get("exclusion_reason") or f"not_spatially_eligible ({conf})"
        else:
            # Eligible: VERIFIED_COORDINATES or VERIFIED_ADMINISTRATIVE_LOCALITY
            rnl_ev = _extract_antecedent_evidence(rnl_map, d_str, "rnl")
            sat_ev = _extract_antecedent_evidence(sat_map, d_str, "sat")
            rnl_ok = rnl_ev["full_14d_window_available"]
            excl_reason = None
            eligible_decade_counts[decade] += 1
            hazard_counts_eligible[rec.get("event") or "UNKNOWN"] += 1

            if basin_status == "INTERSECTS_CANDIDATE_BASIN_BOUNDARY":
                ev_class = (
                    "BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_AVAILABLE"
                    if rnl_ok
                    else "BOUNDARY_INTERSECTION_UNCERTAINTY_RAINFALL_INCOMPLETE"
                )
            elif conf == "VERIFIED_COORDINATES":
                ev_class = (
                    "COORDINATE_VERIFIED_RAINFALL_AVAILABLE"
                    if rnl_ok
                    else "COORDINATE_VERIFIED_RAINFALL_INCOMPLETE"
                )
            else:
                ev_class = (
                    "ADMIN_LOCALITY_VERIFIED_RAINFALL_AVAILABLE"
                    if rnl_ok
                    else "ADMIN_LOCALITY_VERIFIED_RAINFALL_INCOMPLETE"
                )

        evidence_counts[ev_class] += 1

        integrated_records.append(
            {
                "record_index": rec["record_index"],
                "original_record_id": rec["original_record_id"],
                "serial": rec["serial"],
                "clave": rec["clave"],
                "event_date": d_str,
                "date_valid": date_valid,
                "event_type": rec.get("event"),
                "district": rec.get("district"),
                "division": rec.get("division"),
                "original_location_description": rec.get("original_location_description"),
                "original_coordinates": rec.get("original_coordinates"),
                "matched_administrative_unit": rec.get("matched_administrative_unit"),
                "confidence_classification": conf,
                "candidate_basin_intersection_status": basin_status,
                "duplicate_review_flag": is_dup,
                "spatially_eligible_for_evidence": is_spatially_eligible and date_valid and not is_dup,
                "evidence_classification": ev_class,
                "exclusion_reason": excl_reason,
                "rnl_rainfall_evidence": rnl_ev,
                "sat_rainfall_evidence": sat_ev,
                "spatial_support_note": (
                    "Exact point coordinates inside candidate basin."
                    if conf == "VERIFIED_COORDINATES"
                    else (
                        "Administrative GN polygon match only (not exact event point); CHIRPS AOI rainfall is 0.05 deg basin-level context."
                        if conf == "VERIFIED_ADMINISTRATIVE_LOCALITY"
                        else "Excluded from basin-level rainfall evidence."
                    )
                ),
            }
        )

    rnl_complete_eligible = sum(
        1
        for r in integrated_records
        if r["spatially_eligible_for_evidence"]
        and r["rnl_rainfall_evidence"]
        and r["rnl_rainfall_evidence"]["full_14d_window_available"]
    )
    sat_complete_eligible = sum(
        1
        for r in integrated_records
        if r["spatially_eligible_for_evidence"]
        and r["sat_rainfall_evidence"]
        and r["sat_rainfall_evidence"]["full_14d_window_available"]
    )

    return {
        "metadata": {
            "window_definitions": {
                "event_date_rain_mm": "R(t) on event date t (event date INCLUDED)",
                "prev_1d_rain_mm": "R(t - 1 day) (event date EXCLUDED)",
                "prev_3d_rain_mm": "sum_{d=1..3} R(t - d) (event date EXCLUDED)",
                "prev_7d_rain_mm": "sum_{d=1..7} R(t - d) (event date EXCLUDED)",
                "prev_14d_rain_mm": "sum_{d=1..14} R(t - d) (event date EXCLUDED)",
                "api_7d_mm": "sum_{d=1..7} (0.85^d * R(t - d)) (event date EXCLUDED)",
            },
            "rnl_sat_separation": "CHIRPS rnl (1981-2026-10) and sat (1998-2026-10) are stored in separate fields and never mixed.",
            "scientific_caveat": "Evidence classifications reflect data availability only; temporal overlap does NOT establish physical causation or calibrate risk engines.",
        },
        "summary": {
            "total_records": len(records),
            "spatial_confidence_counts": dict(spatial_conf_counts),
            "evidence_classification_counts": dict(evidence_counts),
            "spatially_eligible_nondup_valid_date_count": sum(
                1 for r in integrated_records if r["spatially_eligible_for_evidence"]
            ),
            "eligible_rnl_full_14d_count": rnl_complete_eligible,
            "eligible_sat_full_14d_count": sat_complete_eligible,
            "bias_audit": {
                "all_records_by_decade": dict(sorted(decade_counts.items())),
                "eligible_records_by_decade": dict(sorted(eligible_decade_counts.items())),
                "eligible_records_by_hazard": dict(hazard_counts_eligible),
                "duplicate_rows_excluded": sum(
                    1 for r in integrated_records if r["evidence_classification"] == "DUPLICATE_EXCLUDED"
                ),
                "invalid_dates_excluded": sum(
                    1 for r in integrated_records if r["evidence_classification"] == "INVALID_DATE_EXCLUDED"
                ),
                "post_2019_gap": "2020-2026 DesInventar records unavailable (desinventar.lk HTTP 500).",
            },
        },
        "records": integrated_records,
    }


def export_spatial_evidence_dataset() -> Dict[str, Any]:
    res = build_spatial_evidence_dataset()
    OUTPUT_EVIDENCE_JSON.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUTPUT_EVIDENCE_JSON.with_suffix(".json.part")
    tmp.write_text(json.dumps(res, indent=2), encoding="utf-8")
    tmp.replace(OUTPUT_EVIDENCE_JSON)
    return res["summary"]


if __name__ == "__main__":
    print(json.dumps(export_spatial_evidence_dataset(), indent=2))
