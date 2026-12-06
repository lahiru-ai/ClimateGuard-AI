"""
Unit tests for dataset acquisition safety, checksums, ZIP integrity, raster/vector
metadata inspection, temporal continuity validation, missing-value preservation,
and manifest serialization (Section 12).
"""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from backend.scripts.acquisition_utils import (
    build_manifest,
    check_temporal_continuity,
    compute_sha256,
    download_file_safe,
    inspect_zip_integrity,
    is_html_payload_prefix,
    write_manifest,
)


class _MockResponse:
    def __init__(self, body: bytes, status: int = 200, headers: dict | None = None):
        self._body = body
        self._pos = 0
        self.status = status
        self.headers = headers or {
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(body)),
        }

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            chunk = self._body[self._pos :]
            self._pos = len(self._body)
            return chunk
        chunk = self._body[self._pos : self._pos + n]
        self._pos += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestDatasetAcquisitionUtils(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_download_safety_part_file_sha256_and_html_rejection(self):
        payload = b"PK\x03\x04valid-binary-content"
        dest = self.root / "sample.bin"
        with patch("urllib.request.urlopen", return_value=_MockResponse(payload)):
            res = download_file_safe("https://example.org/sample.bin", dest)
        self.assertEqual(res.status, "DOWNLOADED_UNVALIDATED")
        self.assertTrue(dest.exists())
        self.assertFalse(Path(str(dest) + ".part").exists())
        self.assertEqual(res.sha256, compute_sha256(dest))

        # HTML error page disguised as binary must be rejected cleanly
        html_dest = self.root / "bad.tif"
        html_body = b"<!DOCTYPE html><html><title>Error</title><body>Login</body></html>"
        with patch("urllib.request.urlopen", return_value=_MockResponse(html_body, headers={"Content-Type": "text/html", "Content-Length": str(len(html_body))})):
            bad = download_file_safe("https://example.org/bad.tif", html_dest, expected_non_html=True)
        self.assertEqual(bad.status, "DOWNLOAD_FAILED")
        self.assertFalse(html_dest.exists())
        self.assertTrue(is_html_payload_prefix(html_body))

    def test_download_resume_from_partial_file(self):
        dest = self.root / "resumed.dat"
        part = Path(str(dest) + ".part")
        part.write_bytes(b"hello ")

        def _fake_urlopen(req, timeout=90.0, context=None):
            self.assertEqual(req.get_header("Range"), "bytes=6-")
            return _MockResponse(
                b"world!",
                status=206,
                headers={"Content-Type": "application/octet-stream", "Content-Length": "6"},
            )

        with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
            res = download_file_safe("https://example.org/resumed.dat", dest)
        self.assertEqual(res.status, "DOWNLOADED_UNVALIDATED")
        self.assertEqual(res.resumed_from_bytes, 6)
        self.assertEqual(dest.read_bytes(), b"hello world!")

    def test_zip_integrity_and_corrupt_archive_detection(self):
        good_zip = self.root / "good.zip"
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("hello.txt", "world")
        rep = inspect_zip_integrity(good_zip)
        self.assertTrue(rep["valid"])
        self.assertEqual(rep["member_count"], 1)

        bad_zip = self.root / "bad.zip"
        bad_zip.write_bytes(b"not-a-zip")
        rep_bad = inspect_zip_integrity(bad_zip)
        self.assertFalse(rep_bad["valid"])

    def test_temporal_continuity_and_missing_gaps(self):
        seq = ["2024-01-01", "2024-01-02", "2024-01-05", "2024-01-05"]
        tc = check_temporal_continuity(seq)
        self.assertEqual(tc["earliest"], "2024-01-01")
        self.assertEqual(tc["latest"], "2024-01-05")
        self.assertEqual(tc["duplicate_count"], 1)
        self.assertEqual(tc["missing_days_count"], 2)
        self.assertFalse(tc["is_continuous"])

    def test_manifest_generation_and_status_enforcement(self):
        m = build_manifest(
            dataset_id="test-ds",
            dataset_title="Test Dataset",
            publisher="Test Org",
            official_source_url="https://example.org",
            download_urls=["https://example.org/data.tif"],
            version="1.0",
            license_name="CC BY 4.0",
            attribution="Test Org",
            files=[{"file_name": "data.tif", "size_bytes": 123, "sha256": "abc"}],
            crs="EPSG:4326",
            resolution="0.05 deg",
            spatial_extent={"bbox_wgs84": [79.9, 6.4, 80.7, 6.95]},
            temporal_extent={"earliest": "2020-01-01", "latest": "2020-01-02"},
            variables_or_fields=[{"name": "precip", "unit": "mm/day"}],
            units="mm/day",
            nodata_representation=-9999.0,
            record_or_dimension_summary={"width": 16, "height": 11},
            missing_value_statistics={"missing_pct": 0.0},
            validation_results={"file_integrity": "PASS"},
            known_limitations=["Test only"],
            acquisition_status="ACQUIRED_VALIDATED",
            scientific_suitability_status="ACQUIRED_WITH_LIMITATIONS",
        )
        out = self.root / "manifest.json"
        write_manifest(m, out)
        loaded = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(loaded["dataset_id"], "test-ds")
        self.assertEqual(loaded["nodata_representation"], -9999.0)

        with self.assertRaises(ValueError):
            build_manifest(
                dataset_id="bad",
                dataset_title="Bad",
                publisher="Org",
                official_source_url="https://example.org",
                download_urls=[],
                version="1",
                license_name="CC0",
                attribution="Org",
                files=[],
                crs=None,
                resolution="N/A",
                spatial_extent={},
                temporal_extent={},
                variables_or_fields=[],
                units="N/A",
                nodata_representation=None,
                record_or_dimension_summary={},
                missing_value_statistics={},
                validation_results={},
                known_limitations=[],
                acquisition_status="VERIFIED",  # Prohibited generic status
                scientific_suitability_status="ACQUIRED_VALIDATED",
            )


if __name__ == "__main__":
    unittest.main()
