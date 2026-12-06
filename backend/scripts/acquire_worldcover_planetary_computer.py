"""Controlled ESA WorldCover 2021 v200 acquisition from Microsoft Planetary Computer.

Optimized single resumable downloader:
- Reuses cached STAC asset hrefs (avoiding ~8.4s STAC query on every resume) with STAC fallback.
- Thread-safe SAS token manager that parses `msft:expiry` and reuses the token until
  120 seconds before expiry (or on HTTP 403).
- Uses 128 KB HTTP Range chunks (empirically verified vs 256 KB ReadTimeoutError on throttled links),
  strict `Content-Range` validation, bounded retries, max 2 workers, and low-throughput guard.
- Never modifies AWS-origin complete or `.tif.part` files; only promotes `*.pc.tif.part` -> `*.pc.tif`
  after exact byte-length and GeoTIFF integrity validation pass.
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
RAW_DIR = REPO_ROOT / "data" / "raw" / "worldcover_2021"
OUT_MANIFEST = REPO_ROOT / "data" / "manifests" / "worldcover-planetary-computer-acquisition.json"
SOURCE_CACHE = REPO_ROOT / "data" / "manifests" / "worldcover-source-comparison.json"

STAC_URL = (
    "https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover/items"
    "?bbox=79.45,5.85,81.95,9.90&datetime=2021-01-01T00:00:00Z/2021-12-31T23:59:59Z"
)
SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/esa-worldcover"
TARGET_TILES = ["N03E078", "N06E081", "N09E078"]
VALID_CODES = {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}

DEFAULT_CHUNK_KB = 128
MIN_THROUGHPUT_BPS = 3000.0


def _rel_path(p: Path) -> str:
    try:
        return p.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return p.as_posix()


class SasTokenManager:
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
            if exp_raw:
                self._expires_at = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
            else:
                self._expires_at = now + timedelta(minutes=10)
            self.fetch_count += 1
            return self._token


def resolve_tile_hrefs(sess: requests.Session) -> dict[str, str]:
    """Resolve STAC asset hrefs, reusing cached comparison manifest when available."""
    hrefs: dict[str, str] = {}
    if SOURCE_CACHE.exists():
        try:
            cached = json.loads(SOURCE_CACHE.read_text(encoding="utf-8"))
            for it in cached.get("planetary_computer", {}).get("items", []):
                item_id = it.get("id", "")
                for t in TARGET_TILES:
                    if t in item_id and it.get("href"):
                        hrefs[t] = it["href"]
        except Exception:
            hrefs = {}

    if all(t in hrefs for t in TARGET_TILES):
        return hrefs

    stac = sess.get(STAC_URL, timeout=20)
    stac.raise_for_status()
    for it in stac.json().get("features", []):
        item_id = it.get("id", "")
        for t in TARGET_TILES:
            if t in item_id:
                hrefs[t] = it["assets"]["map"]["href"]
    return hrefs


def validate_completed_geotiff(path: Path, expected_bytes: int) -> dict[str, Any]:
    actual_bytes = path.stat().st_size
    if actual_bytes != expected_bytes:
        return {"valid": False, "error": f"Size mismatch: {actual_bytes} != {expected_bytes}"}
    try:
        info = read_geotiff_info_and_array(path, read_array=False)
        ox, oy = info["origin"]
        rx, ry = info["resolution"]
        win = read_geotiff_info_and_array(
            path,
            read_array=True,
            window_bounds=(ox + 100 * rx, oy - 200 * ry, ox + 200 * rx, oy - 100 * ry),
        )
        codes = set(np.unique(win["array"]).tolist())
        if not codes.issubset(VALID_CODES):
            return {"valid": False, "error": f"Unexpected WorldCover codes: {sorted(codes)}"}
        return {
            "valid": True,
            "size_bytes": actual_bytes,
            "sha256": compute_sha256(path),
            "shape": info["shape"],
            "dtype": info["dtype"],
            "crs_epsg": info["crs_epsg"],
            "origin": info["origin"],
            "resolution": info["resolution"],
            "nodata": info["nodata"],
            "sample_codes": sorted(codes),
        }
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


def download_pc_tile(
    tile: str,
    href: str,
    sas_mgr: SasTokenManager,
    max_seconds: float,
    chunk_size: int,
) -> dict[str, Any]:
    fname = f"ESA_WorldCover_10m_2021_v200_{tile}_Map.pc.tif"
    dest = RAW_DIR / fname
    part = RAW_DIR / f"{fname}.part"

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
                return {
                    "tile": tile,
                    "source": "Microsoft Planetary Computer",
                    "asset_href": href,
                    "status": "FAILED_HEAD",
                    "size_bytes": part.stat().st_size if part.exists() else 0,
                    "error": str(exc),
                }
            time.sleep(2 ** attempt)

    if expected_len is None:
        return {"tile": tile, "source": "Microsoft Planetary Computer", "status": "FAILED_NO_LENGTH"}

    if dest.exists() and dest.stat().st_size == expected_len:
        val = validate_completed_geotiff(dest, expected_len)
        return {
            "tile": tile,
            "source": "Microsoft Planetary Computer",
            "asset_href": href,
            "path": dest.relative_to(REPO_ROOT).as_posix(),
            "status": "COMPLETE" if val["valid"] else "VALIDATION_FAILED",
            "expected_bytes": expected_len,
            "size_bytes": dest.stat().st_size,
            "validation": val,
        }

    pos = part.stat().st_size if part.exists() else 0
    if pos > expected_len:
        return {
            "tile": tile,
            "source": "Microsoft Planetary Computer",
            "asset_href": href,
            "part_path": part.relative_to(REPO_ROOT).as_posix(),
            "status": "FAILED_SIZE_EXCEEDS_EXPECTED",
            "size_bytes": pos,
            "expected_bytes": expected_len,
        }

    t_start = time.monotonic()
    speeds: list[float] = []
    timings = {"network_s": 0.0, "disk_write_s": 0.0, "hash_s": 0.0, "retries": 0}
    print(f"[PC START/RESUME] {fname}: {pos:,} / {expected_len:,} bytes", flush=True)

    while pos < expected_len:
        if time.monotonic() - t_start > max_seconds:
            ht0 = time.monotonic()
            psha = compute_sha256(part) if part.exists() else None
            timings["hash_s"] = round(time.monotonic() - ht0, 3)
            return {
                "tile": tile,
                "source": "Microsoft Planetary Computer",
                "asset_href": href,
                "part_path": part.relative_to(REPO_ROOT).as_posix(),
                "status": "STOPPED_TIME_BUDGET",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "pct_complete": round(pos / expected_len * 100.0, 2),
                "avg_kbps": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
                "timings": timings,
                "sha256_partial": psha,
            }

        end = min(expected_len - 1, pos + chunk_size - 1)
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
                expected_cr_prefix = f"bytes {pos}-{end}/"
                if cr and not cr.startswith(expected_cr_prefix):
                    raise RuntimeError(f"Content-Range mismatch: {cr} != {expected_cr_prefix}*")
                data = resp.content
                net_dt = max(0.001, time.monotonic() - nt0)
                timings["network_s"] = round(timings["network_s"] + net_dt, 3)
                if len(data) != expected_chunk:
                    raise RuntimeError(f"Range length mismatch: {len(data)} != {expected_chunk}")
                if pos == 0 and is_html_payload_prefix(data):
                    raise RuntimeError("HTML payload received")

                wt0 = time.monotonic()
                with part.open("ab") as fh:
                    fh.write(data)
                    fh.flush()
                timings["disk_write_s"] = round(timings["disk_write_s"] + (time.monotonic() - wt0), 4)

                bps = len(data) / net_dt
                speeds.append(bps / 1024.0)
                pos += len(data)
                chunk_ok = True
                print(f"[PC {tile}] {pos:,}/{expected_len:,} ({pos/expected_len*100:.1f}%) @ {bps/1024:.1f} KB/s", flush=True)
                if bps < MIN_THROUGHPUT_BPS and pos < expected_len:
                    ht0 = time.monotonic()
                    psha = compute_sha256(part)
                    timings["hash_s"] = round(time.monotonic() - ht0, 3)
                    return {
                        "tile": tile,
                        "source": "Microsoft Planetary Computer",
                        "asset_href": href,
                        "part_path": part.relative_to(REPO_ROOT).as_posix(),
                        "status": "STOPPED_LOW_THROUGHPUT",
                        "size_bytes": pos,
                        "expected_bytes": expected_len,
                        "pct_complete": round(pos / expected_len * 100.0, 2),
                        "last_kbps": round(bps / 1024.0, 2),
                        "timings": timings,
                        "sha256_partial": psha,
                    }
                break
            except Exception as exc:
                last_err = str(exc)
                timings["retries"] += 1
                time.sleep(2 ** attempt)

        if not chunk_ok:
            ht0 = time.monotonic()
            psha = compute_sha256(part) if part.exists() else None
            timings["hash_s"] = round(time.monotonic() - ht0, 3)
            return {
                "tile": tile,
                "source": "Microsoft Planetary Computer",
                "asset_href": href,
                "part_path": _rel_path(part) if part.exists() else None,
                "status": "STOPPED_ERROR",
                "size_bytes": pos,
                "expected_bytes": expected_len,
                "pct_complete": round(pos / expected_len * 100.0, 2),
                "error": last_err,
                "timings": timings,
                "sha256_partial": psha,
            }

    if pos != expected_len or part.stat().st_size != expected_len:
        return {
            "tile": tile,
            "source": "Microsoft Planetary Computer",
            "status": "FAILED_INCOMPLETE_FINAL_SIZE",
            "size_bytes": part.stat().st_size,
            "expected_bytes": expected_len,
        }

    part.replace(dest)
    ht0 = time.monotonic()
    val = validate_completed_geotiff(dest, expected_len)
    timings["hash_s"] = round(time.monotonic() - ht0, 3)
    return {
        "tile": tile,
        "source": "Microsoft Planetary Computer",
        "asset_href": href,
        "path": dest.relative_to(REPO_ROOT).as_posix(),
        "status": "COMPLETE" if val.get("valid") else "VALIDATION_FAILED",
        "expected_bytes": expected_len,
        "size_bytes": dest.stat().st_size,
        "avg_kbps": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
        "timings": timings,
        "validation": val,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-seconds", type=float, default=120.0)
    parser.add_argument("--chunk-kb", type=int, default=DEFAULT_CHUNK_KB)
    parser.add_argument("--tiles", nargs="+", default=TARGET_TILES)
    args = parser.parse_args()

    selected_tiles = [t for t in args.tiles if t in TARGET_TILES]
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sess = requests.Session()
    sess.headers.update({"User-Agent": "ClimateGuardAI-Research/1.0"})

    href_by_tile = resolve_tile_hrefs(sess)
    sas_mgr = SasTokenManager(refresh_margin_seconds=120)
    chunk_size = max(64, args.chunk_kb) * 1024

    results: dict[str, dict[str, Any]] = {}
    if OUT_MANIFEST.exists():
        try:
            prev = json.loads(OUT_MANIFEST.read_text(encoding="utf-8"))
            for item in prev.get("tiles", []):
                if item.get("tile") in TARGET_TILES:
                    results[item["tile"]] = item
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=2) as ex:
        fut_map = {
            ex.submit(download_pc_tile, t, href_by_tile[t], sas_mgr, args.max_seconds, chunk_size): t
            for t in selected_tiles
            if t in href_by_tile
        }
        for fut in as_completed(fut_map):
            t = fut_map[fut]
            results[t] = fut.result()

    payload = {
        "manifest_id": "climateguard-worldcover-planetary-computer-acquisition",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stac_collection": "esa-worldcover",
        "sas_token_fetches": sas_mgr.fetch_count,
        "chunk_kb": args.chunk_kb,
        "tiles": [results[t] for t in TARGET_TILES if t in results],
    }
    OUT_MANIFEST.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {_rel_path(OUT_MANIFEST)}", flush=True)


if __name__ == "__main__":
    main()
