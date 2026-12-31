"""
Central Database Manager for AI Disaster Intelligence System.
SQLite database with all tables for the integrated disaster platform.
Thread-safe connections with connection pooling for Streamlit.
"""
import sqlite3
import threading
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config.settings import SQLITE_DB_PATH, get_logger

logger = get_logger(__name__)

_local = threading.local()


def get_connection() -> sqlite3.Connection:
    """Get a thread-local SQLite connection."""
    if not hasattr(_local, "connection") or _local.connection is None:
        _local.connection = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
        _local.connection.row_factory = sqlite3.Row
        _local.connection.execute("PRAGMA journal_mode=WAL")
        _local.connection.execute("PRAGMA foreign_keys=ON")
    return _local.connection


def execute_query(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Execute a SELECT query and return list of dicts."""
    conn = get_connection()
    try:
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        logger.error(f"Query error: {e}\nQuery: {query}\nParams: {params}")
        raise


def execute_insert(query: str, params: tuple = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE and return lastrowid."""
    conn = get_connection()
    try:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid
    except Exception as e:
        conn.rollback()
        logger.error(f"Insert error: {e}\nQuery: {query}")
        raise


def execute_many(query: str, params_list: List[tuple]) -> int:
    """Execute many INSERT/UPDATE statements."""
    conn = get_connection()
    try:
        cursor = conn.executemany(query, params_list)
        conn.commit()
        return cursor.rowcount
    except Exception as e:
        conn.rollback()
        logger.error(f"ExecuteMany error: {e}")
        raise


# ============================================================
# DATABASE SCHEMA CREATION
# ============================================================

SCHEMA_SQL = """
-- ============================================================
-- DISASTER EVENTS
-- ============================================================
CREATE TABLE IF NOT EXISTS disaster_events (
    event_id TEXT PRIMARY KEY,
    disaster_type TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT,
    city TEXT,
    latitude REAL,
    longitude REAL,
    boundary_geojson TEXT,
    disaster_start_date TEXT,
    reported_date TEXT NOT NULL,
    disaster_status TEXT DEFAULT 'Active',
    data_collection_status TEXT DEFAULT 'Not Started',
    description TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ============================================================
CREATE TABLE IF NOT EXISTS supplies (id INTEGER PRIMARY KEY, event_id TEXT REFERENCES disaster_events(event_id) ON DELETE CASCADE, item TEXT NOT NULL, team TEXT NOT NULL, delta INTEGER NOT NULL, created_utc TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS response_tasks (
        id INTEGER PRIMARY KEY, event_id TEXT NOT NULL
        REFERENCES disaster_events(event_id) ON DELETE CASCADE,
        title TEXT NOT NULL, owner TEXT NOT NULL,
        priority TEXT NOT NULL, due TEXT NOT NULL, status TEXT NOT NULL
    );
CREATE TABLE IF NOT EXISTS field_reviews (
    id INTEGER PRIMARY KEY, event_id TEXT NOT NULL REFERENCES disaster_events(event_id) ON DELETE CASCADE,
    created TEXT DEFAULT CURRENT_TIMESTAMP, scene_a TEXT NOT NULL, scene_b TEXT NOT NULL,
    latitude REAL, longitude REAL, clear_pct REAL, persistent_ha REAL, possible_ha REAL,
    note TEXT NOT NULL, bundle BLOB NOT NULL,
    UNIQUE(event_id,scene_a,scene_b,latitude,longitude)
);
-- DATA SOURCES
-- ============================================================
CREATE TABLE IF NOT EXISTS data_sources (
    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    access_method TEXT,
    base_url TEXT,
    last_successful_update TEXT,
    data_timestamp TEXT,
    data_status TEXT DEFAULT 'Unknown',
    requires_credentials INTEGER DEFAULT 0,
    verification_status TEXT DEFAULT 'Unverified',
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ============================================================
-- GEOGRAPHICAL LOCATIONS
-- ============================================================
CREATE TABLE IF NOT EXISTS geographical_locations (
    location_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    location_name TEXT NOT NULL,
    state TEXT,
    district TEXT,
    city TEXT,
    village TEXT,
    latitude REAL,
    longitude REAL,
    location_type TEXT,
    geocoding_status TEXT DEFAULT 'Unresolved',
    geocoding_source TEXT,
    confidence_score REAL,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- SATELLITE IMAGES
-- ============================================================
CREATE TABLE IF NOT EXISTS satellite_images (
    image_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    source_satellite TEXT,
    satellite_type TEXT,
    acquisition_date TEXT,
    file_path TEXT,
    file_name TEXT,
    image_type TEXT,
    bands TEXT,
    resolution TEXT,
    crs TEXT,
    bounds_geojson TEXT,
    width INTEGER,
    height INTEGER,
    metadata_json TEXT,
    upload_date TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'Unverified',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- SATELLITE ANALYSIS RESULTS
-- ============================================================
CREATE TABLE IF NOT EXISTS satellite_analysis_results (
    analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    image_id INTEGER,
    analysis_type TEXT NOT NULL,
    model_name TEXT,
    model_version TEXT,
    result_mask_path TEXT,
    result_overlay_path TEXT,
    flooded_pixel_count INTEGER,
    total_pixel_count INTEGER,
    flooded_percentage REAL,
    estimated_area_sqkm REAL,
    confidence_score REAL,
    metrics_json TEXT,
    analysis_date TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'AI Generated Prediction',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id),
    FOREIGN KEY (image_id) REFERENCES satellite_images(image_id)
);

-- ============================================================
-- SOCIAL MEDIA / DISASTER REPORTS
-- ============================================================
CREATE TABLE IF NOT EXISTS disaster_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    source_type TEXT,
    source_name TEXT,
    original_text TEXT NOT NULL,
    cleaned_text TEXT,
    report_timestamp TEXT,
    collection_timestamp TEXT DEFAULT (datetime('now')),
    author TEXT,
    language TEXT DEFAULT 'en',
    data_verification_status TEXT DEFAULT 'Unverified Public Report',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- NLP PREDICTIONS
-- ============================================================
CREATE TABLE IF NOT EXISTS nlp_predictions (
    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER,
    event_id TEXT,
    predicted_category TEXT,
    emergency_category TEXT,
    confidence_score REAL,
    model_name TEXT,
    model_version TEXT,
    prediction_date TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (report_id) REFERENCES disaster_reports(report_id),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- POPULATION DATASETS
-- ============================================================
CREATE TABLE IF NOT EXISTS population_datasets (
    dataset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    source_name TEXT NOT NULL,
    data_type TEXT,
    data_year INTEGER,
    file_path TEXT,
    state TEXT,
    district TEXT,
    total_population INTEGER,
    area_sqkm REAL,
    population_density REAL,
    metadata_json TEXT,
    upload_date TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'Historical Dataset',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- POPULATION EXPOSURE RESULTS
-- ============================================================
CREATE TABLE IF NOT EXISTS population_exposure_results (
    exposure_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    dataset_id INTEGER,
    analysis_id INTEGER,
    total_population INTEGER,
    estimated_exposed_population INTEGER,
    exposure_percentage REAL,
    calculation_method TEXT,
    data_year INTEGER,
    data_source TEXT,
    limitations TEXT,
    calculated_at TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'AI Generated Prediction',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id),
    FOREIGN KEY (dataset_id) REFERENCES population_datasets(dataset_id)
);

-- ============================================================
-- WEATHER OBSERVATIONS
-- ============================================================
CREATE TABLE IF NOT EXISTS weather_observations (
    weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    location_name TEXT,
    latitude REAL,
    longitude REAL,
    observation_timestamp TEXT,
    temperature_c REAL,
    humidity_percent REAL,
    rainfall_mm REAL,
    wind_speed_kmh REAL,
    wind_direction TEXT,
    weather_condition TEXT,
    data_source TEXT,
    data_status TEXT DEFAULT 'Imported',
    collection_timestamp TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- GOVERNMENT / OFFICIAL ALERTS
-- ============================================================
CREATE TABLE IF NOT EXISTS government_alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    alert_source TEXT NOT NULL,
    alert_type TEXT,
    severity TEXT,
    title TEXT,
    description TEXT,
    affected_states TEXT,
    affected_districts TEXT,
    issued_date TEXT,
    valid_until TEXT,
    source_url TEXT,
    verification_status TEXT DEFAULT 'Official Verified',
    collection_timestamp TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- INFRASTRUCTURE ASSETS
-- ============================================================
CREATE TABLE IF NOT EXISTS infrastructure_assets (
    asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    asset_type TEXT NOT NULL,
    asset_name TEXT,
    latitude REAL,
    longitude REAL,
    state TEXT,
    district TEXT,
    address TEXT,
    osm_id TEXT,
    metadata_json TEXT,
    operational_status TEXT DEFAULT 'Unknown',
    potentially_affected INTEGER DEFAULT 0,
    data_source TEXT,
    verification_status TEXT DEFAULT 'Unverified',
    collection_timestamp TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- ROAD NETWORK
-- ============================================================
CREATE TABLE IF NOT EXISTS road_network (
    road_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    road_name TEXT,
    road_type TEXT,
    osm_id TEXT,
    geometry_geojson TEXT,
    start_lat REAL,
    start_lon REAL,
    end_lat REAL,
    end_lon REAL,
    length_km REAL,
    road_condition TEXT DEFAULT 'Unknown',
    is_blocked INTEGER DEFAULT 0,
    blockage_source TEXT,
    data_source TEXT,
    verification_status TEXT DEFAULT 'Mapped',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- HOSPITALS
-- ============================================================
CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    hospital_name TEXT NOT NULL,
    hospital_type TEXT,
    latitude REAL,
    longitude REAL,
    state TEXT,
    district TEXT,
    address TEXT,
    phone TEXT,
    beds INTEGER,
    osm_id TEXT,
    operational_status TEXT DEFAULT 'Unknown',
    distance_to_event_km REAL,
    data_source TEXT,
    verification_status TEXT DEFAULT 'Unverified',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- SHELTERS
-- ============================================================
CREATE TABLE IF NOT EXISTS shelters (
    shelter_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    shelter_name TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    state TEXT,
    district TEXT,
    address TEXT,
    capacity INTEGER,
    contact_info TEXT,
    shelter_type TEXT,
    operational_status TEXT DEFAULT 'Unverified',
    last_updated TEXT,
    data_source TEXT,
    verification_status TEXT DEFAULT 'Unverified',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- DAMAGE ASSESSMENT RESULTS
-- ============================================================
CREATE TABLE IF NOT EXISTS damage_assessment_results (
    assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    image_id INTEGER,
    location_name TEXT,
    latitude REAL,
    longitude REAL,
    damage_category TEXT,
    confidence_score REAL,
    model_name TEXT,
    model_version TEXT,
    pre_image_path TEXT,
    post_image_path TEXT,
    assessment_date TEXT DEFAULT (datetime('now')),
    limitations TEXT,
    verification_status TEXT DEFAULT 'AI Generated Prediction',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- EMERGENCY PRIORITIES
-- ============================================================
CREATE TABLE IF NOT EXISTS emergency_priorities (
    priority_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    location_name TEXT,
    latitude REAL,
    longitude REAL,
    priority_level TEXT NOT NULL,
    priority_score REAL,
    flood_area_factor REAL,
    population_factor REAL,
    rescue_reports_count INTEGER,
    medical_reports_count INTEGER,
    road_blockage_count INTEGER,
    weather_severity TEXT,
    nearby_hospitals_count INTEGER,
    shelter_availability TEXT,
    infrastructure_damage_level TEXT,
    satellite_confidence REAL,
    nlp_confidence REAL,
    scoring_method TEXT,
    contributing_evidence TEXT,
    data_sources TEXT,
    calculated_at TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'AI Generated Prediction',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- AI RECOMMENDATIONS
-- ============================================================
CREATE TABLE IF NOT EXISTS ai_recommendations (
    recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    location_name TEXT,
    latitude REAL,
    longitude REAL,
    priority_level TEXT,
    recommendation_text TEXT NOT NULL,
    reason TEXT,
    supporting_evidence TEXT,
    data_sources TEXT,
    confidence_level TEXT,
    requires_human_verification INTEGER DEFAULT 1,
    recommendation_type TEXT,
    generated_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- MODEL TRAINING RECORDS
-- ============================================================
CREATE TABLE IF NOT EXISTS model_training_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    model_type TEXT NOT NULL,
    training_dataset TEXT,
    dataset_version TEXT,
    training_date TEXT DEFAULT (datetime('now')),
    training_config TEXT,
    evaluation_metrics TEXT,
    model_file_path TEXT,
    model_version TEXT,
    preprocessing_requirements TEXT,
    notes TEXT
);

-- ============================================================
-- CHANGE DETECTION RESULTS
-- ============================================================
CREATE TABLE IF NOT EXISTS change_detection_results (
    detection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    pre_image_id INTEGER,
    post_image_id INTEGER,
    difference_image_path TEXT,
    overlay_path TEXT,
    changed_area_percentage REAL,
    changed_area_sqkm REAL,
    detection_method TEXT,
    metadata_json TEXT,
    detection_date TEXT DEFAULT (datetime('now')),
    verification_status TEXT DEFAULT 'AI Generated Prediction',
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- DEPENDENCY TRACKING (for event-driven updates)
-- ============================================================
CREATE TABLE IF NOT EXISTS data_dependencies (
    dependency_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    source_module TEXT NOT NULL,
    target_module TEXT NOT NULL,
    source_record_id TEXT,
    last_source_update TEXT,
    last_target_update TEXT,
    needs_refresh INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES disaster_events(event_id)
);

-- ============================================================
-- INDEXES
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_events_state ON disaster_events(state);
CREATE INDEX IF NOT EXISTS idx_events_type ON disaster_events(disaster_type);
CREATE INDEX IF NOT EXISTS idx_events_status ON disaster_events(disaster_status);
CREATE INDEX IF NOT EXISTS idx_reports_event ON disaster_reports(event_id);
CREATE INDEX IF NOT EXISTS idx_nlp_event ON nlp_predictions(event_id);
CREATE INDEX IF NOT EXISTS idx_locations_event ON geographical_locations(event_id);
CREATE INDEX IF NOT EXISTS idx_satellite_event ON satellite_images(event_id);
CREATE INDEX IF NOT EXISTS idx_analysis_event ON satellite_analysis_results(event_id);
CREATE INDEX IF NOT EXISTS idx_weather_event ON weather_observations(event_id);
CREATE INDEX IF NOT EXISTS idx_alerts_event ON government_alerts(event_id);
CREATE INDEX IF NOT EXISTS idx_infra_event ON infrastructure_assets(event_id);
CREATE INDEX IF NOT EXISTS idx_hospitals_event ON hospitals(event_id);
CREATE INDEX IF NOT EXISTS idx_shelters_event ON shelters(event_id);
CREATE INDEX IF NOT EXISTS idx_priorities_event ON emergency_priorities(event_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_event ON ai_recommendations(event_id);
CREATE INDEX IF NOT EXISTS idx_population_event ON population_datasets(event_id);
CREATE INDEX IF NOT EXISTS idx_exposure_event ON population_exposure_results(event_id);
CREATE INDEX IF NOT EXISTS idx_damage_event ON damage_assessment_results(event_id);
CREATE INDEX IF NOT EXISTS idx_change_event ON change_detection_results(event_id);
CREATE INDEX IF NOT EXISTS idx_dependencies_event ON data_dependencies(event_id);
"""


def initialize_database():
    """Create all tables and indexes."""
    conn = get_connection()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    logger.info(f"Database initialized at {SQLITE_DB_PATH}")


def generate_event_id() -> str:
    """Generate a unique disaster event ID."""
    conn = get_connection()
    result = conn.execute("SELECT COUNT(*) as cnt FROM disaster_events").fetchone()
    count = result[0] + 1 if result else 1
    while conn.execute("SELECT 1 FROM disaster_events WHERE event_id=?",
                       (f"DISASTER_EVENT_{count:03d}",)).fetchone():
        count += 1
    return f"DISASTER_EVENT_{count:03d}"


# ============================================================
# CONVENIENCE CRUD OPERATIONS
# ============================================================

def create_disaster_event(event_data: Dict[str, Any]) -> str:
    """Create a new disaster event and return its ID."""
    event_id = event_data.get("event_id") or generate_event_id()
    query = """
    INSERT INTO disaster_events 
        (event_id, disaster_type, state, district, city, latitude, longitude,
         boundary_geojson, disaster_start_date, reported_date, disaster_status,
         data_collection_status, description)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        event_id,
        event_data.get("disaster_type", "Flood"),
        event_data.get("state", ""),
        event_data.get("district", ""),
        event_data.get("city", ""),
        event_data.get("latitude"),
        event_data.get("longitude"),
        json.dumps(event_data.get("boundary_geojson")) if event_data.get("boundary_geojson") else None,
        event_data.get("disaster_start_date", ""),
        event_data.get("reported_date", datetime.now().isoformat()),
        event_data.get("disaster_status", "Active"),
        event_data.get("data_collection_status", "Not Started"),
        event_data.get("description", ""),
    )
    execute_insert(query, params)
    _notify_dependency_update(event_id, "disaster_events")
    logger.info(f"Created disaster event: {event_id}")
    return event_id


def get_disaster_event(event_id: str) -> Optional[Dict[str, Any]]:
    """Get a disaster event by ID."""
    results = execute_query("SELECT * FROM disaster_events WHERE event_id = ?", (event_id,))
    return results[0] if results else None


def get_all_disaster_events() -> List[Dict[str, Any]]:
    """Get all disaster events."""
    return execute_query("SELECT * FROM disaster_events ORDER BY created_at DESC")


def update_disaster_event(event_id: str, updates: Dict[str, Any]) -> None:
    """Update a disaster event."""
    set_clauses = ", ".join(f"{k} = ?" for k in updates.keys())
    query = f"UPDATE disaster_events SET {set_clauses}, updated_at = datetime('now') WHERE event_id = ?"
    params = tuple(updates.values()) + (event_id,)
    execute_insert(query, params)
    _notify_dependency_update(event_id, "disaster_events")


def insert_disaster_report(report_data: Dict[str, Any]) -> int:
    """Insert a disaster report."""
    query = """
    INSERT INTO disaster_reports 
        (event_id, source_type, source_name, original_text, cleaned_text,
         report_timestamp, author, language, data_verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        report_data.get("event_id"),
        report_data.get("source_type", "Manual Entry"),
        report_data.get("source_name", "User Input"),
        report_data.get("original_text", ""),
        report_data.get("cleaned_text", ""),
        report_data.get("report_timestamp", datetime.now().isoformat()),
        report_data.get("author", ""),
        report_data.get("language", "en"),
        report_data.get("data_verification_status", "Unverified Public Report"),
    )
    report_id = execute_insert(query, params)
    if report_data.get("event_id"):
        _notify_dependency_update(report_data["event_id"], "disaster_reports")
    return report_id


def insert_nlp_prediction(pred_data: Dict[str, Any]) -> int:
    """Insert an NLP prediction."""
    query = """
    INSERT INTO nlp_predictions 
        (report_id, event_id, predicted_category, emergency_category,
         confidence_score, model_name, model_version)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        pred_data.get("report_id"),
        pred_data.get("event_id"),
        pred_data.get("predicted_category", ""),
        pred_data.get("emergency_category", "Normal"),
        pred_data.get("confidence_score", 0.0),
        pred_data.get("model_name", "tfidf_logistic_regression"),
        pred_data.get("model_version", "1.0"),
    )
    return execute_insert(query, params)


def insert_satellite_image(img_data: Dict[str, Any]) -> int:
    """Insert satellite image metadata."""
    query = """
    INSERT INTO satellite_images 
        (event_id, source_satellite, satellite_type, acquisition_date,
         file_path, file_name, image_type, bands, resolution, crs,
         bounds_geojson, width, height, metadata_json, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        img_data.get("event_id"),
        img_data.get("source_satellite", ""),
        img_data.get("satellite_type", ""),
        img_data.get("acquisition_date", ""),
        img_data.get("file_path", ""),
        img_data.get("file_name", ""),
        img_data.get("image_type", ""),
        img_data.get("bands", ""),
        img_data.get("resolution", ""),
        img_data.get("crs", "EPSG:4326"),
        json.dumps(img_data.get("bounds_geojson")) if img_data.get("bounds_geojson") else None,
        img_data.get("width"),
        img_data.get("height"),
        json.dumps(img_data.get("metadata_json")) if img_data.get("metadata_json") else None,
        img_data.get("verification_status", "Unverified"),
    )
    image_id = execute_insert(query, params)
    if img_data.get("event_id"):
        _notify_dependency_update(img_data["event_id"], "satellite_images")
    return image_id


def insert_weather_observation(weather_data: Dict[str, Any]) -> int:
    """Insert weather observation."""
    query = """
    INSERT INTO weather_observations 
        (event_id, location_name, latitude, longitude, observation_timestamp,
         temperature_c, humidity_percent, rainfall_mm, wind_speed_kmh,
         wind_direction, weather_condition, data_source, data_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        weather_data.get("event_id"),
        weather_data.get("location_name", ""),
        weather_data.get("latitude"),
        weather_data.get("longitude"),
        weather_data.get("observation_timestamp", ""),
        weather_data.get("temperature_c"),
        weather_data.get("humidity_percent"),
        weather_data.get("rainfall_mm"),
        weather_data.get("wind_speed_kmh"),
        weather_data.get("wind_direction", ""),
        weather_data.get("weather_condition", ""),
        weather_data.get("data_source", "Manual Import"),
        weather_data.get("data_status", "Imported"),
    )
    return execute_insert(query, params)


def insert_infrastructure_asset(asset_data: Dict[str, Any]) -> int:
    """Insert an infrastructure asset."""
    query = """
    INSERT INTO infrastructure_assets 
        (event_id, asset_type, asset_name, latitude, longitude, state,
         district, address, osm_id, metadata_json, operational_status,
         potentially_affected, data_source, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        asset_data.get("event_id"),
        asset_data.get("asset_type", ""),
        asset_data.get("asset_name", ""),
        asset_data.get("latitude"),
        asset_data.get("longitude"),
        asset_data.get("state", ""),
        asset_data.get("district", ""),
        asset_data.get("address", ""),
        asset_data.get("osm_id", ""),
        json.dumps(asset_data.get("metadata_json")) if asset_data.get("metadata_json") else None,
        asset_data.get("operational_status", "Unknown"),
        asset_data.get("potentially_affected", 0),
        asset_data.get("data_source", "OpenStreetMap"),
        asset_data.get("verification_status", "Unverified"),
    )
    return execute_insert(query, params)


def insert_government_alert(alert_data: Dict[str, Any]) -> int:
    """Insert a government alert."""
    query = """
    INSERT INTO government_alerts 
        (event_id, alert_source, alert_type, severity, title, description,
         affected_states, affected_districts, issued_date, valid_until,
         source_url, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        alert_data.get("event_id"),
        alert_data.get("alert_source", ""),
        alert_data.get("alert_type", ""),
        alert_data.get("severity", ""),
        alert_data.get("title", ""),
        alert_data.get("description", ""),
        alert_data.get("affected_states", ""),
        alert_data.get("affected_districts", ""),
        alert_data.get("issued_date", ""),
        alert_data.get("valid_until", ""),
        alert_data.get("source_url", ""),
        alert_data.get("verification_status", "Official Verified"),
    )
    return execute_insert(query, params)


def insert_hospital(hospital_data: Dict[str, Any]) -> int:
    """Insert a hospital."""
    query = """
    INSERT INTO hospitals 
        (event_id, hospital_name, hospital_type, latitude, longitude,
         state, district, address, phone, beds, osm_id,
         operational_status, distance_to_event_km, data_source, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        hospital_data.get("event_id"),
        hospital_data.get("hospital_name", ""),
        hospital_data.get("hospital_type", ""),
        hospital_data.get("latitude"),
        hospital_data.get("longitude"),
        hospital_data.get("state", ""),
        hospital_data.get("district", ""),
        hospital_data.get("address", ""),
        hospital_data.get("phone", ""),
        hospital_data.get("beds"),
        hospital_data.get("osm_id", ""),
        hospital_data.get("operational_status", "Unknown"),
        hospital_data.get("distance_to_event_km"),
        hospital_data.get("data_source", "OpenStreetMap"),
        hospital_data.get("verification_status", "Unverified"),
    )
    return execute_insert(query, params)


def insert_shelter(shelter_data: Dict[str, Any]) -> int:
    """Insert a shelter."""
    query = """
    INSERT INTO shelters 
        (event_id, shelter_name, latitude, longitude, state, district,
         address, capacity, contact_info, shelter_type, operational_status,
         last_updated, data_source, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        shelter_data.get("event_id"),
        shelter_data.get("shelter_name", ""),
        shelter_data.get("latitude"),
        shelter_data.get("longitude"),
        shelter_data.get("state", ""),
        shelter_data.get("district", ""),
        shelter_data.get("address", ""),
        shelter_data.get("capacity"),
        shelter_data.get("contact_info", ""),
        shelter_data.get("shelter_type", ""),
        shelter_data.get("operational_status", "Unverified"),
        shelter_data.get("last_updated", ""),
        shelter_data.get("data_source", ""),
        shelter_data.get("verification_status", "Unverified"),
    )
    return execute_insert(query, params)


def insert_priority(priority_data: Dict[str, Any]) -> int:
    """Insert an emergency priority record."""
    query = """
    INSERT INTO emergency_priorities 
        (event_id, location_name, latitude, longitude, priority_level,
         priority_score, flood_area_factor, population_factor,
         rescue_reports_count, medical_reports_count, road_blockage_count,
         weather_severity, nearby_hospitals_count, shelter_availability,
         infrastructure_damage_level, satellite_confidence, nlp_confidence,
         scoring_method, contributing_evidence, data_sources, verification_status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        priority_data.get("event_id"),
        priority_data.get("location_name", ""),
        priority_data.get("latitude"),
        priority_data.get("longitude"),
        priority_data.get("priority_level", "Medium"),
        priority_data.get("priority_score", 0.0),
        priority_data.get("flood_area_factor", 0.0),
        priority_data.get("population_factor", 0.0),
        priority_data.get("rescue_reports_count", 0),
        priority_data.get("medical_reports_count", 0),
        priority_data.get("road_blockage_count", 0),
        priority_data.get("weather_severity", "Unknown"),
        priority_data.get("nearby_hospitals_count", 0),
        priority_data.get("shelter_availability", "Unknown"),
        priority_data.get("infrastructure_damage_level", "Unknown"),
        priority_data.get("satellite_confidence"),
        priority_data.get("nlp_confidence"),
        priority_data.get("scoring_method", "Rule-Based"),
        json.dumps(priority_data.get("contributing_evidence", {})),
        json.dumps(priority_data.get("data_sources", [])),
        priority_data.get("verification_status", "AI Generated Prediction"),
    )
    # Replaying an unchanged analysis must not inflate dashboard counts.
    columns = query.split("(", 1)[1].split(")", 1)[0].split(",")
    match = " AND ".join(column.strip() + " IS ?" for column in columns)
    existing = execute_query(f"SELECT priority_id FROM emergency_priorities WHERE {match} LIMIT 1", params)
    if existing:
        return existing[0]["priority_id"]
    return execute_insert(query, params)


def insert_recommendation(rec_data: Dict[str, Any]) -> int:
    """Insert an AI recommendation."""
    query = """
    INSERT INTO ai_recommendations 
        (event_id, location_name, latitude, longitude, priority_level,
         recommendation_text, reason, supporting_evidence, data_sources,
         confidence_level, requires_human_verification, recommendation_type)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        rec_data.get("event_id"),
        rec_data.get("location_name", ""),
        rec_data.get("latitude"),
        rec_data.get("longitude"),
        rec_data.get("priority_level", "Medium"),
        rec_data.get("recommendation_text", ""),
        rec_data.get("reason", ""),
        json.dumps(rec_data.get("supporting_evidence", {})),
        json.dumps(rec_data.get("data_sources", [])),
        rec_data.get("confidence_level", "Medium"),
        rec_data.get("requires_human_verification", 1),
        rec_data.get("recommendation_type", "General"),
    )
    # Replaying an unchanged analysis must not inflate dashboard counts.
    columns = query.split("(", 1)[1].split(")", 1)[0].split(",")
    match = " AND ".join(column.strip() + " IS ?" for column in columns)
    existing = execute_query(f"SELECT recommendation_id FROM ai_recommendations WHERE {match} LIMIT 1", params)
    if existing:
        return existing[0]["recommendation_id"]
    return execute_insert(query, params)


def insert_model_training_record(record_data: Dict[str, Any]) -> int:
    """Insert model training record."""
    query = """
    INSERT INTO model_training_records 
        (model_name, model_type, training_dataset, dataset_version,
         training_config, evaluation_metrics, model_file_path,
         model_version, preprocessing_requirements, notes)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        record_data.get("model_name", ""),
        record_data.get("model_type", ""),
        record_data.get("training_dataset", ""),
        record_data.get("dataset_version", ""),
        json.dumps(record_data.get("training_config", {})),
        json.dumps(record_data.get("evaluation_metrics", {})),
        record_data.get("model_file_path", ""),
        record_data.get("model_version", "1.0"),
        record_data.get("preprocessing_requirements", ""),
        record_data.get("notes", ""),
    )
    return execute_insert(query, params)


