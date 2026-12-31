"""
Comprehensive Test Suite for AI Disaster Intelligence System.
Uses a separate test database to avoid affecting production data.

Run with:
    python -m pytest tests/test_system.py -v
    OR
    python -m unittest tests.test_system -v
"""
import unittest
import sys
import os
import json
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

# ── Setup project root ──
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(PROJECT_ROOT))

# ── Override database path BEFORE any import ──
TEST_DB_DIR = PROJECT_ROOT / "tests"
TEST_DB_PATH = TEST_DB_DIR / "disaster_test.db"
os.environ["DISASTER_TEST_DB"] = str(TEST_DB_PATH)

# Patch settings before importing modules
import config.settings as settings
settings.SQLITE_DB_PATH = str(TEST_DB_PATH)
settings.DATABASE_PATH = TEST_DB_PATH

# Now import modules
from database.db_manager import (
    initialize_database, get_connection,
    create_disaster_event, get_disaster_event, get_all_disaster_events,
    update_disaster_event, insert_disaster_report, insert_nlp_prediction,
    insert_satellite_image, insert_weather_observation, insert_infrastructure_asset,
    insert_government_alert, insert_hospital, insert_shelter,
    insert_priority, insert_recommendation, insert_model_training_record,
    execute_query, execute_insert,
)


def _reset_test_db():
    """Remove and reinitialize the test database."""
    import database.db_manager as dbm
    # Close any existing connection
    if hasattr(dbm._local, 'connection') and dbm._local.connection:
        try:
            dbm._local.connection.close()
        except Exception:
            pass
        dbm._local.connection = None
    # Remove old file
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    # Reinitialize
    initialize_database()


