# System Architecture

## Overview

The AI Disaster Intelligence System follows a **modular, event-driven architecture** where all modules share a common SQLite database and communicate through a central Disaster Event ID.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        STREAMLIT DASHBOARD (app.py)                     │
│  20 Pages: Overview | Events | Satellite | Flood | NLP | GIS | ...     │
│  Professional Theme (dashboard/theme.py) | Responsive CSS Design       │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   │
┌──────────────────────────────────▼──────────────────────────────────────┐
│                     ORCHESTRATOR (orchestrator.py)                       │
│            Full assessment pipeline + dependency management             │
└──┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┬──────┘
   │      │      │      │      │      │      │      │      │      │
   ▼      ▼      ▼      ▼      ▼      ▼      ▼      ▼      ▼      ▼
┌─────┐┌─────┐┌─────┐┌─────┐┌─────┐┌─────┐┌─────┐┌─────┐┌─────┐┌──────┐
│NLP  ││Loc  ││Sat  ││Flood││Chg  ││Dmg  ││Pop  ││Wthr ││Infra││GIS   │
│Proc ││Extr ││Proc ││Model││Det  ││Asst ││Anlz ││Anlz ││Mgr  ││Engine│
└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬──┘└──┬───┘
   │      │      │      │      │      │      │      │      │      │
   └──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┴──────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │  PRIORITY ENGINE + RECOMM.  │
                    └──────────────┬──────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
   ┌──────────▼──────────┐  ┌─────▼─────┐  ┌──────────▼──────────┐
   │ DISASTER VERIFICATION│  │ SQLite DB │  │ BHUVAN SATELLITE    │
   │ ENGINE (6-source     │  │ (20+ tbls)│  │ CLIENT (ISRO WMS)   │
   │ cross-validation)    │  │           │  │                     │
   └──────────────────────┘  └───────────┘  └─────────────────────┘
```

## New Modules (v2.0)

### ISRO Bhuvan Satellite Client
- **File:** `modules/data_collection/bhuvan_client.py`
- **Purpose:** Integrates ISRO's Bhuvan satellite imagery platform
- **Capabilities:**
  - WMS GetMap image fetching for any bounding box
  - Folium tile layer integration (Resourcesat/Cartosat natural color)
  - Available WMS layers catalog
  - GetCapabilities XML parsing
  - Bhoonidhi portal guidance for raw satellite data ordering
  - MOSDAC weather satellite data information
- **Tile URL:** `https://bhuvan-vec1.nrsc.gov.in/bhuvan/gwc/service/gmaps?layers=india3&zoom={z}&x={x}&y={y}`
- **Note:** WMS tiles are rendered visualizations, not raw satellite data. Raw GeoTIFF ordering requires Bhoonidhi registration.

### Disaster Verification Engine
- **File:** `modules/disaster_verification/verification_engine.py`
- **Purpose:** Multi-source cross-validation to confirm whether a disaster is occurring
- **6 Verification Sources:**
  1. **NLP Reports** (20% weight) — Analyze classified disaster reports
  2. **Weather Data** (20% weight) — Check extreme weather conditions
  3. **Government Alerts** (25% weight) — Highest trust official alerts
  4. **Satellite Analysis** (15% weight) — Flood/damage detection results
  5. **Geographic Risk** (10% weight) — Known disaster-prone zone matching
  6. **Temporal Patterns** (10% weight) — Seasonal and historical patterns
- **Verification Levels:**
  - `CONFIRMED` — 4+ sources corroborate, confidence ≥ 70%
  - `LIKELY` — 3+ sources, confidence ≥ 50%
  - `POSSIBLE` — 2+ sources, confidence ≥ 30%
  - `UNVERIFIED` — Insufficient evidence

### Professional Dashboard Theme
- **File:** `dashboard/theme.py`
- **Purpose:** Unified CSS theme and reusable UI components
- **Components:** `page_header()`, `stat_card()`, `stat_row()`, `section_header()`, `alert_banner()`, `priority_badge()`, `status_dot()`, `confidence_bar()`, `data_card()`, `disclaimer()`
- **Design:** Inter font, gradient headers, card shadows, responsive layout

## Data Flow Diagrams

### Social Media / Report Pipeline
```
Disaster Reports (CSV / Manual / API)
    │
    ▼
NLP Processor ──► Classification (10 categories)
    │                     │
    ▼                     ▼
Location Extractor    Emergency Category
    │                (Rescue, Medical, Road Blockage, ...)
    ▼
Geocoding (Nominatim / Gazetteer)
    │
    ▼
Geographical Locations DB
    │
    ▼
GIS Map Layer ──► Priority Engine ──► Recommendations
```

### Satellite Analysis Pipeline
```
Satellite Image Upload (GeoTIFF / PNG)
    │
    ▼
Satellite Processor (validation, normalization)
    │
    ├──► Flood Detection (U-Net) ──► Flood Mask ──► Flood Statistics
    │                                                    │
    ├──► Change Detection (pre/post) ──► Change Mask     │
    │                                                    │
    └──► Damage Assessment (CNN) ──► Damage Category     │
                                                         ▼
                                              Population Exposure
                                                    │
                                                    ▼
                                        Priority Engine ──► Recommendations
```

