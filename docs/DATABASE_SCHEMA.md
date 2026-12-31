# Database Schema

SQLite database with 20+ tables. All tables linked through `event_id` foreign key.

---

## Entity Relationship Overview

```
disaster_events (central)
    │
    ├── disaster_reports ──► nlp_predictions
    ├── geographical_locations
    ├── satellite_images ──► satellite_analysis_results
    ├── weather_observations
    ├── government_alerts
    ├── population_datasets ──► population_exposure_results
    ├── infrastructure_assets
    ├── road_network
    ├── hospitals
    ├── shelters
    ├── damage_assessment_results
    ├── change_detection_results
    ├── emergency_priorities
    └── ai_recommendations

Standalone tables:
    ├── data_sources
    ├── model_training_records
    └── data_dependencies
```

---

## Table Definitions

### disaster_events (Central Entity)
| Column | Type | Description |
|--------|------|-------------|
| event_id | TEXT PK | Unique ID (e.g., DISASTER_EVENT_001) |
| disaster_type | TEXT NOT NULL | Flood, Earthquake, Cyclone, etc. |
| state | TEXT NOT NULL | Indian state |
| district | TEXT | District |
| city | TEXT | City or affected region |
| latitude | REAL | Event center latitude |
| longitude | REAL | Event center longitude |
| boundary_geojson | TEXT | GeoJSON boundary polygon |
| disaster_start_date | TEXT | When disaster started |
| reported_date | TEXT NOT NULL | When event was reported |
| disaster_status | TEXT | Active, Monitoring, Recovery, Closed, Simulated |
| data_collection_status | TEXT | Not Started, In Progress, Partial, Complete |
| description | TEXT | Free text description |
| created_at | TEXT | Auto timestamp |
| updated_at | TEXT | Auto timestamp |

### disaster_reports
| Column | Type | Description |
|--------|------|-------------|
| report_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| source_type | TEXT | Manual Entry, Twitter, CSV Import |
| source_name | TEXT | Source identifier |
| original_text | TEXT NOT NULL | Raw report text |
| cleaned_text | TEXT | Preprocessed text |
| report_timestamp | TEXT | When report was created |
| author | TEXT | Report author |
| language | TEXT | Default 'en' |
| data_verification_status | TEXT | Verification status |

### nlp_predictions
| Column | Type | Description |
|--------|------|-------------|
| prediction_id | INTEGER PK | Auto-increment |
| report_id | INTEGER FK | → disaster_reports |
| event_id | TEXT FK | → disaster_events |
| predicted_category | TEXT | Flood, Earthquake, etc. (10 classes) |
| emergency_category | TEXT | Rescue Required, Medical Emergency, etc. |
| confidence_score | REAL | Model confidence (0-1) |
| model_name | TEXT | Model identifier |
| model_version | TEXT | Version string |

### satellite_images
| Column | Type | Description |
|--------|------|-------------|
| image_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| source_satellite | TEXT | Sentinel-1, Sentinel-2, Landsat |
| satellite_type | TEXT | SAR, Optical |
| acquisition_date | TEXT | Image capture date |
| file_path | TEXT | Local file path |
| file_name | TEXT | File name |
| image_type | TEXT | GeoTIFF, PNG, etc. |
| bands | TEXT | Available bands |
| resolution | TEXT | Spatial resolution |
| crs | TEXT | Coordinate reference system |
| width | INTEGER | Pixel width |
| height | INTEGER | Pixel height |
| metadata_json | TEXT | Additional metadata (JSON) |

### satellite_analysis_results
| Column | Type | Description |
|--------|------|-------------|
| analysis_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| image_id | INTEGER FK | → satellite_images |
| analysis_type | TEXT NOT NULL | flood_detection, change_detection |
| model_name | TEXT | Model used |
| flooded_pixel_count | INTEGER | Count of flooded pixels |
| total_pixel_count | INTEGER | Total pixels |
| flooded_percentage | REAL | Flood coverage % |
| estimated_area_sqkm | REAL | Estimated area in sq km |
| confidence_score | REAL | Model confidence |

### weather_observations
| Column | Type | Description |
|--------|------|-------------|
| weather_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| location_name | TEXT | Observation location |
| temperature_c | REAL | Temperature in Celsius |
| humidity_percent | REAL | Relative humidity |
| rainfall_mm | REAL | Rainfall in mm |
| wind_speed_kmh | REAL | Wind speed in km/h |
| weather_condition | TEXT | Condition description |
| data_source | TEXT | Data provider |

### government_alerts
| Column | Type | Description |
|--------|------|-------------|
| alert_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| alert_source | TEXT NOT NULL | IMD, CWC, NDMA |
| severity | TEXT | Red Alert, Orange Alert, Yellow Alert |
| title | TEXT | Alert title |
| description | TEXT | Alert description |
| affected_states | TEXT | Comma-separated states |
| affected_districts | TEXT | Comma-separated districts |

### hospitals
| Column | Type | Description |
|--------|------|-------------|
| hospital_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| hospital_name | TEXT NOT NULL | Hospital name |
| hospital_type | TEXT | Government, Private |
| latitude/longitude | REAL | Coordinates |
| beds | INTEGER | Bed capacity |
| distance_to_event_km | REAL | Distance from event |

### shelters
| Column | Type | Description |
|--------|------|-------------|
| shelter_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| shelter_name | TEXT NOT NULL | Shelter name |
| capacity | INTEGER | Person capacity |
| operational_status | TEXT | Default 'Unverified' |
| verification_status | TEXT | Must be verified before use |

### emergency_priorities
| Column | Type | Description |
|--------|------|-------------|
| priority_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| priority_level | TEXT NOT NULL | Critical, High, Medium, Low |
| priority_score | REAL | 0-100 score |
| flood_area_factor | REAL | Flood contribution |
| population_factor | REAL | Population contribution |
| rescue/medical/road counts | INTEGER | Report counts |
| contributing_evidence | TEXT | JSON evidence dict |

### ai_recommendations
| Column | Type | Description |
|--------|------|-------------|
| recommendation_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| recommendation_text | TEXT NOT NULL | Recommendation content |
| reason | TEXT | Why recommended |
| supporting_evidence | TEXT | JSON evidence |
| recommendation_type | TEXT | Category (Rescue, Medical, etc.) |
| requires_human_verification | INTEGER | Always 1 (true) |

### model_training_records
| Column | Type | Description |
|--------|------|-------------|
| record_id | INTEGER PK | Auto-increment |
| model_name | TEXT NOT NULL | Model identifier |
| model_type | TEXT NOT NULL | Architecture type |
| training_dataset | TEXT | Dataset used |
| evaluation_metrics | TEXT | JSON metrics |
| model_file_path | TEXT | Checkpoint path |

### data_dependencies
| Column | Type | Description |
|--------|------|-------------|
| dependency_id | INTEGER PK | Auto-increment |
| event_id | TEXT FK | → disaster_events |
| source_module | TEXT NOT NULL | Module that changed |
| target_module | TEXT NOT NULL | Module that needs refresh |
| needs_refresh | INTEGER | 0 or 1 flag |

---

## Indexes

Indexes on `event_id` for all major tables for efficient per-event queries.

## Connection Settings
- **Journal Mode**: WAL (Write-Ahead Logging)
- **Foreign Keys**: Enabled
- **Thread Safety**: Thread-local connections