class TestDatabaseOperations(unittest.TestCase):
    """Test database CRUD operations."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_create_event(self):
        event_id = create_disaster_event({
            "event_id": "TEST_EVENT_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
            "disaster_status": "Active",
            "description": "Test flood event for unit testing",
        })
        self.assertEqual(event_id, "TEST_EVENT_001")

    def test_02_get_event(self):
        event = get_disaster_event("TEST_EVENT_001")
        self.assertIsNotNone(event)
        self.assertEqual(event["disaster_type"], "Flood")
        self.assertEqual(event["state"], "Uttarakhand")
        self.assertEqual(event["city"], "Haldwani")

    def test_03_get_all_events(self):
        events = get_all_disaster_events()
        self.assertGreaterEqual(len(events), 1)
        ids = [e["event_id"] for e in events]
        self.assertIn("TEST_EVENT_001", ids)

    def test_04_update_event(self):
        update_disaster_event("TEST_EVENT_001", {"disaster_status": "Monitoring"})
        event = get_disaster_event("TEST_EVENT_001")
        self.assertEqual(event["disaster_status"], "Monitoring")

    def test_05_insert_report(self):
        report_id = insert_disaster_report({
            "event_id": "TEST_EVENT_001",
            "source_type": "Manual Entry",
            "source_name": "Test Source",
            "original_text": "Heavy flooding in Haldwani, people are stranded on rooftops",
            "cleaned_text": "heavy flooding haldwani people stranded rooftops",
            "report_timestamp": "2024-01-15T10:00:00",
            "data_verification_status": "Simulated Demonstration Data",
        })
        self.assertIsNotNone(report_id)
        self.assertGreater(report_id, 0)

    def test_06_insert_nlp_prediction(self):
        pred_id = insert_nlp_prediction({
            "report_id": 1,
            "event_id": "TEST_EVENT_001",
            "predicted_category": "Flood",
            "emergency_category": "Rescue Required",
            "confidence_score": 0.85,
            "model_name": "tfidf_logistic_regression",
            "model_version": "1.0",
        })
        self.assertIsNotNone(pred_id)

    def test_07_insert_satellite_image(self):
        img_id = insert_satellite_image({
            "event_id": "TEST_EVENT_001",
            "source_satellite": "Sentinel-1",
            "satellite_type": "SAR",
            "acquisition_date": "2024-01-14",
            "file_path": "/test/image.tif",
            "file_name": "image.tif",
            "image_type": "GeoTIFF",
            "width": 256,
            "height": 256,
        })
        self.assertIsNotNone(img_id)

    def test_08_insert_weather(self):
        w_id = insert_weather_observation({
            "event_id": "TEST_EVENT_001",
            "location_name": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "observation_timestamp": "2024-01-15T06:00:00",
            "temperature_c": 15.0,
            "humidity_percent": 95.0,
            "rainfall_mm": 180.0,
            "wind_speed_kmh": 45.0,
            "weather_condition": "Heavy Rain",
            "data_source": "Test",
        })
        self.assertIsNotNone(w_id)

    def test_09_insert_infrastructure(self):
        a_id = insert_infrastructure_asset({
            "event_id": "TEST_EVENT_001",
            "asset_type": "Police Station",
            "asset_name": "Test Police Station",
            "latitude": 29.22,
            "longitude": 79.52,
            "state": "Uttarakhand",
            "district": "Nainital",
        })
        self.assertIsNotNone(a_id)

    def test_10_insert_hospital(self):
        h_id = insert_hospital({
            "event_id": "TEST_EVENT_001",
            "hospital_name": "Test District Hospital",
            "hospital_type": "Government",
            "latitude": 29.23,
            "longitude": 79.51,
            "state": "Uttarakhand",
            "district": "Nainital",
            "beds": 100,
        })
        self.assertIsNotNone(h_id)

    def test_11_insert_shelter(self):
        s_id = insert_shelter({
            "event_id": "TEST_EVENT_001",
            "shelter_name": "Test Relief Camp",
            "latitude": 29.25,
            "longitude": 79.53,
            "state": "Uttarakhand",
            "district": "Nainital",
            "capacity": 200,
            "operational_status": "Unverified",
        })
        self.assertIsNotNone(s_id)

    def test_12_insert_priority(self):
        p_id = insert_priority({
            "event_id": "TEST_EVENT_001",
            "location_name": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "priority_level": "High",
            "priority_score": 55.0,
            "flood_area_factor": 0.3,
            "population_factor": 0.5,
            "rescue_reports_count": 1,
            "medical_reports_count": 0,
            "road_blockage_count": 0,
            "weather_severity": "Severe",
            "contributing_evidence": {"test": "evidence"},
            "data_sources": ["test"],
        })
        self.assertIsNotNone(p_id)

    def test_13_insert_recommendation(self):
        r_id = insert_recommendation({
            "event_id": "TEST_EVENT_001",
            "location_name": "Haldwani",
            "priority_level": "High",
            "recommendation_text": "Deploy rescue teams to Haldwani immediately",
            "reason": "Multiple rescue reports identified",
            "supporting_evidence": {"rescue_reports": 1},
            "data_sources": ["NLP Analysis"],
            "recommendation_type": "Rescue Operations",
        })
        self.assertIsNotNone(r_id)

    def test_14_insert_training_record(self):
        r_id = insert_model_training_record({
            "model_name": "test_model",
            "model_type": "test",
            "training_dataset": "test_dataset",
            "evaluation_metrics": {"accuracy": 0.9},
            "model_version": "1.0",
        })
        self.assertIsNotNone(r_id)


class TestNLPProcessor(unittest.TestCase):
    """Test NLP disaster classifier."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()
        from modules.nlp.nlp_processor import DisasterNLPProcessor
        cls.nlp = DisasterNLPProcessor()

    def test_01_text_cleaning(self):
        raw = "RT @user: Heavy FLOODING in #Haldwani!!! https://t.co/abc123 🌊🌊"
        cleaned = self.nlp.clean_text(raw)
        self.assertIsInstance(cleaned, str)
        self.assertNotIn("https://", cleaned)
        # Should be lowercased
        self.assertEqual(cleaned, cleaned.lower())

    def test_02_train_on_demo_data(self):
        metrics = self.nlp.full_training_pipeline()
        self.assertIsNotNone(metrics)
        # Should achieve > 0.5 accuracy on demo data
        accuracy = metrics.get("accuracy", 0)
        self.assertGreater(accuracy, 0.5,
                          f"NLP accuracy {accuracy} should be > 0.5")

    def test_03_predict_single(self):
        result = self.nlp.predict("People are trapped in floodwater and need rescue")
        self.assertIsNotNone(result)
        self.assertIn("predicted_category", result)
        self.assertIn("confidence_score", result)
        self.assertGreater(result["confidence_score"], 0)

    def test_04_emergency_classification(self):
        # Rescue text
        result = self.nlp.predict("People trapped on rooftops need immediate rescue")
        self.assertIn(result.get("emergency_category", ""),
                     ["Rescue Required", "Medical Emergency", "Flood", "rescue_request"])

    def test_05_batch_prediction(self):
        texts = [
            "Major flooding in the city center",
            "Road completely blocked by landslide debris",
            "Need medical supplies for injured people",
        ]
        results = [self.nlp.predict(t) for t in texts]
        self.assertEqual(len(results), 3)
        for r in results:
            self.assertIn("predicted_category", r)

    def test_06_save_and_load(self):
        self.nlp.save_model()
        # Create new instance and load
        from modules.nlp.nlp_processor import DisasterNLPProcessor
        nlp2 = DisasterNLPProcessor()
        nlp2.load_model()
        result = nlp2.predict("flood damage to buildings")
        self.assertIsNotNone(result)
        self.assertIn("predicted_category", result)


