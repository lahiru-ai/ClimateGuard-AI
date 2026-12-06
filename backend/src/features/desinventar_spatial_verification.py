"""
ClimateGuard AI - DesInventar Historical Event Spatial Verification & Recoverability

Audits all 2,300 DesInventar historical hydro-meteorological records (Ratnapura & Kalutara)
against Sri Lankan Survey Department / HDX COD-AB ADM3 (DSD) and ADM4 (GN) boundaries and
the candidate HydroBASINS L08 Kalu Ganga watershed.

STRICT SCIENTIFIC & GIS INTEGRITY RULES:
- Never fabricate coordinates or overwrite original DesInventar source attributes.
- Never automatically accept fuzzy or multi-candidate matches as verified geographic matches.
- Never misrepresent an administrative polygon (ADM3/ADM4) as an exact event point coordinate.
- Preserve candidate-watershed boundary intersection uncertainty explicitly.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.config import DATA_DIR, GEO_DIR

DESINVENTAR_JSON_PATH = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_ratnapura_kalutara_hydro_events.json"
)
ADM3_PATH = (
    DATA_DIR / "processed" / "administrative_boundaries" / "lka_adm3_kalu_ganga_dsds_epsg4326.geojson"
)
ADM4_PATH = (
    DATA_DIR / "processed" / "administrative_boundaries" / "lka_adm4_ratnapura_kalutara_gnds_epsg4326.geojson"
)
CANDIDATE_BASIN_PATH = (
    GEO_DIR / "watersheds" / "kalu_ganga_hydrobasins_l08_candidate.geojson"
)
OUTPUT_DATASET_PATH = (
    DATA_DIR / "processed" / "desinventar" / "desinventar_spatial_verified_research_dataset.json"
)

DSD_TRANSLITERATION_ALIASES: Dict[Tuple[str, str], str] = {
    ("Kalutara", "mathugama"): "Matugama",
    ("Kalutara", "walallavita"): "Walallawita",
    ("Ratnapura", "kahawatta"): "Kahawattha",
    ("Ratnapura", "opanayaka"): "Opanayake",
}


def _clean_locality_text(raw: str) -> str:
    txt = raw.strip()
    txt = re.sub(r"\(\s*G\.?\s*N\.?\s*\)", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bG\.?\s*N\.?\b", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s+", " ", txt).strip(" ,.;:-")
    return txt


def _translit_key(text: str) -> str:
    s = _clean_locality_text(text).lower()
    for src, dst in (
        ("th", "t"),
        ("dh", "d"),
        ("bh", "b"),
        ("kh", "k"),
        ("gh", "g"),
        ("ph", "p"),
        ("sh", "s"),
        ("ch", "c"),
        ("oo", "u"),
        ("ee", "i"),
        ("aa", "a"),
        ("w", "v"),
    ):
        s = s.replace(src, dst)
    s = re.sub(r"([a-z])\1+", r"\1", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return s


def _strip_direction_suffix(text: str) -> str:
    s = _clean_locality_text(text).lower()
    s = re.sub(r"\b(north|south|east|west|central|upper|lower)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _point_in_ring(lon: float, lat: float, ring: Sequence[Sequence[float]]) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def _point_in_geom(lon: float, lat: float, geom: Dict[str, Any]) -> bool:
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    for poly in polys:
        if not poly:
            continue
        if _point_in_ring(lon, lat, poly[0]):
            if not any(_point_in_ring(lon, lat, h) for h in poly[1:]):
                return True
    return False


def _point_in_fc(lon: float, lat: float, fc: Dict[str, Any]) -> bool:
    return any(_point_in_geom(lon, lat, ft["geometry"]) for ft in fc.get("features", []))


def _iter_outer_vertices(geom: Dict[str, Any]) -> List[Tuple[float, float]]:
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    polys = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    pts: List[Tuple[float, float]] = []
    for poly in polys:
        if poly and poly[0]:
            ring = poly[0]
            step = max(1, len(ring) // 40)
            for p in ring[::step]:
                pts.append((float(p[0]), float(p[1])))
    return pts


def _polygon_basin_intersection(
    feat: Dict[str, Any], basin_fc: Dict[str, Any]
) -> str:
    """Classify an administrative polygon's relationship to the candidate basin."""
    props = feat.get("properties", {})
    pts = _iter_outer_vertices(feat.get("geometry", {}))
    clat = props.get("center_lat")
    clon = props.get("center_lon")
    if clat is not None and clon is not None:
        pts.append((float(clon), float(clat)))
    if not pts:
        return "UNKNOWN"
    inside_flags = [_point_in_fc(lon, lat, basin_fc) for lon, lat in pts]
    if all(inside_flags):
        return "CONTAINED_IN_CANDIDATE_BASIN"
    if any(inside_flags):
        return "INTERSECTS_CANDIDATE_BASIN_BOUNDARY"
    return "OUTSIDE_CANDIDATE_BASIN"


