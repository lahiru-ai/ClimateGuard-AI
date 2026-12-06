"""
ClimateGuard AI - Scientific Dataset Acquisition, Integrity & Validation Utilities.
Implements resumable .part downloads, HTML-rejection content guards, SHA-256 checksums,
raster/vector inspection, temporal validation, and structured manifest generation.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import ssl
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request
import zipfile

try:
    import certifi
except ImportError:
    certifi = None


KALU_GANGA_AOI_BOUNDS = (79.90, 6.40, 80.70, 6.95)  # (min_lon, min_lat, max_lon, max_lat) WGS84 approximate AOI

# Explicit acceptance statuses required by specification Section 8
ACCEPTANCE_STATUSES = frozenset({
    "SOURCE_IDENTIFIED",
    "SOURCE_ACCESSIBLE",
    "METADATA_VERIFIED",
    "DOWNLOAD_IN_PROGRESS",
    "DOWNLOADED_UNVALIDATED",
    "ACQUIRED_VALIDATED",
    "ACQUIRED_WITH_LIMITATIONS",
    "ACCESS_REQUIRES_AUTHENTICATION",
    "DOWNLOAD_FAILED",
    "SOURCE_UNAVAILABLE",
    "NOT_SCIENTIFICALLY_SUITABLE",
})


def build_ssl_context() -> ssl.SSLContext:
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file without loading entire large files into RAM."""
    h = hashlib.sha256()
    with Path(file_path).open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_html_payload_prefix(prefix: bytes) -> bool:
    """Detect whether leading bytes indicate an HTML error/login page rather than binary/CSV data."""
    sample = prefix.lstrip()[:256].lower()
    return (
        sample.startswith(b"<!doctype html")
        or sample.startswith(b"<html")
        or b"<title>" in sample
    )


@dataclass
class DownloadResult:
    url: str
    dest_path: str
    status: str  # DOWNLOADED_UNVALIDATED, DOWNLOAD_FAILED, ACCESS_REQUIRES_AUTHENTICATION, SOURCE_UNAVAILABLE
    http_status: Optional[int] = None
    content_type: Optional[str] = None
    content_length: Optional[int] = None
    bytes_written: int = 0
    sha256: Optional[str] = None
    retrieved_at_utc: Optional[str] = None
    resumed_from_bytes: int = 0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def probe_url(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 30.0,
) -> Dict[str, Any]:
    """Check HTTP status, headers, and Content-Length without downloading payload."""
    ctx = build_ssl_context()
    req_headers = {"User-Agent": "ClimateGuardAI-Research/1.0"}
    if headers:
        req_headers.update(headers)

    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers=req_headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                cl = hdrs.get("content-length")
                return {
                    "url": url,
                    "final_url": resp.geturl(),
                    "http_status": getattr(resp, "status", 200),
                    "content_type": hdrs.get("content-type"),
                    "content_length": int(cl) if cl and cl.isdigit() else None,
                    "accept_ranges": hdrs.get("accept-ranges"),
                    "ok": True,
                }
        except urllib.error.HTTPError as exc:
            if exc.code in (405, 501) and method == "HEAD":
                continue
            return {
                "url": url,
                "final_url": getattr(exc, "url", url),
                "http_status": exc.code,
                "content_type": exc.headers.get("content-type") if exc.headers else None,
                "content_length": None,
                "ok": False,
                "requires_auth": exc.code in (401, 403),
                "error": str(exc),
            }
        except Exception as exc:
            return {
                "url": url,
                "http_status": None,
                "ok": False,
                "requires_auth": False,
                "error": str(exc),
            }
    return {"url": url, "ok": False, "error": "Probe exhausted methods"}


