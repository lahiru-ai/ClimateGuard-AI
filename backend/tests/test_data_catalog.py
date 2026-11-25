"""
Unit tests for ClimateGuard AI Data Catalog and Provenance Tracking.
"""

import unittest
from backend.src.data.data_catalog import (
    DataCatalog,
    DatasetMetadata,
    DataTier,
    global_catalog,
)


class TestDataCatalog(unittest.TestCase):
    """Test suite for DataCatalog provenance and validation rules."""

    def setUp(self):
        self.catalog = DataCatalog()

    def test_default_registered_datasets(self):
        """Ensure all standard baseline datasets are registered."""
        datasets = self.catalog.list_datasets()
        self.assertGreaterEqual(len(datasets), 5)

        ids = [d.id for d in datasets]
        self.assertIn("open-meteo-weather", ids)
        self.assertIn("copernicus-dem-30m", ids)
        self.assertIn("nbro-landslide-thresholds", ids)
        self.assertIn("irrigation-dept-gauge-stages", ids)
        self.assertIn("hdx-srilanka-admin-boundaries", ids)

    def test_filter_by_tier(self):
        """Test filtering datasets by DataTier."""
        official = self.catalog.list_datasets(tier=DataTier.OFFICIAL_ADVISORY)
        self.assertTrue(all(d.tier == DataTier.OFFICIAL_ADVISORY for d in official))
        self.assertTrue(any(d.id == "nbro-landslide-thresholds" for d in official))

        measured = self.catalog.list_datasets(tier=DataTier.MEASURED)
        self.assertTrue(any(d.id == "irrigation-dept-gauge-stages" for d in measured))

    def test_metadata_validation(self):
        """Catalog must reject datasets missing mandatory attribution fields."""
        with self.assertRaises(ValueError):
            self.catalog.register(DatasetMetadata(
                id="",
                name="Invalid Empty",
                tier=DataTier.MEASURED,
                source_organization="",
                source_url="",
                license_type="None",
                spatial_coverage="Sri Lanka",
                spatial_resolution="1km",
                temporal_resolution="1h",
                description="Test"
            ))

    def test_fetch_audit_hash(self):
        """Ensure fetch audit updates compute valid SHA-256 hash."""
        sample_payload = b'{"temperature": 27.5, "rainfall": 12.4}'
        meta = self.catalog.update_fetch_audit("open-meteo-weather", sample_payload, 24)

        self.assertIsNotNone(meta.last_fetched_at)
        self.assertIsNotNone(meta.data_hash)
        self.assertEqual(len(meta.data_hash), 64)  # Valid SHA-256 hex string
        self.assertEqual(meta.sample_records_count, 24)

    def test_compute_payload_hash_consistency(self):
        """SHA-256 calculation must be deterministic across identical dictionaries."""
        payload1 = {"station": "KG-RAT", "rain": 45.0}
        payload2 = {"rain": 45.0, "station": "KG-RAT"}  # Key order difference
        hash1 = self.catalog.compute_payload_hash(payload1)
        hash2 = self.catalog.compute_payload_hash(payload2)
        self.assertEqual(hash1, hash2)


if __name__ == "__main__":
    unittest.main()
