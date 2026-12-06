"""
Unit tests for ClimateGuard AI Data Catalog and Provenance Tracking.
Verifies planned vs. registered vs. acquired vs. measured vs. verified separation.
"""

from pathlib import Path
import tempfile
import unittest

from backend.src.data.data_catalog import (
    AcquisitionStatus,
    DataCatalog,
    DatasetMetadata,
    DataTier,
    VerificationStatus,
)


class TestDataCatalog(unittest.TestCase):
    """Test suite for DataCatalog provenance, file verification, and anti-misclassification rules."""

    def setUp(self):
        self.catalog = DataCatalog()

    def test_default_registered_datasets_and_hydrosheds(self):
        """Ensure baseline and HydroSHEDS candidate datasets are registered with honest statuses."""
        datasets = self.catalog.list_datasets()
        self.assertGreaterEqual(len(datasets), 8)

        ids = [d.id for d in datasets]
        self.assertIn("open-meteo-weather", ids)
        self.assertIn("copernicus-dem-30m", ids)
        self.assertIn("hydrosheds-hydrorivers-v10", ids)
        self.assertIn("hydrosheds-hydrobasins-l08", ids)
        self.assertIn("nbro-landslide-thresholds", ids)
        self.assertIn("irrigation-dept-gauge-stages", ids)
        self.assertIn("irrigation-dept-gauge-observations", ids)
        self.assertIn("hdx-srilanka-admin-boundaries", ids)

    def test_no_false_measured_or_verified_classification(self):
        """Reference stage thresholds and planned gauges must never masquerade as available measured data."""
        official = self.catalog.list_datasets(tier=DataTier.OFFICIAL_ADVISORY)
        self.assertTrue(any(d.id == "nbro-landslide-thresholds" for d in official))
        self.assertTrue(any(d.id == "irrigation-dept-gauge-stages" for d in official))

        stages = self.catalog.get("irrigation-dept-gauge-stages")
        self.assertIsNotNone(stages)
        self.assertEqual(stages.tier, DataTier.OFFICIAL_ADVISORY)
        self.assertFalse(stages.has_measured_observations)
        self.assertEqual(stages.verification_status, VerificationStatus.REFERENCE_CRITERIA_ONLY.value)

        # Planned gauge observations carry MEASURED tier target but ZERO verified local sensor observations
        gauge_obs = self.catalog.get("irrigation-dept-gauge-observations")
        self.assertIsNotNone(gauge_obs)
        self.assertEqual(gauge_obs.acquisition_status, AcquisitionStatus.PLANNED.value)
        self.assertFalse(gauge_obs.local_files_verified)
        self.assertFalse(gauge_obs.has_measured_observations)
        self.assertEqual(self.catalog.list_available_measured_datasets(), [])

        # HDX cod-ab-lka is planned only, not acquired or verified locally
        cod = self.catalog.get("hdx-srilanka-admin-boundaries")
        self.assertIsNotNone(cod)
        self.assertEqual(cod.acquisition_status, AcquisitionStatus.PLANNED.value)
        self.assertFalse(cod.local_files_verified)
        self.assertEqual(cod.verification_status, VerificationStatus.UNVERIFIED.value)

        # HydroSHEDS layers are explicitly unverified candidates (not official Sri Lankan govt data)
        rivers = self.catalog.get("hydrosheds-hydrorivers-v10")
        watershed = self.catalog.get("hydrosheds-hydrobasins-l08")
        self.assertEqual(rivers.verification_status, VerificationStatus.CANDIDATE_UNVERIFIED.value)
        self.assertEqual(watershed.verification_status, VerificationStatus.CANDIDATE_UNVERIFIED.value)
        self.assertFalse(rivers.is_official_government_data)
        self.assertFalse(watershed.is_official_government_data)

    def test_empty_data_directory_reports_not_acquired(self):
        """An empty data directory must report zero acquired datasets (never claim files exist without disk check)."""
        with tempfile.TemporaryDirectory() as tmp:
            empty_catalog = DataCatalog(data_dir=Path(tmp))
            self.assertEqual(empty_catalog.list_acquired_datasets(), [])
            self.assertEqual(empty_catalog.list_available_measured_datasets(), [])
            self.assertEqual(
                empty_catalog.get("copernicus-dem-30m").acquisition_status,
                AcquisitionStatus.PLANNED.value,
            )

    def test_metadata_validation_and_safe_defaults(self):
        """Catalog must default to UNVERIFIED and reject unverified measured claims or missing attribution."""
        sample = DatasetMetadata(
            id="test-meta",
            name="Test Meta",
            tier=DataTier.REMOTE_ESTIMATE,
            source_organization="Test Org",
            source_url="https://example.org",
            license_type="CC-BY 4.0",
            spatial_coverage="Kalu Ganga",
            spatial_resolution="1km",
            temporal_resolution="1h",
            description="Test",
        )
        self.assertEqual(sample.validation_status, "UNVERIFIED")
        self.assertFalse(sample.local_files_verified)
        self.assertFalse(sample.has_measured_observations)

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

        with self.assertRaises(ValueError):
            self.catalog.register(DatasetMetadata(
                id="fake-measured",
                name="Fake Measured Gauge",
                tier=DataTier.MEASURED,
                source_organization="Test Org",
                source_url="https://example.org",
                license_type="CC0",
                spatial_coverage="Kalu Ganga",
                spatial_resolution="Point",
                temporal_resolution="1h",
                description="Should fail without local_files_verified",
                has_measured_observations=True,
                local_files_verified=False,
                sample_records_count=0,
            ))

    def test_fetch_audit_hash(self):
        """Ensure fetch audit updates compute valid SHA-256 hash."""
        sample_payload = b'{"temperature": 27.5, "rainfall": 12.4}'
        meta = self.catalog.update_fetch_audit("open-meteo-weather", sample_payload, 24)

        self.assertIsNotNone(meta.last_fetched_at)
        self.assertIsNotNone(meta.data_hash)
        self.assertEqual(len(meta.data_hash), 64)  # Valid SHA-256 hex string
        self.assertEqual(meta.sample_records_count, 24)
        self.assertEqual(meta.acquisition_status, AcquisitionStatus.ACQUIRED.value)

    def test_compute_payload_hash_consistency(self):
        """SHA-256 calculation must be deterministic across identical dictionaries."""
        payload1 = {"station": "KG-RAT", "rain": 45.0}
        payload2 = {"rain": 45.0, "station": "KG-RAT"}  # Key order difference
        hash1 = self.catalog.compute_payload_hash(payload1)
        hash2 = self.catalog.compute_payload_hash(payload2)
        self.assertEqual(hash1, hash2)


if __name__ == "__main__":
    unittest.main()
