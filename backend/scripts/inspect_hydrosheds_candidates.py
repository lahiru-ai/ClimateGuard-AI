"""
Pure-Python ESRI Shapefile (.shp + .dbf + .prj) inspector for HydroRIVERS v1.0
and HydroBASINS v1.c Level 08 within the Kalu Ganga AOI.
"""

import json
from pathlib import Path
import struct
from typing import Any, Dict, List, Tuple

from backend.config import GEO_DIR, KALU_GANGA_BBOX, KEY_MONITORING_STATIONS


def read_dbf(dbf_path: Path) -> Tuple[List[str], List[Dict[str, Any]]]:
    with open(dbf_path, "rb") as f:
        header = f.read(32)
        num_records, header_len, record_len = struct.unpack("<IHH", header[4:12])
        num_fields = (header_len - 33) // 32
        fields = []
        for _ in range(num_fields):
            fld = f.read(32)
            name = fld[:11].split(b"\x00", 1)[0].decode("ascii", "ignore").strip()
            ftype = chr(fld[11])
            flen = fld[16]
            fdec = fld[17]
            fields.append((name, ftype, flen, fdec))
        f.seek(header_len)
        records = []
        for _ in range(num_records):
            rec = f.read(record_len)
            if not rec or rec[0:1] == b"*":
                records.append(None)
                continue
            pos = 1
            row: Dict[str, Any] = {}
            for name, ftype, flen, fdec in fields:
                raw = rec[pos : pos + flen].decode("latin1").strip()
                pos += flen
                if not raw:
                    row[name] = None
                elif ftype in ("N", "F"):
                    row[name] = float(raw) if ("." in raw or fdec > 0) else int(raw)
                else:
                    row[name] = raw
            records.append(row)
    return [fl[0] for fl in fields], records


def iter_shp_records(shp_path: Path):
    with open(shp_path, "rb") as f:
        hdr = f.read(100)
        shape_type = struct.unpack("<i", hdr[32:36])[0]
        idx = 0
        while True:
            rec_hdr = f.read(8)
            if len(rec_hdr) < 8:
                break
            _, content_len_words = struct.unpack(">ii", rec_hdr)
            content = f.read(content_len_words * 2)
            stype = struct.unpack("<i", content[0:4])[0]
            if stype == 0:
                yield idx, None, None
            elif stype in (3, 5):  # PolyLine (3) or Polygon (5)
                xmin, ymin, xmax, ymax = struct.unpack("<4d", content[4:36])
                num_parts, num_points = struct.unpack("<ii", content[36:44])
                parts = list(struct.unpack(f"<{num_parts}i", content[44 : 44 + 4 * num_parts]))
                pts_start = 44 + 4 * num_parts
                pts = [
                    struct.unpack("<2d", content[pts_start + i * 16 : pts_start + (i + 1) * 16])
                    for i in range(num_points)
                ]
                rings = []
                for p_i in range(num_parts):
                    s = parts[p_i]
                    e = parts[p_i + 1] if p_i + 1 < num_parts else num_points
                    rings.append([[float(x), float(y)] for x, y in pts[s:e]])
                yield idx, (xmin, ymin, xmax, ymax), (stype, rings)
            else:
                yield idx, None, None
            idx += 1


def bbox_overlaps(b: Tuple[float, float, float, float]) -> bool:
    xmin, ymin, xmax, ymax = b
    return not (
        xmax < KALU_GANGA_BBOX.min_lon
        or xmin > KALU_GANGA_BBOX.max_lon
        or ymax < KALU_GANGA_BBOX.min_lat
        or ymin > KALU_GANGA_BBOX.max_lat
    )


def main() -> None:
    # 1. Inspect HydroRIVERS
    hr_shp = next((GEO_DIR / "rivers" / "raw" / "hydrorivers_v10_as").rglob("*.shp"))
    hr_prj = hr_shp.with_suffix(".prj").read_text(encoding="utf-8", errors="ignore").strip()
    hr_cols, hr_rows = read_dbf(hr_shp.with_suffix(".dbf"))
    hr_candidates = []
    for idx, bbox, geom in iter_shp_records(hr_shp):
        if bbox and bbox_overlaps(bbox) and hr_rows[idx] is not None:
            hr_candidates.append((hr_rows[idx], bbox, geom))

    print(f"HYDRORIVERS: total={len(hr_rows)}, crs={hr_prj[:60]}..., cols={hr_cols}")
    print(f"HYDRORIVERS overlapping Kalu Ganga AOI: {len(hr_candidates)}")
    main_rivs: Dict[Any, int] = {}
    for props, _, _ in hr_candidates:
        mr = props.get("MAIN_RIV")
        main_rivs[mr] = main_rivs.get(mr, 0) + 1
    print("HYDRORIVERS MAIN_RIV counts:", sorted(main_rivs.items(), key=lambda kv: -kv[1])[:10])

    # 2. Inspect HydroBASINS Level 08
    hb_shp = next((GEO_DIR / "watersheds" / "raw" / "hybas_as_lev08_v1c").rglob("*.shp"))
    hb_prj = hb_shp.with_suffix(".prj").read_text(encoding="utf-8", errors="ignore").strip()
    hb_cols, hb_rows = read_dbf(hb_shp.with_suffix(".dbf"))
    hb_candidates = []
    for idx, bbox, geom in iter_shp_records(hb_shp):
        if bbox and bbox_overlaps(bbox) and hb_rows[idx] is not None:
            hb_candidates.append((hb_rows[idx], bbox, geom))

    print(f"HYDROBASINS_L08: total={len(hb_rows)}, crs={hb_prj[:60]}..., cols={hb_cols}")
    print(f"HYDROBASINS_L08 overlapping Kalu Ganga AOI: {len(hb_candidates)}")
    for props, _, _ in hb_candidates:
        print(
            f"  HYBAS_ID={props.get('HYBAS_ID')} MAIN_BAS={props.get('MAIN_BAS')} "
            f"NEXT_DOWN={props.get('NEXT_DOWN')} SUB_AREA={props.get('SUB_AREA')}km2 "
            f"UP_AREA={props.get('UP_AREA')}km2 PFAF_ID={props.get('PFAF_ID')}"
        )


if __name__ == "__main__":
    main()
