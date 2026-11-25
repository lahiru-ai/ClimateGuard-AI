"""
ClimateGuard AI - Department of Meteorology WAS API Connector (Day 11)
Connects to https://was.meteo.gov.lk/api (GET /api/warnings, GET /api/warnings/changes)
using backend-only X-API-Key authentication.

IMPORTANT:
- Never exposes METEO_WAS_API_KEY to frontend code.
- Enforces minimum polling interval to respect the 120 req/60s rate limit.
- Never treats API errors (401/5xx/timeout) as evidence that no warnings exist.
"""

from datetime import datetime
import json
import os
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

from backend.src.data.open_meteo_collector import COLOMBO_TZ
from backend.src.services.warning_service import (
    OfficialWarningRecord,
    WarningService,
    WarningVerificationStatus,
)


METEO_WAS_BASE_URL = "https://was.meteo.gov.lk/api"


class MeteoAPIError(RuntimeError):
    """Raised when was.meteo.gov.lk API key is missing or request fails."""


class MeteoWASConnector:
    """Backend-only client for Sri Lanka Dept of Meteorology Weather Advisory System."""

    MIN_POLL_INTERVAL_SECONDS = 60.0

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout_seconds: float = 8.0,
        min_poll_interval_seconds: float = 60.0,
    ):
        if min_poll_interval_seconds < self.MIN_POLL_INTERVAL_SECONDS:
            raise ValueError(
                f"min_poll_interval_seconds must be >= {self.MIN_POLL_INTERVAL_SECONDS}s."
            )
        self._api_key = (api_key if api_key is not None else os.getenv("METEO_WAS_API_KEY", "")).strip()
        self.timeout_seconds = timeout_seconds
        self.min_poll_interval_seconds = min_poll_interval_seconds
        self._last_poll_at: Optional[datetime] = None
        self.warning_service = WarningService()

    def _require_api_key(self) -> str:
        if not self._api_key:
            raise MeteoAPIError(
                "METEO_WAS_API_KEY is not configured; cannot authenticate to was.meteo.gov.lk."
            )
        return self._api_key

    def _check_rate_limit(self, now: datetime) -> None:
        if self._last_poll_at is not None:
            elapsed = (now - self._last_poll_at).total_seconds()
            if elapsed < self.min_poll_interval_seconds:
                raise MeteoAPIError(
                    f"Polling interval respected: wait {self.min_poll_interval_seconds - elapsed:.1f}s before next poll."
                )

    def fetch_warnings_changes(
        self,
        since: Optional[str] = None,
        lang: str = "en",
    ) -> Dict[str, Any]:
        """
        Poll GET /api/warnings/changes (or /api/warnings) with X-API-Key.
        Raises MeteoAPIError on missing key, HTTP error, or network failure.
        """
        key = self._require_api_key()
        now = datetime.now(COLOMBO_TZ)
        self._check_rate_limit(now)

        params = {"lang": lang}
        if since:
            params["since"] = since
            endpoint = f"{METEO_WAS_BASE_URL}/warnings/changes?{urllib.parse.urlencode(params)}"
        else:
            endpoint = f"{METEO_WAS_BASE_URL}/warnings?{urllib.parse.urlencode(params)}"

        req = urllib.request.Request(
            endpoint,
            headers={
                "X-API-Key": key,
                "Accept": "application/json",
                "User-Agent": "ClimateGuard-AI/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                self._last_poll_at = now
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
            raise MeteoAPIError(f"Dept of Meteorology WAS API request failed: {e}") from e

    def normalize_was_item(
        self,
        item: Dict[str, Any],
        lang: str = "en",
        retrieval_time: Optional[datetime] = None,
    ) -> OfficialWarningRecord:
        """Normalize a single was.meteo.gov.lk warning JSON object into OfficialWarningRecord."""
        ret_dt = retrieval_time or datetime.now(COLOMBO_TZ)
        wid = str(item.get("id", "")).strip()
        edition = item.get("edition")
        ref_no = f"METEO-{wid}-ED{edition}" if edition is not None else f"METEO-{wid}"

        return self.warning_service.validate_and_normalize(
            {
                "warning_id": f"METEO-{wid}",
                "issuing_authority": "Department of Meteorology, Sri Lanka",
                "hazard_type": "severe_weather",
                "official_warning_title": str(item.get("name") or item.get("warning_label") or "Weather Advisory"),
                "warning_reference_number": ref_no,
                "warning_level": item.get("warning_label") or item.get("level"),
                "affected_districts": list(item.get("districts") or []),
                "affected_dsds": list(item.get("divisions") or []),
                "affected_river_basins": [],
                "geographic_scope_level": "district" if item.get("districts") else "national",
                "issued_timestamp": item.get("issued_at") or item.get("published_at") or ret_dt.isoformat(),
                "valid_from_timestamp": item.get("valid_from"),
                "valid_until_timestamp": item.get("valid_until"),
                "original_language": lang if lang in ("en", "si", "ta") else "en",
                "original_text": item.get("summary"),
                "original_bulletin_url": "https://was.meteo.gov.lk/",
                "publication_format": "JSON",
                "retrieval_timestamp": ret_dt.isoformat(),
                "verification_status": WarningVerificationStatus.VERIFIED_OFFICIAL_BULLETIN.value,
                "source_provenance": "Department of Meteorology WAS API (https://was.meteo.gov.lk/api)",
                "is_withdrawn": bool(item.get("withdrawn", False)),
            },
            reference_time=ret_dt,
        )
