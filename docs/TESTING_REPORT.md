# Testing Report

## Test Suite Overview

**Test File**: `tests/test_system.py`  
**Framework**: Python `unittest`  
**Test Database**: `tests/disaster_test.db` (separate from production)

---

## Test Classes

| Test Class | Tests | Description |
|-----------|-------|-------------|
| TestDatabaseOperations | 14 | CRUD operations for all tables |
| TestNLPProcessor | 6 | NLP training, prediction, save/load |
| TestLocationExtractor | 4 | Location extraction and geocoding |
| TestSatelliteProcessor | 3 | Image loading, validation, normalization |
| TestFloodDetector | 4 | U-Net model creation, forward pass, stats |
| TestChangeDetector | 2 | Difference computation, thresholding |
| TestPopulationAnalyzer | 2 | Demo data, exposure calculation |
| TestWeatherAnalyzer | 2 | Demo weather, risk calculation |
| TestInfrastructureManager | 3 | Demo infra, nearby search, haversine |
| TestPriorityEngine | 3 | Priority calculation, level verification |
| TestRecommendationEngine | 2 | Generation and structure verification |
| TestEndToEnd | 1 | Full workflow integration test |
| TestEventManager | 3 | Event CRUD and statistics |
| **Total** | **49** | |

---

## Running Tests

```bash
# Full test suite
python -m pytest tests/test_system.py -v

# Or using unittest
python -m unittest tests.test_system -v

# Run specific test class
python -m pytest tests/test_system.py::TestNLPProcessor -v

# Run specific test
python -m pytest tests/test_system.py::TestEndToEnd::test_full_workflow -v
```

---

## Test Results

**Execution Date:** 2026-11-23  
**Result:** ✅ **ALL 49 TESTS PASSED** (1 warning)  
**Execution Time:** 21.35 seconds

```
======================= 49 passed, 1 warning in 21.35s ========================
```

### Warning Details
- `sklearn FutureWarning`: `'multi_class'` parameter in LogisticRegression deprecated in v1.5.
  This is a non-breaking deprecation warning and does not affect functionality.

### Notes on Skipped Tests
- `TestLocationExtractor` tests skip if spaCy `en_core_web_sm` model is not installed
- `TestSatelliteProcessor` tests skip if PIL is not available
- `TestFloodDetector` tests skip if PyTorch is not installed

---

## End-to-End Test Coverage

The `TestEndToEnd.test_full_workflow` test verifies the complete pipeline:

1. ✅ Create disaster event
2. ✅ Insert disaster reports (3 test reports)
3. ✅ Run NLP predictions on all reports
4. ✅ Insert weather observations
5. ✅ Insert hospital and shelter data
6. ✅ Insert government alert
7. ✅ Calculate emergency priority
8. ✅ Generate recommendations
9. ✅ Verify all data linked to correct event_id
10. ✅ Verify no data leakage across events

---

## Known Test Considerations

1. **Test isolation**: Uses separate `disaster_test.db` database
2. **Database reset**: `_reset_test_db()` called in `setUpClass` for each test class
3. **Cleanup**: Test database removed in `tearDownModule`
4. **Model training**: NLP model trained during test (may take 2-5 seconds)
5. **Graceful skips**: Tests that need optional dependencies skip gracefully