def download_file_safe(
    url: str,
    dest_path: Path,
    *,
    headers: Optional[Dict[str, str]] = None,
    expected_non_html: bool = True,
    max_size_bytes: int = 2 * 1024 * 1024 * 1024,  # 2 GB safety guard
    timeout: float = 90.0,
    max_retries: int = 3,
    backoff_seconds: float = 2.0,
    opener: Optional[urllib.request.OpenerDirector] = None,
) -> DownloadResult:
    """
    Safely download url into dest_path using a temporary .part file, disk-space checks,
    HTTP Range resume (if supported), HTML-payload rejection, and SHA-256 calculation.
    """
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part_path = Path(str(dest) + ".part")

    if dest.exists() and dest.stat().st_size > 0:
        if expected_non_html:
            with dest.open("rb") as f:
                prefix = f.read(512)
            if is_html_payload_prefix(prefix):
                return DownloadResult(
                    url=url,
                    dest_path=str(dest),
                    status="DOWNLOAD_FAILED",
                    error="Existing file appears to be HTML rather than target data.",
                )
        return DownloadResult(
            url=url,
            dest_path=str(dest),
            status="DOWNLOADED_UNVALIDATED",
            bytes_written=dest.stat().st_size,
            sha256=compute_sha256(dest),
            retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
        )

    free_bytes = shutil.disk_usage(dest.parent).free
    req_headers = {"User-Agent": "ClimateGuardAI-Research/1.0"}
    if headers:
        req_headers.update(headers)
    ctx = build_ssl_context()

    last_err: Optional[str] = None
    for attempt in range(1, max_retries + 1):
        resumed_from = part_path.stat().st_size if part_path.exists() else 0
        attempt_headers = dict(req_headers)
        if resumed_from > 0:
            attempt_headers["Range"] = f"bytes={resumed_from}-"

        try:
            req = urllib.request.Request(url, headers=attempt_headers)
            if opener is not None:
                resp_cm = opener.open(req, timeout=timeout)
            else:
                resp_cm = urllib.request.urlopen(req, timeout=timeout, context=ctx)

            with resp_cm as resp:
                status_code = getattr(resp, "status", 200)
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                ctype = (resp_headers.get("content-type") or "").lower()
                cl_raw = resp_headers.get("content-length")
                content_length = int(cl_raw) if cl_raw and cl_raw.isdigit() else None

                if content_length is not None:
                    total_needed = content_length + (resumed_from if status_code == 206 else 0)
                    if total_needed > max_size_bytes:
                        return DownloadResult(
                            url=url,
                            dest_path=str(dest),
                            status="DOWNLOAD_FAILED",
                            http_status=status_code,
                            content_type=ctype,
                            content_length=total_needed,
                            error=f"Download size ({total_needed} B) exceeds safety limit ({max_size_bytes} B).",
                        )
                    if total_needed > free_bytes - 512 * 1024 * 1024:
                        return DownloadResult(
                            url=url,
                            dest_path=str(dest),
                            status="DOWNLOAD_FAILED",
                            http_status=status_code,
                            content_length=total_needed,
                            error=f"Insufficient disk space for {total_needed} B download.",
                        )

                if expected_non_html and "text/html" in ctype:
                    return DownloadResult(
                        url=url,
                        dest_path=str(dest),
                        status="DOWNLOAD_FAILED",
                        http_status=status_code,
                        content_type=ctype,
                        error=f"Rejected unexpected HTML Content-Type '{ctype}' for non-HTML target.",
                    )

                mode = "ab" if (resumed_from > 0 and status_code == 206) else "wb"
                actual_resumed = resumed_from if mode == "ab" else 0
                written = actual_resumed
                first_chunk_checked = actual_resumed > 0

                with part_path.open(mode) as out:
                    while True:
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        if not first_chunk_checked:
                            first_chunk_checked = True
                            if expected_non_html and is_html_payload_prefix(chunk):
                                out.close()
                                part_path.unlink(missing_ok=True)
                                return DownloadResult(
                                    url=url,
                                    dest_path=str(dest),
                                    status="DOWNLOAD_FAILED",
                                    http_status=status_code,
                                    content_type=ctype,
                                    error="Rejected HTML payload body despite non-HTML request.",
                                )
                        out.write(chunk)
                        written += len(chunk)

                if written <= 0:
                    part_path.unlink(missing_ok=True)
                    return DownloadResult(
                        url=url,
                        dest_path=str(dest),
                        status="DOWNLOAD_FAILED",
                        http_status=status_code,
                        error="Empty response (0 bytes written).",
                    )

                if content_length is not None and status_code == 200 and written != content_length:
                    return DownloadResult(
                        url=url,
                        dest_path=str(dest),
                        status="DOWNLOAD_FAILED",
                        http_status=status_code,
                        bytes_written=written,
                        content_length=content_length,
                        error=f"Truncated transfer: expected {content_length} B, got {written} B.",
                    )

                part_path.replace(dest)
                return DownloadResult(
                    url=url,
                    dest_path=str(dest),
                    status="DOWNLOADED_UNVALIDATED",
                    http_status=status_code,
                    content_type=ctype,
                    content_length=content_length,
                    bytes_written=written,
                    sha256=compute_sha256(dest),
                    retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                    resumed_from_bytes=actual_resumed,
                )

        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                return DownloadResult(
                    url=url,
                    dest_path=str(dest),
                    status="ACCESS_REQUIRES_AUTHENTICATION",
                    http_status=exc.code,
                    error=str(exc),
                )
            if exc.code in (404, 410):
                return DownloadResult(
                    url=url,
                    dest_path=str(dest),
                    status="SOURCE_UNAVAILABLE",
                    http_status=exc.code,
                    error=str(exc),
                )
            last_err = f"HTTP {exc.code}: {exc.reason}"
        except Exception as exc:
            last_err = str(exc)

        if attempt < max_retries:
            time.sleep(backoff_seconds * attempt)

    return DownloadResult(
        url=url,
        dest_path=str(dest),
        status="DOWNLOAD_FAILED",
        error=last_err or "Unknown download failure",
    )