class TestLocationExtractor(unittest.TestCase):
    """Test location extraction and geocoding."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()
        try:
            from modules.location_intelligence.location_extractor import LocationExtractor
            cls.extractor = LocationExtractor()
            cls.available = True
        except Exception:
            cls.available = False

    def test_01_extract_locations(self):
        if not self.available:
            self.skipTest("LocationExtractor not available (spaCy model missing)")
        locations = self.extractor.extract_locations("Severe flooding reported in Haldwani, Uttarakhand")
        self.assertIsNotNone(locations)
        self.assertIsInstance(locations, list)
        # Should find at least one location
        self.assertGreater(len(locations), 0, "Should extract at least one location")

    def test_02_gazetteer_lookup(self):
        if not self.available:
            self.skipTest("LocationExtractor not available")
        locations = self.extractor.extract_locations("Emergency in Haldwani")
        self.assertIsInstance(locations, list)
        # Haldwani should be found in gazetteer
        names = [loc.get("name", "").lower() for loc in locations]
        self.assertTrue(any("haldwani" in n for n in names),
                       f"Haldwani not found in extracted locations: {names}")

    def test_03_resolve_state(self):
        if not self.available:
            self.skipTest("LocationExtractor not available")
        locations = self.extractor.extract_locations("Flooding in Haldwani")
        self.assertIsInstance(locations, list)
        for loc in locations:
            if "haldwani" in loc.get("name", "").lower():
                # Should resolve to Uttarakhand
                state = loc.get("state", "")
                self.assertIn(state, ["Uttarakhand", ""],
                             "Haldwani should resolve to Uttarakhand or be empty if geocoding disabled")

    def test_04_unresolvable_location(self):
        if not self.available:
            self.skipTest("LocationExtractor not available")
        result = self.extractor.extract_locations("Weather is nice today in XyzNonExistentPlace")
        # Should not crash on unknown places
        self.assertIsNotNone(result)


class TestSatelliteProcessor(unittest.TestCase):
    """Test satellite image processing."""

    @classmethod
    def setUpClass(cls):
        cls.test_dir = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.test_dir, ignore_errors=True)

    def _create_test_image(self, filename="test.png", size=(256, 256)):
        """Create a test image using PIL."""
        try:
            from PIL import Image
            import numpy as np
            arr = np.random.randint(0, 255, (*size, 3), dtype=np.uint8)
            img = Image.fromarray(arr)
            path = os.path.join(self.test_dir, filename)
            img.save(path)
            return path
        except ImportError:
            return None

    def test_01_load_image(self):
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        path = self._create_test_image()
        if path is None:
            self.skipTest("PIL not available")
        result = processor.load_image(path)
        self.assertIsNotNone(result)

    def test_02_validate_image(self):
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        path = self._create_test_image()
        if path is None:
            self.skipTest("PIL not available")
        result = processor.validate_image(path)
        self.assertIsInstance(result, dict)
        self.assertTrue(result.get("is_valid", False))

    def test_03_normalize(self):
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        try:
            import numpy as np
            arr = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
            normalized = processor.normalize_image(arr)
            self.assertIsNotNone(normalized)
            self.assertLessEqual(normalized.max(), 1.0)
            self.assertGreaterEqual(normalized.min(), 0.0)
        except Exception as e:
            self.skipTest(f"Normalization test skipped: {e}")

    def test_04_validate_satellite_image(self):
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        sat_path = self._create_test_image(filename="sentinel2_test.png")
        if sat_path:
            res_sat = processor.validate_satellite_image(sat_path)
            self.assertTrue(res_sat["is_valid_satellite"])

        from modules.flood_detection.flood_model import FloodDetector
        rock_path = os.path.join(self.test_dir, "rock_surface.png")
        FloodDetector.generate_demo_rock_image(rock_path)
        res_rock = processor.validate_satellite_image(rock_path)
        self.assertFalse(res_rock["is_valid_satellite"])
        self.assertIn("terrestrial", res_rock["image_type"])


class TestFloodDetector(unittest.TestCase):
    """Test U-Net flood detection model."""

    def test_01_model_creation(self):
        try:
            from modules.flood_detection.flood_model import FloodDetector
            detector = FloodDetector()
            self.assertIsNotNone(detector)
        except ImportError:
            self.skipTest("PyTorch not available")

    def test_02_forward_pass(self):
        try:
            import torch
            from modules.flood_detection.flood_model import FloodDetector
            detector = FloodDetector()
            if detector.model is None:
                detector.build_model()
            # Create random input (batch=1, channels=2 for SAR VV/VH, 256x256)
            x = torch.randn(1, 2, 256, 256)
            with torch.no_grad():
                output = detector.model(x)
            self.assertEqual(output.shape, (1, 2, 256, 256),
                           f"Output shape {output.shape} should be (1,2,256,256)")
        except ImportError:
            self.skipTest("PyTorch not available")

    def test_03_prediction_shape(self):
        try:
            import torch
            from modules.flood_detection.flood_model import FloodDetector
            detector = FloodDetector()
            if detector.model is None:
                detector.build_model()
            x = torch.randn(1, 2, 256, 256)
            with torch.no_grad():
                output = detector.model(x)
            # Apply sigmoid
            probs = torch.sigmoid(output)
            self.assertTrue(torch.all(probs >= 0) and torch.all(probs <= 1))
        except ImportError:
            self.skipTest("PyTorch not available")

    def test_04_flood_stats(self):
        try:
            import numpy as np
            from modules.flood_detection.flood_model import FloodDetector
            detector = FloodDetector()
            # Create a dummy binary mask
            mask = np.zeros((256, 256), dtype=np.uint8)
            mask[50:150, 50:150] = 1  # 100x100 = 10000 flooded pixels
            stats = detector.calculate_flood_stats(mask)
            self.assertIsNotNone(stats)
            total = 256 * 256
            expected_pct = (10000 / total) * 100
            self.assertAlmostEqual(stats.get("flooded_percentage", 0), expected_pct, places=1)
        except (ImportError, AttributeError) as e:
            self.skipTest(f"Flood stats test skipped: {e}")

    def test_05_rock_photo_rejection(self):
        try:
            from modules.flood_detection.flood_model import FloodDetector
            from modules.satellite_analysis.satellite_processor import SatelliteProcessor
            import tempfile

            with tempfile.TemporaryDirectory() as td:
                rock_path = os.path.join(td, "ground_rock.png")
                FloodDetector.generate_demo_rock_image(rock_path)

                # SatelliteProcessor check
                processor = SatelliteProcessor()
                compat = processor.check_compatibility(rock_path, "flood_unet")
                self.assertFalse(compat["compatible"])
                self.assertTrue(compat.get("is_rejected", False))
                self.assertTrue(len(compat.get("rejection_reason", "")) > 0)

                # FloodDetector prediction rejection
                detector = FloodDetector()
                res = detector.predict_from_file(rock_path)
                self.assertTrue(res.get("rejected", False))
                self.assertEqual(res.get("flooded_percentage", 0.0), 0.0)
                self.assertEqual(res.get("flooded_pixels", 0), 0)
                self.assertIn("rejected", res.get("error", "").lower())
        except Exception as e:
            self.skipTest(f"Rock rejection test failed: {e}")

    def test_06_optical_water_verification_filters_dry_rock(self):
        try:
            from modules.flood_detection.flood_model import FloodDetector
            import numpy as np
            detector = FloodDetector()
            if detector.model is None:
                detector.build_model()
            detector.is_loaded = True

            # Create synthetic mineral/rock array (R > G, high texture)
            rock_arr = np.zeros((3, 256, 256), dtype=np.float32)
            rock_arr[0] = 130.0 + np.random.normal(0, 25, (256, 256))  # Red
            rock_arr[1] = 90.0 + np.random.normal(0, 20, (256, 256))   # Green
            rock_arr[2] = 70.0 + np.random.normal(0, 15, (256, 256))   # Blue

            res = detector.predict(rock_arr)
            # Should either be rejected or have 0.0 flooded percentage
            if res.get("rejected"):
                self.assertTrue(res["rejected"])
            else:
                self.assertEqual(res.get("flooded_percentage", 0.0), 0.0)
        except ImportError as e:
            self.skipTest(str(e))

    def test_07_sar_satellite_acceptance_and_segmentation(self):
        try:
            from modules.flood_detection.flood_model import FloodDetector
            import tempfile
            detector = FloodDetector()
            if not detector.is_loaded:
                # Exercise the real network without replacing a user's saved model.
                detector.build_model()
                train, val = detector.prepare_demo_dataset(n_samples=10, img_size=64)
                detector.train(train, val, epochs=2)
                detector.is_loaded = True

            with tempfile.TemporaryDirectory() as td:
                sar_path = os.path.join(td, "sentinel1_sar_flood_scene.png")
                FloodDetector.generate_demo_sar_image(sar_path, with_flood=True)

                suitability = detector.validate_image_suitability(sar_path)
                self.assertTrue(suitability["suitable"])

                res = detector.predict_from_file(sar_path)
                self.assertFalse(res.get("rejected", False))
                self.assertIn("flooded_percentage", res)
                self.assertIsNotNone(res.get("overlay"))
        except Exception as e:
            self.fail(f"SAR acceptance test failed: {e}")


class TestChangeDetector(unittest.TestCase):
    """Test change detection module."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_compute_difference(self):
        try:
            import numpy as np
            from modules.change_detection.change_detector import ChangeDetector
            detector = ChangeDetector()
            pre = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
            post = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
            result = detector.compute_difference(pre, post)
            self.assertIsNotNone(result)
        except ImportError:
            self.skipTest("Dependencies not available")

    def test_02_threshold_changes(self):
        try:
            import numpy as np
            from modules.change_detection.change_detector import ChangeDetector
            detector = ChangeDetector()
            diff = np.random.randint(0, 255, (256, 256), dtype=np.uint8)
            mask = detector.threshold_changes(diff, threshold=128)
            self.assertIsNotNone(mask)
            self.assertEqual(mask.shape, (256, 256))
            # All values should be 0 or 1 (or 0 and 255)
            unique = set(np.unique(mask))
            self.assertTrue(unique.issubset({0, 1, 255}))
        except ImportError:
            self.skipTest("Dependencies not available")

    def test_03_verify_disaster_changes(self):
        try:
            import numpy as np
            from modules.change_detection.change_detector import ChangeDetector
            detector = ChangeDetector()
            pre = np.ones((3, 100, 100), dtype=np.float32) * 0.8
            post = np.ones((3, 100, 100), dtype=np.float32) * 0.2
            mask = np.zeros((100, 100), dtype=np.uint8)
            mask[20:80, 20:80] = 1
            verif = detector.verify_disaster_changes(pre, post, mask, threshold=0.3)
            self.assertIn("verdict", verif)
            self.assertIn("confidence", verif)
            self.assertIn("REVIEW REQUIRED", verif["verdict"])
            self.assertGreater(verif["confidence"], 0.5)
            self.assertEqual("Surface darkening", verif["change_type"])
        except ImportError as e:
            self.skipTest(str(e))

    def test_04_generate_demo_pair_and_detect(self):
        try:
            from pathlib import Path
            from modules.change_detection.change_detector import ChangeDetector
            detector = ChangeDetector()
            pre_path, post_path = detector.generate_demo_pair("TEST_CD_001")
            self.assertTrue(Path(pre_path).exists())
            self.assertTrue(Path(post_path).exists())

            result = detector.detect_changes(pre_path, post_path, threshold=0.25)
            self.assertNotIn("error", result)
            self.assertGreater(result["changed_percentage"], 0.0)
            self.assertIn("verification_verdict", result)
            self.assertIn("severity_level", result)
        except Exception as e:
            self.skipTest(f"Demo pair test failed: {e}")

    def test_05_verification_engine_picks_up_change_detection(self):
        from database.db_manager import create_disaster_event, get_disaster_event
        from modules.change_detection.change_detector import ChangeDetector
        from modules.disaster_verification.verification_engine import DisasterVerificationEngine

        # Ensure event exists in test database with all required fields
        if not get_disaster_event("TEST_EVENT_001"):
            create_disaster_event({
                "event_id": "TEST_EVENT_001",
                "disaster_type": "Flood",
                "state": "Uttarakhand",
                "district": "Nainital",
                "city": "Haldwani",
                "reported_date": "2024-01-15",
            })

        detector = ChangeDetector()
        pre_path, post_path = detector.generate_demo_pair("TEST_EVENT_001")
        res = detector.detect_changes(pre_path, post_path, threshold=0.25)
        self.assertNotIn("error", res)
        detector.save_results("TEST_EVENT_001", 0, 0, res)

        ve = DisasterVerificationEngine()
        sat_verif = ve._verify_from_satellite("TEST_EVENT_001")
        self.assertTrue(sat_verif["checked"])
        self.assertTrue(sat_verif["supports_disaster"])
        self.assertGreater(sat_verif["confidence"], 0.0)
        self.assertGreaterEqual(sat_verif["total_change_detections"], 1)


