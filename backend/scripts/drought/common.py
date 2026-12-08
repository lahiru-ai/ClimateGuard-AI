"""Shared utilities for ClimateGuard AI Sri Lanka Drought Dataset Pipeline."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[3]
DROUGHT_ROOT = REPO_ROOT / "data" / "drought"
RAW_DIR = DROUGHT_ROOT / "raw"
PROC_DIR = DROUGHT_ROOT / "processed"
TRAIN_DIR = DROUGHT_ROOT / "training"
META_DIR = DROUGHT_ROOT / "metadata"
TEMP_DIR = DROUGHT_ROOT / "temporary"

# Sri Lanka bounding box (min_lon, min_lat, max_lon, max_lat) in EPSG:4326
LKA_BOUNDS = (79.45, 5.85, 81.95, 9.90)

_LOG_LOCK = threading.Lock()
_SESSION_TLS = threading.local()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_session() -> requests.Session:
    s = getattr(_SESSION_TLS, "session", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": "ClimateGuardAI-DroughtResearch/1.0"})
        _SESSION_TLS.session = s
    return s


def ensure_drought_dirs() -> None:
    subdirs = [
        RAW_DIR / "chirps",
        RAW_DIR / "era5",
        RAW_DIR / "smap",
        RAW_DIR / "modis_ndvi",
        RAW_DIR / "modis_lst",
        RAW_DIR / "gpm",
        RAW_DIR / "dem",
        RAW_DIR / "landcover",
        RAW_DIR / "boundaries",
        RAW_DIR / "reservoirs",
        RAW_DIR / "seasonal_forecasts",
        PROC_DIR / "rainfall",
        PROC_DIR / "temperature",
        PROC_DIR / "evapotranspiration",
        PROC_DIR / "soil_moisture",
        PROC_DIR / "vegetation",
        PROC_DIR / "drought_indices",
        PROC_DIR / "spatial_features",
        PROC_DIR / "district_aggregates",
        TRAIN_DIR / "features",
        TRAIN_DIR / "targets",
        TRAIN_DIR / "train_validation_test",
        META_DIR,
        TEMP_DIR,
    ]
    for d in subdirs:
        d.mkdir(parents=True, exist_ok=True)


def check_free_disk_gb(path: Path = DROUGHT_ROOT) -> float:
    usage = shutil.disk_usage(path if path.exists() else REPO_ROOT)
    return round(usage.free / (1024**3), 2)


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with Path(file_path).open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_html_bytes(prefix: bytes) -> bool:
    sample = prefix.lstrip()[:256].lower()
    return sample.startswith(b"<!doctype html") or sample.startswith(b"<html") or b"<title>" in sample


def log_download(
    dataset_id: str,
    url: str,
    dest_path: str,
    status: str,
    bytes_size: int = 0,
    sha256: str = "",
    error: str = "",
) -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    log_path = META_DIR / "download_log.csv"
    with _LOG_LOCK:
        write_header = not log_path.exists()
        with log_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow([
                    "timestamp_utc",
                    "dataset_id",
                    "url",
                    "dest_path",
                    "status",
                    "bytes",
                    "sha256",
                    "error",
                ])
            writer.writerow([
                utc_now_iso(),
                dataset_id,
                url,
                dest_path,
                status,
                bytes_size,
                sha256,
                error,
            ])


def resumable_download(
    dataset_id: str,
    url: str,
    dest_path: Path,
    timeout: int = 60,
    max_retries: int = 4,
    min_bytes: int = 1,
    verify_gzip: bool = False,
) -> dict[str, Any]:
    """Download a file with .part resume, HTML guard, retries, and SHA-256 verification."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    if dest_path.exists() and dest_path.stat().st_size >= min_bytes:
        if verify_gzip:
            try:
                with gzip.open(dest_path, "rb") as gz:
                    gz.read(64)
            except Exception:
                dest_path.unlink(missing_ok=True)
            else:
                return {
                    "status": "SKIPPED_EXISTS",
                    "path": str(dest_path),
                    "bytes": dest_path.stat().st_size,
                    "sha256": compute_sha256(dest_path),
                }
        else:
            return {
                "status": "SKIPPED_EXISTS",
                "path": str(dest_path),
                "bytes": dest_path.stat().st_size,
                "sha256": compute_sha256(dest_path),
            }

    part_path = dest_path.with_suffix(dest_path.suffix + ".part")
    sess = get_session()
    last_err = ""

    for attempt in range(max_retries):
        try:
            existing_bytes = part_path.stat().st_size if part_path.exists() else 0
            headers = {"Range": f"bytes={existing_bytes}-"} if existing_bytes > 0 else {}
            with sess.get(url, headers=headers, stream=True, timeout=timeout) as resp:
                if resp.status_code == 416 and existing_bytes > 0:
                    # Already complete in .part
                    break
                if resp.status_code in (401, 403):
                    log_download(dataset_id, url, str(dest_path), "ACCESS_REQUIRES_AUTHENTICATION", error=f"HTTP {resp.status_code}")
                    return {"status": "ACCESS_REQUIRES_AUTHENTICATION", "error": f"HTTP {resp.status_code}"}
                if resp.status_code in (404, 410):
                    log_download(dataset_id, url, str(dest_path), "SOURCE_UNAVAILABLE", error=f"HTTP {resp.status_code}")
                    return {"status": "SOURCE_UNAVAILABLE", "error": f"HTTP {resp.status_code}"}
                resp.raise_for_status()

                mode = "ab" if (resp.status_code == 206 and existing_bytes > 0) else "wb"
                first_chunk = True
                with part_path.open(mode) as f:
                    for chunk in resp.iter_content(chunk_size=1024 * 128):
                        if not chunk:
                            continue
                        if first_chunk and mode == "wb":
                            first_chunk = False
                            if is_html_bytes(chunk):
                                raise ValueError("Received HTML payload instead of expected data file")
                        f.write(chunk)

            if part_path.stat().st_size < min_bytes:
                raise ValueError(f"Downloaded file too small ({part_path.stat().st_size} bytes)")

            if verify_gzip:
                with gzip.open(part_path, "rb") as gz:
                    while gz.read(1024 * 512):
                        pass

            os.replace(part_path, dest_path)
            sha = compute_sha256(dest_path)
            size = dest_path.stat().st_size
            log_download(dataset_id, url, str(dest_path), "ACQUIRED_VALIDATED", bytes_size=size, sha256=sha)
            return {"status": "ACQUIRED_VALIDATED", "path": str(dest_path), "bytes": size, "sha256": sha}

        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < max_retries - 1:
                time.sleep(min(30.0, 2.0 ** (attempt + 1)))

    log_download(dataset_id, url, str(dest_path), "DOWNLOAD_FAILED", error=last_err)
    return {"status": "DOWNLOAD_FAILED", "error": last_err}
