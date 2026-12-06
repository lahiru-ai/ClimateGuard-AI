"""
ClimateGuard AI - Historical Event Consolidation & Validation Readiness Audit

Investigates event independence, serial-code semantics, duplicate-record grouping,
and conservative event-consolidation proposals across all 2,300 DesInventar records
integrated with CHIRPS v3.0 spatial evidence.

STRICT SCIENTIFIC & INTEGRITY RULES:
- Does NOT train or evaluate prediction models or modify Flood/Landslide weights/thresholds.
- Does NOT automatically merge uncertain records into confirmed physical disasters.
- Does NOT fabricate coordinates or alter original DesInventar source attributes.
- Preserves all spatial confidence and evidence classifications verbatim.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.config import DATA_DIR

EVIDENCE_JSON_PATH = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_chirps_spatial_evidence.json"
)
SPATIAL_JSON_PATH = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_spatial_verified_research_dataset.json"
)
OUTPUT_GROUPING_JSON = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_event_grouping_research.json"
)


def _dup_signature(rec: Dict[str, Any], src: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        rec.get("event_date"),
        rec.get("district"),
        rec.get("division"),
        rec.get("original_location_description"),
        rec.get("event_type"),
        src.get("deaths"),
        src.get("houses_destroyed"),
        src.get("houses_damaged"),
        src.get("families_affected"),
    )


def build_event_consolidation_research(
    evidence_path: Path = EVIDENCE_JSON_PATH,
    spatial_path: Path = SPATIAL_JSON_PATH,
) -> Dict[str, Any]:
    """Reconstruct episode/serial structure and build a conservative event-grouping proposal."""
    evidence_data = json.loads(evidence_path.read_text(encoding="utf-8"))
    spatial_data = json.loads(spatial_path.read_text(encoding="utf-8"))

    ev_records: List[Dict[str, Any]] = evidence_data["records"]
    sp_by_idx: Dict[int, Dict[str, Any]] = {
        r["record_index"]: r for r in spatial_data["records"]
    }

    valid_recs = [r for r in ev_records if r["date_valid"]]
    invalid_recs = [r for r in ev_records if not r["date_valid"]]
    eligible_recs = [r for r in ev_records if r["spatially_eligible_for_evidence"]]

    # 1. Exact reconstruction of episodes & serial codes
    ep_all: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    ser_all: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in valid_recs:
        ep_all[(r["event_date"], r["event_type"])].append(r)
        if r.get("serial"):
            ser_all[r["serial"]].append(r)

    ep_elig: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    ser_elig: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in eligible_recs:
        ep_elig[(r["event_date"], r["event_type"])].append(r)
        if r.get("serial"):
            ser_elig[r["serial"]].append(r)

    serial_audit = {
        "total_unique_serials_valid_dates": len(ser_all),
        "total_unique_serials_eligible": len(ser_elig),
        "missing_serial_records": sum(1 for r in valid_recs if not r.get("serial")),
        "singleton_serials": sum(1 for lst in ser_all.values() if len(lst) == 1),
        "reused_multi_row_serials": sum(1 for lst in ser_all.values() if len(lst) > 1),
        "serials_spanning_multiple_dates": sum(
            1 for lst in ser_all.values() if len({x["event_date"] for x in lst}) > 1
        ),
        "serials_spanning_multiple_event_types": sum(
            1 for lst in ser_all.values() if len({x["event_type"] for x in lst}) > 1
        ),
        "serials_spanning_multiple_districts": sum(
            1 for lst in ser_all.values() if len({x["district"] for x in lst}) > 1
        ),
        "episodes_with_multiple_serials": sum(
            1 for lst in ep_all.values() if len({x.get("serial") for x in lst if x.get("serial")}) > 1
        ),
        "interpretation": (
            "DesInventar `serial` is a hazard-year campaign/batch code (e.g. FL2008 = 457 rows across "
            "17 dates and 28 DSDs), NOT a unique physical disaster identifier."
        ),
    }

    # 2. Cross-hazard same-date co-occurrence (informational)
    hazards_by_date: Dict[str, set] = defaultdict(set)
    for r in valid_recs:
        hazards_by_date[r["event_date"]].add(r["event_type"])
    multi_hazard_dates = sorted(
        [d for d, hs in hazards_by_date.items() if len(hs) > 1]
    )

    # 3. Conservative Event-Grouping Proposal
    groups: List[Dict[str, Any]] = []
    group_conf_counts: Counter = Counter()
    group_counter = 0

    def _next_gid(prefix: str) -> str:
        nonlocal group_counter
        group_counter += 1
        return f"CG-GRP-{prefix}-{group_counter:04d}"

    # 3a. Invalid-date records -> UNRESOLVED
    for r in invalid_recs:
        sp = sp_by_idx[r["record_index"]]
        groups.append(
            {
                "proposed_group_id": _next_gid("UNRES"),
                "confidence_classification": "UNRESOLVED",
                "grouping_subtype": "invalid_calendar_date",
                "record_count": 1,
                "original_record_ids": [r["original_record_id"]],
                "record_indices": [r["record_index"]],
                "event_dates": [r["event_date"]],
                "event_types": [r["event_type"]],
                "serial_codes": [r.get("serial")],
                "spatial_confidence_classes": [r["confidence_classification"]],
                "evidence_classifications": [r["evidence_classification"]],
                "grouping_rationale": "Invalid calendar date prevents temporal episode assignment.",
                "supporting_evidence": f"Raw date '{r['event_date']}' failed ISO calendar validation.",
                "unresolved_questions": ["Verify original DDMCU/DMC source date for invalid calendar entry."],
                "original_coordinates_preserved": [sp["original_coordinates"]],
            }
        )
        group_conf_counts["UNRESOLVED"] += 1

    # 3b. Valid-date episodes grouped conservatively
    for (ev_date, ev_type), ep_rows in sorted(ep_all.items()):
        # Extract exact duplicate groups first (CONFIRMED_SOURCE_LINK)
        dup_rows = [r for r in ep_rows if r["duplicate_review_flag"]]
        non_dup_rows = [r for r in ep_rows if not r["duplicate_review_flag"]]

        if dup_rows:
            by_sig: Dict[Tuple[Any, ...], List[Dict[str, Any]]] = defaultdict(list)
            for r in dup_rows:
                src = sp_by_idx[r["record_index"]]["source_attributes"]
                by_sig[_dup_signature(r, src)].append(r)
            for _, sig_rows in by_sig.items():
                groups.append(
                    {
                        "proposed_group_id": _next_gid("DUPLINK"),
                        "confidence_classification": "CONFIRMED_SOURCE_LINK",
                        "grouping_subtype": "exact_impact_signature_duplicate_link",
                        "record_count": len(sig_rows),
                        "original_record_ids": [x["original_record_id"] for x in sig_rows],
                        "record_indices": [x["record_index"] for x in sig_rows],
                        "event_dates": [ev_date],
                        "event_types": [ev_type],
                        "serial_codes": sorted({x.get("serial") for x in sig_rows if x.get("serial")}),
                        "spatial_confidence_classes": [x["confidence_classification"] for x in sig_rows],
                        "evidence_classifications": [x["evidence_classification"] for x in sig_rows],
                        "grouping_rationale": (
                            "Records share identical date, district, division, locality, hazard type, "
                            "and impact figures (deaths, houses damaged/destroyed, families affected)."
                        ),
                        "supporting_evidence": "Exact impact-signature match (`duplicate_review_flag=True`).",
                        "unresolved_questions": [
                            "Confirm with DMC whether second DataCard is a clerical duplicate or distinct sub-GN entry."
                        ],
                        "original_coordinates_preserved": [
                            sp_by_idx[x["record_index"]]["original_coordinates"] for x in sig_rows
                        ],
                    }
                )
                group_conf_counts["CONFIRMED_SOURCE_LINK"] += 1

        if not non_dup_rows:
            continue

        if len(non_dup_rows) == 1:
            r = non_dup_rows[0]
            groups.append(
                {
                    "proposed_group_id": _next_gid("SINGLE"),
                    "confidence_classification": "CONFIRMED_SOURCE_LINK",
                    "grouping_subtype": "singleton_date_type_record",
                    "record_count": 1,
                    "original_record_ids": [r["original_record_id"]],
                    "record_indices": [r["record_index"]],
                    "event_dates": [ev_date],
                    "event_types": [ev_type],
                    "serial_codes": [r.get("serial")] if r.get("serial") else [],
                    "spatial_confidence_classes": [r["confidence_classification"]],
                    "evidence_classifications": [r["evidence_classification"]],
                    "grouping_rationale": "Single non-duplicate DataCard on this (event_date, event_type).",
                    "supporting_evidence": "Unique (event_date, event_type) in Ratnapura & Kalutara archive.",
                    "unresolved_questions": (
                        ["Verify whether adjacent dates with same serial represent a multi-day storm."]
                        if r.get("serial") and len(ser_all[r["serial"]]) > 1
                        else []
                    ),
                    "original_coordinates_preserved": [
                        sp_by_idx[r["record_index"]]["original_coordinates"]
                    ],
                }
            )
            group_conf_counts["CONFIRMED_SOURCE_LINK"] += 1
        else:
            serials_in_ep = {x.get("serial") for x in non_dup_rows if x.get("serial")}
            districts_in_ep = {x.get("district") for x in non_dup_rows}
            if len(serials_in_ep) == 1 and len(districts_in_ep) == 1:
                conf = "POSSIBLE_SHARED_EVENT"
                subtype = "same_date_type_serial_and_district"
                rationale = (
                    "Multiple sub-district DataCards share the exact same (event_date, event_type, "
                    "serial, district), consistent with one localized/district storm episode."
                )
                evidence = f"Shared serial {next(iter(serials_in_ep))} within {next(iter(districts_in_ep))}."
                questions = [
                    "Verify whether distinct GN/DSD DataCards represent one continuous physical footprint or separate convective cells."
                ]
            else:
                conf = "SAME_DATE_TYPE_ONLY"
                subtype = (
                    "cross_district_same_date_type"
                    if len(districts_in_ep) > 1
                    else "multi_serial_same_date_type"
                )
                rationale = (
                    "Records share (event_date, event_type) across multiple districts and/or multiple "
                    "serial codes; date+type alone does not confirm a single physical event."
                )
                evidence = f"Districts={sorted(districts_in_ep)}, Serials={sorted(serials_in_ep)}."
                questions = [
                    "Determine whether cross-district or multi-serial records on this date share a synoptic monsoon event or are independent."
                ]

            groups.append(
                {
                    "proposed_group_id": _next_gid("EP"),
                    "confidence_classification": conf,
                    "grouping_subtype": subtype,
                    "record_count": len(non_dup_rows),
                    "original_record_ids": [x["original_record_id"] for x in non_dup_rows],
                    "record_indices": [x["record_index"] for x in non_dup_rows],
                    "event_dates": [ev_date],
                    "event_types": [ev_type],
                    "serial_codes": sorted(serials_in_ep),
                    "spatial_confidence_classes": sorted({x["confidence_classification"] for x in non_dup_rows}),
                    "evidence_classifications": sorted({x["evidence_classification"] for x in non_dup_rows}),
                    "grouping_rationale": rationale,
                    "supporting_evidence": evidence,
                    "unresolved_questions": questions,
                    "original_coordinates_preserved": [
                        sp_by_idx[x["record_index"]]["original_coordinates"] for x in non_dup_rows
                    ],
                }
            )
            group_conf_counts[conf] += 1

    # Verify 100% record conservation
    total_grouped_records = sum(g["record_count"] for g in groups)
    assert total_grouped_records == len(ev_records), (
        f"Record conservation mismatch: {total_grouped_records} != {len(ev_records)}"
    )

    validation_readiness = {
        "descriptive_historical_analysis": {
            "status": "READY_WITH_LIMITATIONS",
            "rationale": "Supports seasonal/district/DSD descriptive summaries if 2000s reporting bias and DataCard pseudo-replication are disclosed.",
        },
        "rainfall_event_association_analysis": {
            "status": "READY_WITH_LIMITATIONS",
            "rationale": "1,006 eligible `rnl` and 950 `sat` records (293 unique episodes) support exploratory screening, constrained by 0.05 deg CHIRPS grid and GN polygon uncertainty.",
        },
        "independent_event_based_model_validation": {
            "status": "NOT_READY",
            "rationale": "Requires deduplicated physical event boundaries, Meteo rain gauges, Irrigation stage/discharge, and NBRO landslide inventories.",
        },
        "spatial_validation": {
            "status": "BLOCKED",
            "rationale": "Only 6 of 2,300 records have verified inside-basin point coordinates (all 2007-2008); 99.43% lack GPS coordinates.",
        },
        "temporal_holdout_validation": {
            "status": "BLOCKED",
            "rationale": "86.19% of eligible records fall in 2000s, only 38 in 2010s, and 0 in 2020-2026 (missing archive).",
        },
    }

    return {
        "summary": {
            "total_source_records": len(ev_records),
            "total_grouped_records": total_grouped_records,
            "valid_date_records": len(valid_recs),
            "invalid_date_records": len(invalid_recs),
            "total_unique_date_event_episodes_all": len(ep_all),
            "total_unique_date_event_episodes_eligible": len(ep_elig),
            "serial_audit": serial_audit,
            "multi_hazard_cooccurrence_dates_count": len(multi_hazard_dates),
            "proposed_groups_total": len(groups),
            "proposed_group_confidence_counts": dict(group_conf_counts),
            "validation_readiness": validation_readiness,
        },
        "groups": groups,
    }


def export_event_consolidation_research() -> Dict[str, Any]:
    res = build_event_consolidation_research()
    OUTPUT_GROUPING_JSON.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUTPUT_GROUPING_JSON.with_suffix(".json.part")
    tmp.write_text(json.dumps(res, indent=2), encoding="utf-8")
    tmp.replace(OUTPUT_GROUPING_JSON)
    return res["summary"]


if __name__ == "__main__":
    print(json.dumps(export_event_consolidation_research(), indent=2))