# ============================================================
# DEPENDENCY TRACKING
# ============================================================

def _notify_dependency_update(event_id: str, source_module: str):
    """Mark dependent modules as needing refresh."""
    try:
        conn = get_connection()
        conn.execute(
            """UPDATE data_dependencies 
               SET needs_refresh = 1, last_source_update = datetime('now')
               WHERE event_id = ? AND source_module = ?""",
            (event_id, source_module)
        )
        conn.commit()
    except Exception:
        pass  # Dependencies table may not have entries yet


def register_dependency(event_id: str, source_module: str, target_module: str):
    """Register a dependency between modules for an event."""
    query = """
    INSERT OR IGNORE INTO data_dependencies 
        (event_id, source_module, target_module, last_source_update, needs_refresh)
    VALUES (?, ?, ?, datetime('now'), 0)
    """
    execute_insert(query, (event_id, source_module, target_module))


def get_modules_needing_refresh(event_id: str) -> List[Dict[str, Any]]:
    """Get modules that need refresh for an event."""
    return execute_query(
        "SELECT * FROM data_dependencies WHERE event_id = ? AND needs_refresh = 1",
        (event_id,)
    )


def mark_module_refreshed(event_id: str, target_module: str):
    """Mark a module as refreshed."""
    execute_insert(
        """UPDATE data_dependencies 
           SET needs_refresh = 0, last_target_update = datetime('now')
           WHERE event_id = ? AND target_module = ?""",
        (event_id, target_module)
    )


if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully.")