def inspect_zip_integrity(zip_path: Path) -> Dict[str, Any]:
    """Verify ZIP archive CRC integrity without leaving broken partial extracts."""
    zp = Path(zip_path)
    if not zp.exists() or zp.stat().st_size == 0:
        return {"valid": False, "error": "Missing or empty zip file"}
    try:
        with zipfile.ZipFile(zp, "r") as zf:
            bad_file = zf.testzip()
            names = zf.namelist()
            return {
                "valid": bad_file is None,
                "bad_file": bad_file,
                "member_count": len(names),
                "members": names[:50],
            }
    except zipfile.BadZipFile as exc:
        return {"valid": False, "error": f"BadZipFile: {exc}"}


def inspect_raster_file(raster_path: Path, aoi_bounds: Tuple[float, float, float, float] = KALU_GANGA_AOI_BOUNDS) -> Dict[str, Any]:
    """Inspect GeoTIFF/raster metadata, statistics, NoData, and AOI intersection using Rasterio."""
    import numpy as np
    import rasterio
    from rasterio.warp import transform_bounds

    rp = Path(raster_path)
    with rasterio.open(rp) as src:
        data = src.read(1, masked=True)
        arr = np.ma.filled(data.astype("float64"), np.nan)
        valid_mask = ~np.isnan(arr)
        valid_count = int(np.sum(valid_mask))
        total_count = int(arr.size)
        b = src.bounds
        wgs_bounds = (
            transform_bounds(src.crs, "EPSG:4326", b.left, b.bottom, b.right, b.top)
            if src.crs is not None
            else (b.left, b.bottom, b.right, b.top)
        )
        overlaps_aoi = not (
            wgs_bounds[2] < aoi_bounds[0]
            or wgs_bounds[0] > aoi_bounds[2]
            or wgs_bounds[3] < aoi_bounds[1]
            or wgs_bounds[1] > aoi_bounds[3]
        )
        return {
            "file": rp.name,
            "driver": src.driver,
            "crs": str(src.crs) if src.crs else None,
            "width": src.width,
            "height": src.height,
            "count": src.count,
            "dtype": str(src.dtypes[0]),
            "res": [float(src.res[0]), float(src.res[1])],
            "nodata": None if src.nodata is None else float(src.nodata),
            "bounds_native": [float(b.left), float(b.bottom), float(b.right), float(b.top)],
            "bounds_wgs84": [round(float(v), 6) for v in wgs_bounds],
            "overlaps_aoi": overlaps_aoi,
            "total_pixels": total_count,
            "valid_pixels": valid_count,
            "nodata_pixels": total_count - valid_count,
            "missing_pct": round(((total_count - valid_count) / total_count) * 100.0, 4) if total_count else 100.0,
            "min": round(float(np.nanmin(arr)), 6) if valid_count > 0 else None,
            "max": round(float(np.nanmax(arr)), 6) if valid_count > 0 else None,
            "mean": round(float(np.nanmean(arr)), 6) if valid_count > 0 else None,
        }