def _match_dsd(
    district: str,
    division: Optional[str],
    adm3_by_dist: Dict[str, Dict[str, Dict[str, Any]]],
) -> Tuple[Optional[str], Optional[str], str]:
    if not division or not division.strip():
        return None, None, "missing_division"
    div_clean = division.strip()
    dist_map = adm3_by_dist.get(district, {})
    for adm3_name, info in dist_map.items():
        if adm3_name.lower() == div_clean.lower():
            return adm3_name, info.get("adm3_pcode"), "exact_adm3"
    alias = DSD_TRANSLITERATION_ALIASES.get((district, div_clean.lower()))
    if alias and alias in dist_map:
        return alias, dist_map[alias].get("adm3_pcode"), "normalized_transliteration_adm3"
    return None, None, "unmatched_adm3"


def verify_desinventar_spatial_records(
    desinventar_path: Path = DESINVENTAR_JSON_PATH,
    adm4_path: Path = ADM4_PATH,
    basin_path: Path = CANDIDATE_BASIN_PATH,
) -> Dict[str, Any]:
    """Audit and spatially classify all 2,300 DesInventar records against ADM3/ADM4 & candidate basin."""
    records: List[Dict[str, Any]] = json.loads(desinventar_path.read_text(encoding="utf-8"))
    adm4_fc: Dict[str, Any] = json.loads(adm4_path.read_text(encoding="utf-8"))
    basin_fc: Dict[str, Any] = json.loads(basin_path.read_text(encoding="utf-8"))

    # Precompute ADM3 and ADM4 indexes and basin intersection statuses
    adm3_by_dist: Dict[str, Dict[str, Dict[str, Any]]] = {}
    adm4_by_dist_dsd: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    adm4_by_dist: Dict[str, List[Dict[str, Any]]] = {}
    adm4_basin_status: Dict[str, str] = {}
    dsd_basin_flags: Dict[Tuple[str, str], set] = {}

    for ft in adm4_fc.get("features", []):
        p = ft["properties"]
        dist = p["adm2_name"]
        dsd = p["adm3_name"]
        pcode3 = p["adm3_pcode"]
        pcode4 = p["adm4_pcode"]

        bstat = _polygon_basin_intersection(ft, basin_fc)
        adm4_basin_status[pcode4] = bstat
        dsd_basin_flags.setdefault((dist, dsd), set()).add(bstat)

        adm3_by_dist.setdefault(dist, {})[dsd] = {"adm3_pcode": pcode3, "adm3_name": dsd}
        adm4_by_dist_dsd.setdefault((dist, dsd), []).append(ft)
        adm4_by_dist.setdefault(dist, []).append(ft)

    dsd_basin_status: Dict[Tuple[str, str], str] = {}
    for k, flags in dsd_basin_flags.items():
        if flags == {"CONTAINED_IN_CANDIDATE_BASIN"}:
            dsd_basin_status[k] = "CONTAINED_IN_CANDIDATE_BASIN"
        elif flags == {"OUTSIDE_CANDIDATE_BASIN"}:
            dsd_basin_status[k] = "OUTSIDE_CANDIDATE_BASIN"
        else:
            dsd_basin_status[k] = "INTERSECTS_CANDIDATE_BASIN_BOUNDARY"

    confidence_counts: Counter = Counter()
    match_method_counts: Counter = Counter()
    basin_status_counts: Counter = Counter()
    verified_records: List[Dict[str, Any]] = []

    for idx, rec in enumerate(records):
        district = (rec.get("district") or "").strip()
        division = rec.get("division")
        raw_loc = rec.get("location")
        lat = rec.get("latitude")
        lon = rec.get("longitude")
        coord_status = rec.get("coordinate_status")
        is_dup = bool(rec.get("duplicate_review_flag"))

        matched_dsd, matched_dsd_pcode, dsd_method = _match_dsd(district, division, adm3_by_dist)
        matched_adm4_name: Optional[str] = None
        matched_adm4_pcode: Optional[str] = None
        candidate_matches: List[str] = []
        match_method = "none"
        exclusion_reason: Optional[str] = None

        # 1. Existing coordinate records
        if lat is not None and lon is not None and coord_status == "valid_sri_lanka":
            in_basin = _point_in_fc(float(lon), float(lat), basin_fc)
            if in_basin:
                conf = "VERIFIED_COORDINATES"
                basin_status = "POINT_INSIDE_CANDIDATE_BASIN"
                evidence = f"Existing valid Sri Lanka coordinates ({lat}, {lon}) inside candidate HydroBASINS L08."
            else:
                conf = "VERIFIED_OUTSIDE_CANDIDATE_BASIN"
                basin_status = "POINT_OUTSIDE_CANDIDATE_BASIN"
                evidence = f"Existing valid Sri Lanka coordinates ({lat}, {lon}) outside candidate HydroBASINS L08."
                exclusion_reason = "coordinates_outside_candidate_kalu_ganga_basin"
            match_method = "existing_source_coordinates"

        # 2. Administrative-only (no locality text)
        elif not raw_loc or not str(raw_loc).strip():
            conf = "ADMINISTRATIVE_ONLY"
            match_method = dsd_method
            if matched_dsd:
                basin_status = dsd_basin_status.get((district, matched_dsd), "UNKNOWN")
                evidence = f"No locality/GN text; matched to DSD '{matched_dsd}' ({matched_dsd_pcode}) via {dsd_method}."
            else:
                basin_status = "UNKNOWN"
                evidence = f"No locality/GN text and no DSD match (district='{district}', division='{division}')."
            exclusion_reason = "no_locality_or_coordinates_administrative_only"

        # 3. Locality / GN string present -> match against ADM4
        else:
            loc_str = str(raw_loc).strip()
            has_multi = bool(re.search(r"[,;/]|(?:\s+and\s+)|(?:\s*&\s*)", loc_str, flags=re.IGNORECASE))
            if has_multi:
                conf = "AMBIGUOUS_LOCALITY"
                match_method = "multi_locality_string"
                basin_status = (
                    dsd_basin_status.get((district, matched_dsd), "UNKNOWN")
                    if matched_dsd
                    else "UNKNOWN"
                )
                evidence = f"Locality string '{loc_str}' lists multiple places; cannot assign a single GN division."
                exclusion_reason = "ambiguous_multi_locality_string"
            else:
                clean = _clean_locality_text(loc_str)
                pool = (
                    adm4_by_dist_dsd.get((district, matched_dsd), [])
                    if matched_dsd
                    else adm4_by_dist.get(district, [])
                )
                exact_hits = [
                    ft
                    for ft in pool
                    if (ft["properties"].get("adm4_name") or "").strip().lower() == clean.lower()
                ]

                if len(exact_hits) == 1:
                    ft = exact_hits[0]
                    matched_adm4_name = ft["properties"]["adm4_name"]
                    matched_adm4_pcode = ft["properties"]["adm4_pcode"]
                    basin_status = adm4_basin_status[matched_adm4_pcode]
                    match_method = "exact_adm4_within_dsd" if matched_dsd else "exact_adm4_within_district"
                    if basin_status == "OUTSIDE_CANDIDATE_BASIN":
                        conf = "VERIFIED_OUTSIDE_CANDIDATE_BASIN"
                        exclusion_reason = "verified_adm4_outside_candidate_kalu_ganga_basin"
                    else:
                        conf = "VERIFIED_ADMINISTRATIVE_LOCALITY"
                        exclusion_reason = "administrative_polygon_only_no_exact_event_point"
                    evidence = (
                        f"Unique exact normalized match to ADM4 '{matched_adm4_name}' ({matched_adm4_pcode}); "
                        f"polygon != exact event coordinate."
                    )
                elif len(exact_hits) > 1:
                    conf = "AMBIGUOUS_LOCALITY"
                    match_method = "multiple_exact_adm4_matches"
                    candidate_matches = [ft["properties"]["adm4_name"] for ft in exact_hits]
                    basin_status = (
                        dsd_basin_status.get((district, matched_dsd), "UNKNOWN")
                        if matched_dsd
                        else "UNKNOWN"
                    )
                    evidence = f"Multiple exact ADM4 matches for '{clean}': {candidate_matches}."
                    exclusion_reason = "ambiguous_multiple_adm4_matches"
                else:
                    # Check transliteration, directional-prefix, and fuzzy candidates -> NEVER auto-verified
                    t_key = _translit_key(clean)
                    d_key = _strip_direction_suffix(clean)
                    translit_hits = [
                        ft
                        for ft in pool
                        if (ft["properties"].get("adm4_name") or "")
                        and _translit_key(ft["properties"]["adm4_name"]) == t_key
                        and t_key
                    ]
                    dir_hits = [
                        ft
                        for ft in pool
                        if (ft["properties"].get("adm4_name") or "")
                        and _strip_direction_suffix(ft["properties"]["adm4_name"]) == d_key
                        and d_key
                    ]
                    fuzzy_hits = [
                        ft
                        for ft in pool
                        if (ft["properties"].get("adm4_name") or "")
                        and difflib.SequenceMatcher(
                            None, clean.lower(), ft["properties"]["adm4_name"].lower()
                        ).ratio()
                        >= 0.84
                    ]
                    combined = []
                    seen_pc = set()
                    for ft in translit_hits + dir_hits + fuzzy_hits:
                        pc = ft["properties"]["adm4_pcode"]
                        if pc not in seen_pc:
                            seen_pc.add(pc)
                            combined.append(ft)

                    if combined:
                        conf = "AMBIGUOUS_LOCALITY"
                        if len(translit_hits) == 1 and len(combined) == 1:
                            match_method = "transliteration_candidate_requires_review"
                        elif dir_hits:
                            match_method = "directional_subdivision_ambiguous"
                        else:
                            match_method = "fuzzy_candidate_requires_review"
                        candidate_matches = [
                            f"{ft['properties']['adm4_name']} ({ft['properties']['adm4_pcode']})"
                            for ft in combined[:5]
                        ]
                        basin_status = (
                            dsd_basin_status.get((district, matched_dsd), "UNKNOWN")
                            if matched_dsd
                            else "UNKNOWN"
                        )
                        evidence = (
                            f"Non-exact / transliteration / fuzzy candidates for '{clean}' ({match_method}): "
                            f"{candidate_matches}. Not auto-verified."
                        )
                        exclusion_reason = f"unverified_non_exact_match ({match_method})"
                    else:
                        conf = "UNRESOLVED_LOCALITY"
                        match_method = "no_adm4_match"
                        basin_status = (
                            dsd_basin_status.get((district, matched_dsd), "UNKNOWN")
                            if matched_dsd
                            else "UNKNOWN"
                        )
                        evidence = f"No exact, transliteration, or fuzzy ADM4 match for '{clean}'."
                        exclusion_reason = "unresolved_locality_name"

        if is_dup:
            exclusion_reason = (
                f"{exclusion_reason}; duplicate_review_flag"
                if exclusion_reason
                else "duplicate_review_flag"
            )

        confidence_counts[conf] += 1
        match_method_counts[match_method] += 1
        basin_status_counts[basin_status] += 1

        verified_records.append(
            {
                "record_index": idx,
                "original_record_id": rec.get("clave") or f"{rec.get('serial')}__{idx}",
                "serial": rec.get("serial"),
                "clave": rec.get("clave"),
                "date_ymd": rec.get("date_ymd"),
                "event": rec.get("event"),
                "district": district,
                "division": division,
                "original_location_description": raw_loc,
                "original_coordinates": {
                    "latitude": lat,
                    "longitude": lon,
                    "coordinate_status": coord_status,
                },
                "duplicate_review_flag": is_dup,
                "matched_administrative_unit": {
                    "adm2_district": district,
                    "adm3_dsd_name": matched_dsd,
                    "adm3_dsd_pcode": matched_dsd_pcode,
                    "dsd_match_method": dsd_method,
                    "adm4_gn_name": matched_adm4_name,
                    "adm4_gn_pcode": matched_adm4_pcode,
                    "candidate_adm4_matches": candidate_matches,
                },
                "match_method": match_method,
                "confidence_classification": conf,
                "candidate_basin_intersection_status": basin_status,
                "verification_evidence": evidence,
                "exclusion_reason": exclusion_reason,
                "source_attributes": rec,
            }
        )

    return {
        "summary": {
            "total_records": len(records),
            "confidence_classification_counts": dict(confidence_counts),
            "match_method_counts": dict(match_method_counts),
            "candidate_basin_intersection_counts": dict(basin_status_counts),
            "dsds_crossing_candidate_basin_boundary": sorted(
                [f"{d}: {dsd}" for (d, dsd), st in dsd_basin_status.items() if st == "INTERSECTS_CANDIDATE_BASIN_BOUNDARY"]
            ),
            "dsds_outside_candidate_basin": sorted(
                [f"{d}: {dsd}" for (d, dsd), st in dsd_basin_status.items() if st == "OUTSIDE_CANDIDATE_BASIN"]
            ),
            "dsds_contained_in_candidate_basin": sorted(
                [f"{d}: {dsd}" for (d, dsd), st in dsd_basin_status.items() if st == "CONTAINED_IN_CANDIDATE_BASIN"]
            ),
        },
        "records": verified_records,
    }


def export_spatial_verification_dataset() -> Dict[str, Any]:
    res = verify_desinventar_spatial_records()
    OUTPUT_DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUTPUT_DATASET_PATH.with_suffix(".json.part")
    tmp.write_text(json.dumps(res, indent=2), encoding="utf-8")
    tmp.replace(OUTPUT_DATASET_PATH)
    return res["summary"]


if __name__ == "__main__":
    print(json.dumps(export_spatial_verification_dataset(), indent=2))
