"""
Central configuration for AI Disaster Intelligence System.
All settings, paths, and constants in one place.
"""
import os
from pathlib import Path

# ============================================================
# PROJECT PATHS
# ============================================================
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SATELLITE_DATA_DIR = DATA_DIR / "satellite"
POPULATION_DATA_DIR = DATA_DIR / "population"
SOCIAL_MEDIA_DIR = DATA_DIR / "social_media"
INFRASTRUCTURE_DIR = DATA_DIR / "infrastructure"
WEATHER_DIR = DATA_DIR / "weather"
DATASETS_DIR = DATA_DIR / "datasets"
DATABASE_DIR = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_DIR / "disaster.db"
AI_MODELS_DIR = PROJECT_ROOT / "ai_models"
REPORTS_DIR = PROJECT_ROOT / "reports"

# ============================================================
# DATABASE
# ============================================================
SQLITE_DB_PATH = str(DATABASE_PATH)

# ============================================================
# COORDINATE REFERENCE SYSTEM
# ============================================================
DEFAULT_CRS = "EPSG:4326"  # WGS84
INDIA_BOUNDS = {
    "min_lat": 6.0,
    "max_lat": 37.0,
    "min_lon": 68.0,
    "max_lon": 98.0,
}

# ============================================================
# INDIA ADMINISTRATIVE DATA
# ============================================================
INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
    "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
    "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra",
    "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
    "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]

DISASTER_TYPES = [
    "Flood", "Landslide", "Earthquake", "Cyclone", "Forest Fire",
    "Drought", "Tsunami", "Storm Surge", "Cloudburst", "Other",
]

DISASTER_STATUSES = [
    "Active", "Monitoring", "Recovery", "Closed", "Simulated",
]

DATA_COLLECTION_STATUSES = [
    "Not Started", "In Progress", "Partial", "Complete",
]

EMERGENCY_CATEGORIES = [
    "Rescue Required", "Medical Emergency", "Road Blockage",
    "Infrastructure Damage", "Shelter Needed", "Food/Water Needed",
    "Evacuation Required", "Normal", "Irrelevant",
]

PRIORITY_LEVELS = ["Critical", "High", "Medium", "Low"]

DAMAGE_CATEGORIES = ["No Damage", "Minor Damage", "Major Damage", "Destroyed"]

DATA_VERIFICATION_STATUSES = [
    "Official Verified", "Unverified Public Report",
    "AI Generated Prediction", "Historical Dataset",
    "Simulated Demonstration Data", "Manually Imported",
]

# ============================================================
# AI MODEL SETTINGS
# ============================================================
# NLP
NLP_MODEL_PATH = AI_MODELS_DIR / "nlp"
NLP_TFIDF_PATH = NLP_MODEL_PATH / "tfidf_vectorizer.pkl"
NLP_CLASSIFIER_PATH = NLP_MODEL_PATH / "classifier.pkl"
NLP_LABEL_ENCODER_PATH = NLP_MODEL_PATH / "label_encoder.pkl"
NLP_MAX_FEATURES = 10000
NLP_TEST_SIZE = 0.2

# Flood Detection U-Net
FLOOD_MODEL_PATH = AI_MODELS_DIR / "flood_detection"
FLOOD_MODEL_CHECKPOINT = FLOOD_MODEL_PATH / "unet_flood_model.pth"
FLOOD_IMAGE_SIZE = 256
FLOOD_BATCH_SIZE = 8
FLOOD_EPOCHS = 25
FLOOD_LEARNING_RATE = 1e-4

# Damage Assessment
DAMAGE_MODEL_PATH = AI_MODELS_DIR / "damage_assessment"
DAMAGE_MODEL_CHECKPOINT = DAMAGE_MODEL_PATH / "damage_model.pth"
DAMAGE_IMAGE_SIZE = 128
DAMAGE_BATCH_SIZE = 16
DAMAGE_EPOCHS = 20

# Emergency Prediction
EMERGENCY_MODEL_PATH = AI_MODELS_DIR / "emergency_prediction"
EMERGENCY_MODEL_CHECKPOINT = EMERGENCY_MODEL_PATH / "priority_model.pkl"

# ============================================================
# EXTERNAL SERVICES (use env vars for keys)
# ============================================================
NOMINATIM_USER_AGENT = os.getenv("NOMINATIM_USER_AGENT", "disaster_intel_academic_project")
OPENWEATHERMAP_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY", "")
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")
COPERNICUS_CLIENT_ID = os.getenv("COPERNICUS_CLIENT_ID", "")
COPERNICUS_CLIENT_SECRET = os.getenv("COPERNICUS_CLIENT_SECRET", "")
NASA_EARTHDATA_TOKEN = os.getenv("NASA_EARTHDATA_TOKEN", "")

# ============================================================
# SATELLITE SOURCES
# ============================================================
SATELLITE_SOURCES = {
    "sentinel_1": {
        "name": "Sentinel-1 SAR",
        "provider": "Copernicus/ESA",
        "bands": ["VV", "VH"],
        "resolution": "10m",
        "use_case": "Flood mapping under cloud cover",
    },
    "sentinel_2": {
        "name": "Sentinel-2 Optical",
        "provider": "Copernicus/ESA",
        "bands": ["B2", "B3", "B4", "B8", "B11", "B12"],
        "resolution": "10m-60m",
        "use_case": "Land cover, vegetation, water bodies",
    },
    "landsat": {
        "name": "Landsat 8/9",
        "provider": "USGS/NASA",
        "bands": ["B2", "B3", "B4", "B5", "B6", "B7"],
        "resolution": "30m",
        "use_case": "Historical analysis, land cover change",
    },
}

# ============================================================
# LOGGING
# ============================================================
import logging
LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"

def get_logger(name: str) -> logging.Logger:
    """Get a configured logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
        logger.setLevel(LOG_LEVEL)
    return logger