def inspect_vector_file(vector_path: Path, aoi_bounds: Tuple[float, float, float, float] = KALU_GANGA_AOI_BOUNDS) -> Dict[str, Any]:
    """Inspect vector layer metadata, geometry validity, duplicates, and AOI intersection using GeoPandas."""
    import geopandas as gpd
    from shapely.geometry import box

    vp = Path(vector_path)
    gdf = gpd.read_file(vp)
    if len(gdf) == 0:
        return {"file": vp.name, "feature_count": 0, "valid": False, "error": "Empty vector layer"}

    invalid_count = int((~gdf.geometry.is_valid).sum())
    empty_geom_count = int(gdf.geometry.is_empty.sum())
    dup_geom_count = int(gdf.geometry.to_wkb().duplicated().sum())
    b = [float(x) for x in gdf.total_bounds]

    aoi_geom = box(*aoi_bounds)
    if gdf.crs is not None and str(gdf.crs) != "EPSG:4326":
        gdf_wgs = gdf.to_crs("EPSG:4326")
    else:
        gdf_wgs = gdf
    wgs_bounds = [round(float(x), 6) for x in gdf_wgs.total_bounds]
    intersects_aoi_count = int(gdf_wgs.intersects(aoi_geom).sum())

    return {
        "file": vp.name,
        "crs": str(gdf.crs) if gdf.crs else None,
        "feature_count": int(len(gdf)),
        "columns": list(gdf.columns),
        "geometry_types": [str(x) for x in gdf.geometry.geom_type.dropna().unique().tolist()],
        "invalid_geometry_count": invalid_count,
        "empty_geometry_count": empty_geom_count,
        "duplicate_geometry_count": dup_geom_count,
        "bounds_native": b,
        "bounds_wgs84": wgs_bounds,
        "intersects_aoi_count": intersects_aoi_count,
        "valid": len(gdf) > 0 and invalid_count == 0 and empty_geom_count == 0,
    }


def check_temporal_continuity(dates_iso: Sequence[str], expected_step_days: int = 1) -> Dict[str, Any]:
    """Inspect chronological bounds, duplicate dates, and missing intervals in a date sequence."""
    if not dates_iso:
        return {
            "count": 0,
            "earliest": None,
            "latest": None,
            "duplicate_count": 0,
            "missing_days_count": 0,
            "gaps": [],
            "is_continuous": False,
        }
    parsed = sorted(date.fromisoformat(d[:10]) for d in dates_iso)
    unique_dates = sorted(set(parsed))
    dup_count = len(parsed) - len(unique_dates)
    gaps: List[Dict[str, Any]] = []
    missing_days = 0
    for prev_d, curr_d in zip(unique_dates, unique_dates[1:]):
        diff = (curr_d - prev_d).days
        if diff > expected_step_days:
            gap_n = diff - expected_step_days
            missing_days += gap_n
            if len(gaps) < 25:
                gaps.append({"after": prev_d.isoformat(), "before": curr_d.isoformat(), "missing_days": gap_n})
    return {
        "count": len(parsed),
        "unique_dates": len(unique_dates),
        "earliest": unique_dates[0].isoformat(),
        "latest": unique_dates[-1].isoformat(),
        "duplicate_count": dup_count,
        "missing_days_count": missing_days,
        "gaps_sample": gaps,
        "is_continuous": missing_days == 0 and dup_count == 0,
    }


def build_manifest(
    *,
    dataset_id: str,
    dataset_title: str,
    publisher: str,
    official_source_url: str,
    download_urls: List[str],
    version: str,
    license_name: str,
    attribution: str,
    files: List[Dict[str, Any]],
    crs: Optional[str],
    resolution: str,
    spatial_extent: Dict[str, Any],
    temporal_extent: Dict[str, Any],
    variables_or_fields: List[Dict[str, Any]],
    units: str,
    nodata_representation: Any,
    record_or_dimension_summary: Dict[str, Any],
    missing_value_statistics: Dict[str, Any],
    validation_results: Dict[str, Any],
    known_limitations: List[str],
    acquisition_status: str,
    scientific_suitability_status: str,
) -> Dict[str, Any]:
    """Construct a schema-compliant manifest JSON payload (zero credentials/secrets)."""
    if acquisition_status not in ACCEPTANCE_STATUSES:
        raise ValueError(f"Invalid acquisition_status: {acquisition_status}")
    if scientific_suitability_status not in ACCEPTANCE_STATUSES:
        raise ValueError(f"Invalid scientific_suitability_status: {scientific_suitability_status}")

    return {
        "dataset_id": dataset_id,
        "dataset_title": dataset_title,
        "publisher": publisher,
        "official_source_url": official_source_url,
        "download_urls": download_urls,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "version": version,
        "license": license_name,
        "attribution": attribution,
        "files": files,
        "crs": crs,
        "resolution": resolution,
        "spatial_extent": spatial_extent,
        "temporal_extent": temporal_extent,
        "variables_or_fields": variables_or_fields,
        "units": units,
        "nodata_representation": nodata_representation,
        "record_or_dimension_summary": record_or_dimension_summary,
        "missing_value_statistics": missing_value_statistics,
        "validation_results": validation_results,
        "known_limitations": known_limitations,
        "acquisition_status": acquisition_status,
        "scientific_suitability_status": scientific_suitability_status,
    }


def write_manifest(manifest: Dict[str, Any], out_path: Path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
