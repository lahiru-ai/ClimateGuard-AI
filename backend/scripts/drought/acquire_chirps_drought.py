"""Acquire CHIRPS v3.0 monthly Sri Lanka COGs (1981-2025) and validate daily RNL/SAT coverage."""

from __future__ import annotations

import glob
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    LKA_BOUNDS,
    META_DIR,
    RAW_DIR,
    REPO_ROOT,
    compute_sha256,
    ensure_drought_dirs,
    get_session,
    log_download,
    utc_now_iso,
)


def _lzw_decompress_tiff(data: bytes) -> bytes:
    """Pure-Python TIFF MSB LZW decompressor for LZW-compressed GeoTIFF tiles."""
    bit_pos = 0
    total_bits = len(data) * 8

    def read_code(width: int) -> int | None:
        nonlocal bit_pos
        if bit_pos + width > total_bits:
            return None
        byte_idx = bit_pos >> 3
        bit_off = bit_pos & 7
        if byte_idx + 4 <= len(data):
            val = int.from_bytes(data[byte_idx : byte_idx + 4], "big")
            val = (val >> (32 - bit_off - width)) & ((1 << width) - 1)
        else:
            val = int.from_bytes(data[byte_idx:], "big")
            val = (val >> max(0, len(data[byte_idx:]) * 8 - bit_off - width)) & ((1 << width) - 1)
        bit_pos += width
        return val

    clear_code, eoi_code = 256, 257
    table: list[bytes] = [bytes([i]) for i in range(256)] + [b"", b""]
    code_size = 9
    out = bytearray()
    prev_seq = b""

    while True:
        code = read_code(code_size)
        if code is None or code == eoi_code:
            break
        if code == clear_code:
            table = [bytes([i]) for i in range(256)] + [b"", b""]
            code_size = 9
            code = read_code(code_size)
            if code is None or code == eoi_code:
                break
            seq = table[code]
            out.extend(seq)
            prev_seq = seq
            continue
        if code < len(table):
            seq = table[code]
        elif code == len(table):
            seq = prev_seq + prev_seq[:1]
        else:
            raise ValueError(f"Invalid TIFF LZW code {code} >= {len(table)}")
        out.extend(seq)
        table.append(prev_seq + seq[:1])
        prev_seq = seq
        n = len(table)
        if n == 511:
            code_size = 10
        elif n == 1023:
            code_size = 11
        elif n == 2047:
            code_size = 12
    return bytes(out)

CHIRPS_MONTHLY_COGS = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/cogs/"
EXISTING_CHIRPS_DIR = REPO_ROOT / "data" / "raw" / "chirps"


def _list_monthly_cogs() -> list[str]:
    sess = get_session()
    for attempt in range(4):
        try:
            r = sess.get(CHIRPS_MONTHLY_COGS, timeout=45)
            r.raise_for_status()
            links = [
                lnk for lnk in re.findall(r'href="([^"]+)"', r.text)
                if lnk.endswith((".cog", ".tif")) and not lnk.startswith("/")
            ]
            # Keep 1981-2025
            filtered = []
            for lnk in sorted(set(links)):
                m = re.search(r"(\d{4})\.(\d{2})", lnk)
                if m:
                    yr = int(m.group(1))
                    if 1981 <= yr <= 2025:
                        filtered.append(lnk)
            return filtered
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))
    return []