### Integrated Assessment Pipeline
```
                    ┌─────────────────┐
                    │  DISASTER EVENT  │
                    │ (Central Entity) │
                    └────────┬────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
    ┌────▼────┐        ┌────▼────┐        ┌────▼────┐
    │ NLP +   │        │Satellite│        │ Weather │
    │Location │        │+ Flood  │        │+ Alerts │
    └────┬────┘        └────┬────┘        └────┬────┘
         │                   │                   │
    ┌────▼────┐        ┌────▼────┐        ┌────▼────┐
    │Emergency│        │ Pop.    │        │ Infra   │
    │Reports  │        │Exposure │        │ Manager │
    └────┬────┘        └────┬────┘        └────┬────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             │
                    ┌────────▼────────┐
                    │ PRIORITY ENGINE │
                    │ (9 factors,     │
                    │  max 100 score) │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │ RECOMMENDATION  │
                    │    ENGINE       │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │  GIS MAP VIEW   │
                    │ (All layers)    │
                    └─────────────────┘
```

## Module Responsibilities

| Module | File | Responsibility |
|--------|------|---------------|
| Event Manager | `modules/disaster_events/event_manager.py` | CRUD for disaster events, statistics, data completeness |
| Data Collector | `modules/data_collection/data_collector.py` | External data acquisition (satellite, social, weather) |
| **Bhuvan Client** | `modules/data_collection/bhuvan_client.py` | **ISRO Bhuvan WMS imagery, Folium tiles, Bhoonidhi guidance** |
| NLP Processor | `modules/nlp/nlp_processor.py` | Text classification, emergency categorization |
| Location Extractor | `modules/location_intelligence/location_extractor.py` | NER, geocoding, gazetteer lookup |
| Satellite Processor | `modules/satellite_analysis/satellite_processor.py` | Image loading, validation, normalization |
| Flood Detector | `modules/flood_detection/flood_model.py` | U-Net model, training, inference |
| Change Detector | `modules/change_detection/change_detector.py` | Pre/post image comparison |
| Damage Assessor | `modules/damage_assessment/damage_assessor.py` | CNN damage classification |
| Population Analyzer | `modules/population_analysis/population_analyzer.py` | Population exposure estimation |
| Weather Analyzer | `modules/weather_analysis/weather_analyzer.py` | Weather data, risk scoring, alerts |
| Infrastructure Mgr | `modules/infrastructure/infrastructure_manager.py` | Hospitals, shelters, roads, facilities |
| GIS Engine | `modules/geospatial/geo_engine.py` | Folium map generation with layers + Bhuvan tiles |
| **Verification Engine** | `modules/disaster_verification/verification_engine.py` | **6-source disaster cross-validation** |
| Priority Engine | `modules/emergency_priority/priority_engine.py` | Transparent priority scoring |
| Recommender | `modules/recommendation_engine/recommender.py` | Context-aware recommendations |
| Orchestrator | `modules/orchestration/orchestrator.py` | Full pipeline, dependency tracking |
| Demo Generator | `modules/orchestration/demo_data.py` | Complete demo scenario generation |

## Dependency Chain

When one data source changes, the system tracks which analyses need refreshing:

```
disaster_reports ──► nlp_predictions ──► emergency_priorities ──► ai_recommendations
satellite_images ──► satellite_analysis ──► population_exposure ──► emergency_priorities
weather_observations ──► emergency_priorities
government_alerts ──► emergency_priorities
infrastructure ──► emergency_priorities
hospitals / shelters ──► emergency_priorities
```

## Database Architecture

- **Central entity**: `disaster_events` table with `event_id` as primary key
- **Foreign keys**: All module tables reference `disaster_events(event_id)`
- **Thread safety**: Thread-local connections with WAL journal mode
- **Dependency tracking**: `data_dependencies` table for refresh management
- See [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) for complete schema

## Dashboard Pages (20 Total)

| # | Page | File | Description |
|---|------|------|-------------|
| 1 | Overview | `overview.py` | System dashboard, event status, verification badge |
| 2 | Event Management | `event_management.py` | Create/edit/list disaster events |
| 3 | Satellite Intelligence | `satellite_intelligence.py` | Bhuvan imagery, upload, search, library |
| 4 | Flood Detection | `flood_detection.py` | U-Net SAR flood segmentation |
| 5 | Change Detection | `change_detection.py` | Pre/post imagery comparison |
| 6 | NLP Intelligence | `nlp_intelligence.py` | Report classification, batch import |
| 7 | Location Intelligence | `location_intelligence.py` | Location extraction and geocoding |
| 8 | Damage Assessment | `damage_assessment.py` | CNN building damage classification |
| 9 | GIS Map | `gis_map.py` | Interactive Folium map with all layers |
| 10 | Population Exposure | `population_exposure.py` | Population impact estimation |
| 11 | Weather & Alerts | `weather_alerts.py` | IMD/CWC weather, government alerts |
| 12 | Infrastructure | `infrastructure.py` | Hospitals, shelters, roads |
| 13 | Emergency Priority | `emergency_priority.py` | 9-factor priority scoring |
| 14 | AI Recommendations | `ai_recommendations.py` | Prioritized response suggestions |
| 15 | Disaster Verification | `disaster_verification.py` | 6-source cross-validation engine |
| 16 | Model Center | `model_center.py` | Train, inspect, evaluate AI models |
| 17 | Data Sources | `data_sources.py` | Data source registry & credentials |
| 18 | Reports & Export | `reports_export.py` | PDF, CSV, text report generation |

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.9+ |
| Database | SQLite (WAL mode) |
| Web Framework | Streamlit |
| ML — NLP | scikit-learn (TF-IDF + Logistic Regression) |
| ML — Flood | PyTorch (U-Net CNN) |
| ML — Damage | PyTorch (4-block CNN) |
| ML — Priority | Rule-based (transparent scoring) |
| NLP | spaCy (en_core_web_sm) |
| Mapping | Folium + streamlit-folium |
| Satellite Tiles | ISRO Bhuvan WMS |
| Charts | Plotly Express |
| PDF Reports | fpdf2 |
| Coordinate System | WGS84 (EPSG:4326) |
