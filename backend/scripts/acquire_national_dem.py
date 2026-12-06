"""Phase 2A: National Sri Lanka Copernicus DEM GLO-30 Acquisition & Validation.

- Reuses the 3 existing valid tiles (N06E079, N06E080, N05E080) untouched.
- Preserves both truncated N06E081 files (`.tif` and `.tif.part`) untouched.
- Acquires the 9 outstanding tiles from Microsoft Planetary Computer (`cop-dem-glo-30`)
  into separate `*.pc.tif.part` / `*.pc.tif` files using 128 KB HTTP Range chunks,
  expiry-aware SAS token reuse, max 2 workers, and a 3.0 KB/s low-throughput guard.
- Validates every completed tile individually before marking it COMPLETE.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquisition_utils import compute_sha256, is_html_payload_prefix  # noqa: E402
from gis_pure_utils import read_geotiff_info_and_array  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
EXISTING_DEM_DIR = REPO_ROOT / "data" / "geo" / "dem"
RAW_DEM_DIR = REPO_ROOT / "data" / "raw" / "dem" / "copernicus_glo30"
RECOVERY_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-dem-acquisition-recovery.json"
OUT_MANIFEST = REPO_ROOT / "data" / "manifests" / "national-dem-acquisition-manifest.json"

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/cop-dem-glo-30/items?bbox=79.45,5.85,81.95,9.90&limit=50"
SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/cop-dem-glo-30"

CHUNK_SIZE = 128 * 1024
MIN_THROUGHPUT_BPS = 3000.0


class DemSasTokenManager:
    """Thread-safe Planetary Computer SAS token cache with expiry-aware refresh."""

    def __init__(self, refresh_margin_seconds: int = 120) -> None:
        self._lock = threading.Lock()
        self._token: str | None = None
        self._expires_at: datetime | None = None
        self._margin = timedelta(seconds=refresh_margin_seconds)
        self.fetch_count = 0

    def get_token(self, sess: requests.Session, *, force_refresh: bool = False) -> str:
        with self._lock:
            now = datetime.now(timezone.utc)
            if (
                not force_refresh
                and self._token is not None
                and self._expires_at is not None
                and now < (self._expires_at - self._margin)
            ):
                return self._token
            r = sess.get(SAS_URL, timeout=15)
            r.raise_for_status()
            payload = r.json()
            self._token = payload["token"]
            exp_raw = payload.get("msft:expiry")
            self._expires_at = (
                datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
                if exp_raw
                else now + timedelta(minutes=10)
            )
            self.fetch_count += 1
            return self._token


def validate_dem_geotiff(path: Path, expected_bytes: int, expected_lat: int, expected_lon: int) -> dict[str, Any]:
    actual_bytes = path.stat().st_size
    if actual_bytes != expected_bytes:
        return {"valid": False, "error": f"Size mismatch: {actual_bytes} != {expected_bytes}"}
    try:
        info = read_geotiff_info_and_array(path, read_array=True)
        arr = info["array"]
        if info["shape"] != [3600, 3600]:
            return {"valid": False, "error": f"Unexpected shape: {info['shape']}"}
        if str(info["dtype"]) != "float32":
            return {"valid": False, "error": f"Unexpected dtype: {info['dtype']}"}
        if info["crs_epsg"] != 4326:
            return {"valid": False, "error": f"Unexpected CRS: {info['crs_epsg']}"}
        ox, oy = info["origin"]
        if abs(ox - expected_lon) > 0.01 or abs(oy - (expected_lat + 1)) > 0.01:
            return {"valid": False, "error": f"Unexpected origin: {info['origin']}"}
        vmin = float(np.nanmin(arr))
        vmax = float(np.nanmax(arr))
        if not (-100.0 <= vmin <= vmax <= 3000.0):
            return {"valid": False, "error": f"Implausible elevation range: [{vmin}, {vmax}]"}
        return {
            "valid": True,
            "size_bytes": actual_bytes,
            "sha256": compute_sha256(path),
            "shape": info["shape"],
            "dtype": str(info["dtype"]),
            "crs_epsg": info["crs_epsg"],
            "vertical_datum": "EGM2008 (meters)",
            "origin": info["origin"],
            "resolution": info["resolution"],
            "bounds": info["bounds"],
            "nodata": info["nodata"],
            "min_m": round(vmin, 3),
            "max_m": round(vmax, 3),
        }
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


def download_pc_dem_tile(
    tile_name: str,
    href: str,
    sas_mgr: DemSasTokenManager,
    max_seconds: float,
) -> dict[str, Any]:
    # Parse lat/lon from Copernicus_DSM_COG_10_N06_00_E081_00_DEM
    parts = tile_name.split("_")
    lat = int(parts[4][1:])
    lon = int(parts[6][1:])

    fname = f"{tile_name}.pc.tif"
    dest = RAW_DEM_DIR / fname
    part = RAW_DEM_DIR / f"{fname}.part"

    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-Research/1.0"})

    expected_len = None
    for attempt in range(3):
        try:
            tok = sas_mgr.get_token(sess)
            rh = sess.head(f"{href}?{tok}", timeout=20)
            if rh.status_code == 403:
                tok = sas_mgr.get_token(sess, force_refresh=True)
                rh = sess.head(f"{href}?{tok}", timeout=20)
            rh.raise_for_status()
            cl = rh.headers.get("content-length")
            expected_len = int(cl) if cl and cl.isdigit() else None
            break
        except Exception as exc:
            if attempt == 2:
                return {"tile": tile_name, "source": "Microsoft Planetary Computer", "status": "FAILED_HEAD", "error": str(exc)}
            time.sleep(2 ** attempt)

    if expected_len is None:
        return {"tile": tile_name, "source": "Microsoft Planetary Computer", "status": "FAILED_NO_LENGTH"}

    if dest.exists() and dest.stat().st_size == expected_len:
        val = validate_dem_geotiff(dest, expected_len, lat, lon)
        return {
            "tile": tile_name,
            "source": "Microsoft Planetary Computer",
            "asset_href": href,
            "path": dest.relative_to(REPO_ROOT).as_posix(),
            "status": "COMPLETE" if val["valid"] else "VALIDATION_FAILED",
            "expected_bytes": expected_len,
            "size_bytes": dest.stat().st_size,
            "acquired_at_utc": datetime.now(timezone.utc).isoformat(),
            "validation": val,
        }

    pos = part.stat().st_size if part.exists() else 0
    t_start = time.monotonic()
    speeds: list[float] = []
    print(f"[DEM PC START/RESUME] {fname}: {pos:,} / {expected_len:,} bytes", flush=True)

    while pos < expected_len:
        if time.monotonic() - t_start > max_seconds:
            return {
                "tile": tile_name,
                "source": "Microsoft Planetary Computer",
                "asset_href": href,
                "part_path": part.relative_to(REPO_ROOT).as_posix(),
                "status": "STOPPED_TIME_BUDGET",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "pct_complete": round(pos / expected_len * 100.0, 2),
                "avg_kbps": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
                "sha256_partial": compute_sha256(part) if part.exists() else None,
            }

        end = min(expected_len - 1, pos + CHUNK_SIZE - 1)
        expected_chunk = end - pos + 1
        chunk_ok = False
        last_err = ""
        for attempt in range(3):
            try:
                tok = sas_mgr.get_token(sess)
                nt0 = time.monotonic()
                resp = sess.get(f"{href}?{tok}", headers={"Range": f"bytes={pos}-{end}"}, timeout=45)
                if resp.status_code == 403:
                    tok = sas_mgr.get_token(sess, force_refresh=True)
                    resp = sess.get(f"{href}?{tok}", headers={"Range": f"bytes={pos}-{end}"}, timeout=45)
                if resp.status_code != 206:
                    raise RuntimeError(f"Expected HTTP 206, got {resp.status_code}")
                cr = resp.headers.get("content-range", "")
                if cr and not cr.startswith(f"bytes {pos}-{end}/"):
                    raise RuntimeError(f"Content-Range mismatch: {cr}")
                data = resp.content
                net_dt = max(0.001, time.monotonic() - nt0)
                if len(data) != expected_chunk:
                    raise RuntimeError(f"Length mismatch: {len(data)} != {expected_chunk}")
                if pos == 0 and is_html_payload_prefix(data):
                    raise RuntimeError("HTML payload received")
                with part.open("ab") as fh:
                    fh.write(data)
                    fh.flush()
                bps = len(data) / net_dt
                speeds.append(bps / 1024.0)
                pos += len(data)
                chunk_ok = True
                if pos == expected_len or (pos // CHUNK_SIZE) % 10 == 0:
                    print(f"[DEM {tile_name[21:28]}] {pos:,}/{expected_len:,} ({pos/expected_len*100:.1f}%) @ {bps/1024:.1f} KB/s", flush=True)
                if bps < MIN_THROUGHPUT_BPS and pos < expected_len:
                    return {
                        "tile": tile_name,
                        "source": "Microsoft Planetary Computer",
                        "asset_href": href,
                        "part_path": part.relative_to(REPO_ROOT).as_posix(),
                        "status": "STOPPED_LOW_THROUGHPUT",
                        "size_bytes": pos,
                        "expected_bytes": expected_len,
                        "pct_complete": round(pos / expected_len * 100.0, 2),
                        "last_kbps": round(bps / 1024.0, 2),
                        "sha256_partial": compute_sha256(part),
                    }
                break
            except Exception as exc:
                last_err = str(exc)
                time.sleep(2 ** attempt)

        if not chunk_ok:
            return {
                "tile": tile_name,
                "source": "Microsoft Planetary Computer",
                "asset_href": href,
                "part_path": part.relative_to(REPO_ROOT).as_posix() if part.exists() else None,
                "status": "STOPPED_ERROR",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "pct_complete": round(pos / expected_len * 100.0, 2),
                "error": last_err,
                "sha256_partial": compute_sha256(part) if part.exists() else None,
            }

    if pos != expected_len or part.stat().st_size != expected_len:
        return {"tile": tile_name, "status": "FAILED_SIZE_MISMATCH", "size_bytes": part.stat().st_size, "expected_bytes": expected_len}

    part.replace(dest)
    val = validate_dem_geotiff(dest, expected_len, lat, lon)
    print(f"[DEM COMPLETE] {fname} valid={val.get('valid')}", flush=True)
    return {
        "tile": tile_name,
        "source": "Microsoft Planetary Computer",
        "asset_href": href,
        "path": dest.relative_to(REPO_ROOT).as_posix(),
        "status": "COMPLETE" if val.get("valid") else "VALIDATION_FAILED",
        "expected_bytes": expected_len,
        "size_bytes": dest.stat().st_size,
        "avg_kbps": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
        "acquired_at_utc": datetime.now(timezone.utc).isoformat(),
        "validation": val,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--max-seconds", type=float, default=900.0)
    parser.add_argument("--tiles", nargs="*", default=None)
    args = parser.parse_args()

    RAW_DEM_DIR.mkdir(parents=True, exist_ok=True)
    rec = json.loads(RECOVERY_MANIFEST.read_text(encoding="utf-8"))
    outstanding = [t for t in rec["tiles"] if t["status"] != "VALID_COMPLETE"]
    # Sort smallest to largest so smaller tiles lock in quickly
    outstanding.sort(key=lambda x: x["expected_bytes_aws"])
    if args.tiles:
        outstanding = [t for t in outstanding if any(k in t["tile"] for k in args.tiles)]

    sas_mgr = DemSasTokenManager(refresh_margin_seconds=120)
    results: dict[str, dict[str, Any]] = {}
    if OUT_MANIFEST.exists():
        try:
            prev = json.loads(OUT_MANIFEST.read_text(encoding="utf-8"))
            for item in prev.get("acquired_tiles", []):
                results[item["tile"]] = item
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=2) as ex:
        fut_map = {
            ex.submit(download_pc_dem_tile, t["tile"], t["pc_href"], sas_mgr, args.max_seconds): t["tile"]
            for t in outstanding
        }
        for fut in as_completed(fut_map):
            tid = fut_map[fut]
            results[tid] = fut.result()

    existing_valid = [t for t in rec["tiles"] if t["status"] == "VALID_COMPLETE"]
    payload = {
        "manifest_id": "climateguard-national-dem-acquisition",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sas_token_fetches": sas_mgr.fetch_count,
        "existing_valid_tiles": existing_valid,
        "acquired_tiles": [results[t["tile"]] for t in rec["tiles"] if t["tile"] in results],
    }
    OUT_MANIFEST.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_MANIFEST.relative_to(REPO_ROOT).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