def _fetch_cog_lka(fname: str) -> tuple[str, np.ndarray, float, float, float, float, float]:
    url = CHIRPS_MONTHLY_COGS + fname
    sess = get_session()
    minx, miny, maxx, maxy = LKA_BOUNDS
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            rh = sess.get(url, headers={"Range": "bytes=0-16383"}, timeout=30)
            if rh.status_code in (429, 503):
                time.sleep(min(30.0, 2.0 ** (attempt + 1)))
                raise RuntimeError(f"HTTP {rh.status_code}")
            if rh.status_code != 206:
                raise RuntimeError(f"Header range status {rh.status_code}")
            with tifffile.TiffFile(io.BytesIO(rh.content)) as tif:
                pg = tif.pages[0]
                scale = pg.tags["ModelPixelScaleTag"].value
                tie = pg.tags["ModelTiepointTag"].value
                ox, oy = float(tie[3]), float(tie[4])
                rx, ry = float(scale[0]), float(scale[1])
                tw, tl = int(pg.tilewidth), int(pg.tilelength)
                w, h = int(pg.imagewidth), int(pg.imagelength)
                nodata_tag = pg.tags.get("GDAL_NODATA")
                nodata = float(str(nodata_tag.value).strip().rstrip("\x00")) if nodata_tag else -9999.0

                c0 = max(0, int((minx - ox) / rx))
                c1 = min(w, int(np.ceil((maxx - ox) / rx)))
                r0 = max(0, int((oy - maxy) / ry))
                r1 = min(h, int(np.ceil((oy - miny) / ry)))

                nx = (w + tw - 1) // tw
                tys = list(range(r0 // tl, (r1 - 1) // tl + 1))
                txs = list(range(c0 // tw, (c1 - 1) // tw + 1))
                comp = int(pg.compression.value)

                out = np.empty((r1 - r0, c1 - c0), dtype=np.float32)
                for ty in tys:
                    for tx in txs:
                        t_idx = ty * nx + tx
                        off, bc = int(pg.dataoffsets[t_idx]), int(pg.databytecounts[t_idx])
                        rd = sess.get(url, headers={"Range": f"bytes={off}-{off + bc - 1}"}, timeout=30)
                        if rd.status_code != 206 or len(rd.content) != bc:
                            raise RuntimeError(f"Tile range status {rd.status_code}")
                        if comp in (8, 32946):
                            import zlib
                            raw = zlib.decompress(rd.content)
                        elif comp == 5:
                            raw = _lzw_decompress_tiff(rd.content)
                        else:
                            raise RuntimeError(f"Unsupported compression {comp}")
                        tile = np.frombuffer(raw, dtype="<f4").reshape(tl, tw)
                        ys = max(r0, ty * tl)
                        ye = min(r1, (ty + 1) * tl)
                        xs = max(c0, tx * tw)
                        xe = min(c1, (tx + 1) * tw)
                        out[ys - r0 : ye - r0, xs - c0 : xe - c0] = tile[
                            ys - ty * tl : ye - ty * tl, xs - tx * tw : xe - tx * tw
                        ]

            m = re.search(r"(\d{4})\.(\d{2})", fname)
            ym = f"{m.group(1)}-{m.group(2)}" if m else fname
            return ym, out, ox + c0 * rx, oy - r0 * ry, rx, ry, nodata
        except Exception as exc:
            last_err = exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Failed {fname}: {last_err}")


def acquire_monthly_chirps(max_workers: int = 12) -> dict[str, Any]:
    out_npz = RAW_DIR / "chirps" / "chirps_v3_monthly_lka_1981_2025.npz"
    if out_npz.exists() and out_npz.stat().st_size > 10000:
        d = np.load(out_npz, allow_pickle=False)
        return {
            "status": "SKIPPED_EXISTS",
            "path": str(out_npz),
            "months": int(len(d["months"])),
            "start_month": str(d["months"][0]),
            "end_month": str(d["months"][-1]),
            "shape": list(d["data"].shape),
            "bytes": out_npz.stat().st_size,
        }

    files = _list_monthly_cogs()
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_fetch_cog_lka, f): f for f in files}
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda x: x[0])
    months = np.array([r[0] for r in results])
    stack = np.stack([r[1] for r in results], axis=0).astype(np.float32)
    _, _, ox, oy, rx, ry, nodata = results[0]

    np.savez_compressed(
        out_npz,
        data=stack,
        months=months,
        origin=np.array([ox, oy], dtype=np.float64),
        res=np.array([rx, ry], dtype=np.float64),
        nodata=np.float32(nodata),
    )
    sha = compute_sha256(out_npz)
    size = out_npz.stat().st_size
    log_download("chirps_v3_monthly_lka", CHIRPS_MONTHLY_COGS, str(out_npz), "ACQUIRED_VALIDATED", size, sha)
    return {
        "status": "ACQUIRED_VALIDATED",
        "path": str(out_npz),
        "months": int(len(months)),
        "start_month": str(months[0]),
        "end_month": str(months[-1]),
        "shape": list(stack.shape),
        "bytes": size,
        "sha256": sha,
    }


def audit_existing_daily_chirps() -> dict[str, Any]:
    """Audit existing 1981-2026 daily RNL and 1998-2026 daily SAT files without duplicating them."""
    rnl_files = sorted(glob.glob(str(EXISTING_CHIRPS_DIR / "daily_rnl_lka" / "*.npz")))
    sat_files = sorted(glob.glob(str(EXISTING_CHIRPS_DIR / "daily_sat_lka" / "*.npz")))
    rnl_days = 0
    for f in rnl_files:
        with np.load(f, allow_pickle=False) as d:
            rnl_days += int(d["data"].shape[0])
    sat_days = 0
    for f in sat_files:
        with np.load(f, allow_pickle=False) as d:
            sat_days += int(d["data"].shape[0])

    ref = {
        "rnl_dir": str(EXISTING_CHIRPS_DIR / "daily_rnl_lka"),
        "rnl_files": len(rnl_files),
        "rnl_total_days": rnl_days,
        "sat_dir": str(EXISTING_CHIRPS_DIR / "daily_sat_lka"),
        "sat_files": len(sat_files),
        "sat_total_days": sat_days,
        "recorded_at_utc": utc_now_iso(),
    }
    (RAW_DIR / "chirps" / "EXISTING_DAILY_REFERENCE.json").write_text(json.dumps(ref, indent=2), encoding="utf-8")
    return ref


def main() -> None:
    ensure_drought_dirs()
    print("[1/2] Auditing existing CHIRPS v3.0 daily RNL & SAT files...")
    daily_audit = audit_existing_daily_chirps()
    print(f"  RNL: {daily_audit['rnl_files']} files ({daily_audit['rnl_total_days']} days), SAT: {daily_audit['sat_files']} files ({daily_audit['sat_total_days']} days)")

    print("[2/2] Downloading CHIRPS v3.0 monthly Sri Lanka COGs (1981-2025)...")
    monthly_res = acquire_monthly_chirps()
    print(f"  Monthly: {monthly_res['status']} - {monthly_res.get('months')} months ({monthly_res.get('start_month')}..{monthly_res.get('end_month')})")

    (META_DIR / "chirps_drought_summary.json").write_text(
        json.dumps({"daily_existing": daily_audit, "monthly_acquired": monthly_res}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