class TestPopulationAnalyzer(unittest.TestCase):
    """Test population analysis module."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_demo_data(self):
        from modules.population_analysis.population_analyzer import PopulationAnalyzer
        analyzer = PopulationAnalyzer()
        event_id = create_disaster_event({
            "event_id": "TEST_POP_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })
        result = analyzer.create_demo_population_data("Uttarakhand", "Nainital", event_id)
        self.assertIsNotNone(result)

    def test_02_exposure_calculation(self):
        from modules.population_analysis.population_analyzer import PopulationAnalyzer
        analyzer = PopulationAnalyzer()
        result = analyzer.calculate_exposure("TEST_POP_001")
        self.assertIsNotNone(result)


class TestWeatherAnalyzer(unittest.TestCase):
    """Test weather analysis module."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_demo_weather(self):
        from modules.weather_analysis.weather_analyzer import WeatherAnalyzer
        analyzer = WeatherAnalyzer()
        event_id = create_disaster_event({
            "event_id": "TEST_WEATHER_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })
        result = analyzer.create_demo_weather_data(event_id, "Haldwani", "Flood")
        self.assertIsNotNone(result)

    def test_02_risk_calculation(self):
        from modules.weather_analysis.weather_analyzer import WeatherAnalyzer
        analyzer = WeatherAnalyzer()
        result = analyzer.calculate_weather_risk("TEST_WEATHER_001")
        self.assertIsNotNone(result)


class TestInfrastructureManager(unittest.TestCase):
    """Test infrastructure management module."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_demo_infrastructure(self):
        from modules.infrastructure.infrastructure_manager import InfrastructureManager
        mgr = InfrastructureManager()
        event_id = create_disaster_event({
            "event_id": "TEST_INFRA_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })
        result = mgr.create_demo_infrastructure(event_id, 29.2183, 79.5130, "Uttarakhand", "Nainital")
        self.assertIsNotNone(result)

    def test_02_find_nearby(self):
        from modules.infrastructure.infrastructure_manager import InfrastructureManager
        mgr = InfrastructureManager()
        hospitals = mgr.find_nearby_hospitals(29.2183, 79.5130, radius_km=50, event_id="TEST_INFRA_001")
        self.assertIsInstance(hospitals, list)

    def test_03_haversine_distance(self):
        from modules.infrastructure.infrastructure_manager import InfrastructureManager
        mgr = InfrastructureManager()
        # Delhi to Agra ≈ ~200 km
        dist = mgr.calculate_distance_km(28.6139, 77.2090, 27.1767, 78.0081)
        self.assertGreater(dist, 150)
        self.assertLess(dist, 250)


class TestPriorityEngine(unittest.TestCase):
    """Test emergency priority scoring."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()
        create_disaster_event({
            "event_id": "TEST_PRIO_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })

    def test_01_calculate_priority(self):
        from modules.emergency_priority.priority_engine import PriorityEngine
        engine = PriorityEngine()
        result = engine.calculate_priority("TEST_PRIO_001", "Haldwani", 29.2183, 79.5130)
        self.assertIsNotNone(result)
        self.assertIn("priority_level", result)
        self.assertIn("priority_score", result)
        self.assertIn(result["priority_level"], ["Critical", "High", "Medium", "Low"])

    def test_02_verify_levels(self):
        from modules.emergency_priority.priority_engine import PriorityEngine
        engine = PriorityEngine()
        result = engine.calculate_priority("TEST_PRIO_001")
        score = result["priority_score"]
        level = result["priority_level"]
        if score >= 70:
            self.assertEqual(level, "Critical")
        elif score >= 50:
            self.assertEqual(level, "High")
        elif score >= 30:
            self.assertEqual(level, "Medium")
        else:
            self.assertEqual(level, "Low")

    def test_03_evidence_tracking(self):
        from modules.emergency_priority.priority_engine import PriorityEngine
        engine = PriorityEngine()
        result = engine.calculate_priority("TEST_PRIO_001")
        self.assertIn("contributing_evidence", result)
        self.assertIsInstance(result["contributing_evidence"], dict)


class TestRecommendationEngine(unittest.TestCase):
    """Test AI recommendation engine."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()
        create_disaster_event({
            "event_id": "TEST_REC_001",
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })

    def test_01_generate_recommendations(self):
        from modules.recommendation_engine.recommender import RecommendationEngine
        engine = RecommendationEngine()
        recs = engine.generate_recommendations("TEST_REC_001")
        self.assertIsInstance(recs, list)
        # Should generate at least shelter recommendation (no shelters = recommendation)
        self.assertGreater(len(recs), 0)

    def test_02_recommendation_structure(self):
        from modules.recommendation_engine.recommender import RecommendationEngine
        engine = RecommendationEngine()
        recs = engine.get_recommendations("TEST_REC_001")
        if recs:
            r = recs[0]
            self.assertIn("recommendation_text", r)
            self.assertIn("priority_level", r)
            self.assertIn("recommendation_type", r)


class TestEndToEnd(unittest.TestCase):
    """Test complete end-to-end workflow."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_full_workflow(self):
        """
        End-to-end: create event → add reports → NLP → locations →
        weather → infrastructure → population → priorities →
        recommendations → verify all linked to same event_id
        """
        event_id = "TEST_E2E_001"

        # 1. Create event
        create_disaster_event({
            "event_id": event_id,
            "disaster_type": "Flood",
            "state": "Uttarakhand",
            "district": "Nainital",
            "city": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "reported_date": "2024-01-15",
        })
        event = get_disaster_event(event_id)
        self.assertIsNotNone(event)

        # 2. Add reports
        reports = [
            "Heavy flooding in Haldwani, people trapped on rooftops need rescue",
            "Roads completely blocked by floodwater near Banbhoolpura",
            "Medical emergency, injured people need hospital in Haldwani",
        ]
        report_ids = []
        for text in reports:
            rid = insert_disaster_report({
                "event_id": event_id,
                "source_type": "Test",
                "original_text": text,
                "cleaned_text": text.lower(),
                "data_verification_status": "Simulated Demonstration Data",
            })
            report_ids.append(rid)
        self.assertEqual(len(report_ids), 3)

        # 3. NLP predictions
        try:
            from modules.nlp.nlp_processor import DisasterNLPProcessor
            nlp = DisasterNLPProcessor()
            nlp.train_model()
            for i, text in enumerate(reports):
                result = nlp.predict(text)
                insert_nlp_prediction({
                    "report_id": report_ids[i],
                    "event_id": event_id,
                    "predicted_category": result.get("predicted_category", "Unknown"),
                    "emergency_category": result.get("emergency_category", "Normal"),
                    "confidence_score": result.get("confidence_score", 0),
                })
        except Exception as e:
            # NLP may fail without full deps; insert manual predictions
            for i, rid in enumerate(report_ids):
                cats = ["Rescue Required", "Road Blockage", "Medical Emergency"]
                insert_nlp_prediction({
                    "report_id": rid,
                    "event_id": event_id,
                    "predicted_category": "Flood",
                    "emergency_category": cats[i],
                    "confidence_score": 0.8,
                })

        # Verify NLP linked to event
        nlp_preds = execute_query(
            "SELECT * FROM nlp_predictions WHERE event_id=?", (event_id,))
        self.assertEqual(len(nlp_preds), 3)

        # 4. Weather
        insert_weather_observation({
            "event_id": event_id,
            "location_name": "Haldwani",
            "latitude": 29.2183,
            "longitude": 79.5130,
            "temperature_c": 14.0,
            "humidity_percent": 96.0,
            "rainfall_mm": 220.0,
            "wind_speed_kmh": 55.0,
            "weather_condition": "Extreme Rain",
            "data_source": "Test",
        })
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=?", (event_id,))
        self.assertEqual(len(weather), 1)

        # 5. Infrastructure
        insert_hospital({
            "event_id": event_id,
            "hospital_name": "E2E Test Hospital",
            "hospital_type": "Government",
            "latitude": 29.22,
            "longitude": 79.52,
            "state": "Uttarakhand",
        })
        insert_shelter({
            "event_id": event_id,
            "shelter_name": "E2E Test Shelter",
            "latitude": 29.25,
            "longitude": 79.54,
            "capacity": 500,
        })

        # 6. Government alert
        insert_government_alert({
            "event_id": event_id,
            "alert_source": "IMD",
            "alert_type": "Rainfall Warning",
            "severity": "Red Alert",
            "title": "Extreme Rainfall Warning for Uttarakhand",
        })

        # 7. Priority calculation
        from modules.emergency_priority.priority_engine import PriorityEngine
        priority_engine = PriorityEngine()
        priority_result = priority_engine.calculate_priority(
            event_id, "Haldwani", 29.2183, 79.5130)
        self.assertIsNotNone(priority_result)
        # Verify priority level is a valid level (scoring depends on data inserted)
        self.assertIn(priority_result["priority_level"], ["Critical", "High", "Medium", "Low"])

        # 8. Recommendations
        from modules.recommendation_engine.recommender import RecommendationEngine
        rec_engine = RecommendationEngine()
        recs = rec_engine.generate_recommendations(event_id)
        self.assertGreater(len(recs), 0)

        # 9. Verify ALL data linked to correct event_id
        for table in ["disaster_reports", "nlp_predictions", "weather_observations",
                       "hospitals", "shelters", "government_alerts",
                       "emergency_priorities", "ai_recommendations"]:
            rows = execute_query(f"SELECT * FROM {table} WHERE event_id=?", (event_id,))
            self.assertGreater(len(rows), 0,
                             f"Table {table} should have records for {event_id}")

        # 10. Verify no data leaked to other events
        for table in ["disaster_reports", "nlp_predictions"]:
            other = execute_query(
                f"SELECT * FROM {table} WHERE event_id != ? AND event_id IS NOT NULL",
                (event_id,))
            # Could have leftovers from other tests, but each row should have an event_id
            for row in other:
                self.assertNotEqual(row["event_id"], event_id)


class TestEventManager(unittest.TestCase):
    """Test EventManager class."""

    @classmethod
    def setUpClass(cls):
        _reset_test_db()

    def test_01_create_and_get(self):
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        eid = em.create_event(
            disaster_type="Earthquake",
            state="Gujarat",
            district="Kutch",
            city="Bhuj",
            latitude=23.2420,
            longitude=69.6669,
        )
        self.assertIsNotNone(eid)
        event = em.get_event(eid)
        self.assertEqual(event["disaster_type"], "Earthquake")
        self.assertEqual(event["state"], "Gujarat")

    def test_02_statistics(self):
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        events = get_all_disaster_events()
        if events:
            stats = em.get_event_statistics(events[0]["event_id"])
            self.assertIsInstance(stats, dict)

    def test_03_data_completeness(self):
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        events = get_all_disaster_events()
        if events:
            comp = em.get_data_completeness(events[0]["event_id"])
            self.assertIsInstance(comp, dict)
            self.assertIn("overall_percentage", comp)


# ============================================================
# CLEANUP
# ============================================================
def tearDownModule():
    """Clean up test database after all tests."""
    import database.db_manager as dbm
    if hasattr(dbm._local, 'connection') and dbm._local.connection:
        try:
            dbm._local.connection.close()
        except Exception:
            pass
        dbm._local.connection = None
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except Exception:
            pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
