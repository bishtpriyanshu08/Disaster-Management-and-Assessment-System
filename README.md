# AI-Powered Integrated Disaster Intelligence, Damage Assessment and Emergency Response System for India

**Start here:** [Local setup, accounts, offline demonstrations and evaluation](docs/RELEASE.md). Windows users with Python 3.11 can run Start-Windows.bat. The first launch creates a local admin password.


An AI-powered disaster intelligence platform combining satellite remote sensing, NLP, deep learning, GIS, and population analysis for comprehensive disaster assessment and emergency response in India.

> ⚠️ **Academic Project** — This is a decision support system for academic demonstration. It is NOT for official emergency dispatch.

---

## Earth Review

[Five-minute demonstration and viva guide](docs/VIVA_DEMO.md)

[Run the offline Rishikesh example, compare Sentinel-2 dates and review building pairs](docs/EARTH_REVIEW.md). Includes model results and limitations.

## Features

- 🛰️ **Satellite Image Analysis** — Upload and process satellite/SAR imagery with U-Net flood segmentation
- 🌊 **AI Flood Detection** — PyTorch U-Net model for flood extent mapping
- 🔄 **Change Detection** — Pre/post disaster image comparison
- 🏚️ **AI Damage Assessment** — CNN-based building damage classification (4 levels)
- 📝 **NLP Intelligence** — TF-IDF + Logistic Regression for disaster report classification (10 categories)
- 📍 **Location Intelligence** — spaCy NER with India gazetteer and Nominatim geocoding
- 👥 **Population Exposure** — Census-based population exposure estimation
- 🌦️ **Weather & Alerts** — Weather monitoring and government alert integration (IMD, CWC, NDMA)
- 🏗️ **Infrastructure Mapping** — Hospitals, shelters, roads, and emergency facilities
- 🗺️ **Interactive GIS Map** — Folium-based multi-layer disaster map
- 🚨 **Emergency Priority Scoring** — Transparent rule-based scoring (9 weighted factors, max 100)
- 💡 **AI Recommendations** — Context-aware emergency response suggestions with evidence
- 📄 **Report Generation** — PDF and CSV export of disaster assessments

---

## Technology Stack

| Category | Technologies |
|----------|-------------|
| Language | Python 3.11+ |
| ML/AI | scikit-learn, PyTorch, TensorFlow |
| NLP | spaCy, TF-IDF, Logistic Regression |
| Computer Vision | OpenCV, Pillow |
| Geospatial | Rasterio, GeoPandas, Shapely, Folium, pyproj |
| Visualization | Plotly, Matplotlib |
| Dashboard | Streamlit |
| Database | SQLite |
| PDF Reports | fpdf2 |

---

## Installation

### Prerequisites
- Python 3.11 (recommended)
- pip package manager

### Setup

```bash
# 1. Clone or download the project
cd Disaster-Management-and-Assessment-System

# 2. (Optional) Create virtual environment
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Optional: download spaCy English model
python -m spacy download en_core_web_sm

# 5. Initialize database
python -c "from database.db_manager import initialize_database; initialize_database()"

# 6. (Optional) Configure API keys
copy .env.example .env
# Edit .env with your API keys
```

### Running the Application

```bash
python start.py
```

The dashboard opens at `http://localhost:8501`.

---

## Quick Start (Demo)

1. Launch the application: `python start.py`
2. Go to **Event Management** → Create a disaster event (or click **Generate Demo Data** on the Overview page)
3. The demo generates an Uttarakhand/Haldwani flood scenario with 30 reports, weather, infrastructure, and alerts
4. Navigate through each module to see analysis results
5. Click **Run assessment** on the Overview page to run the complete pipeline

---

## Project Structure

```
├── app.py                          # Streamlit entry point
├── requirements.txt                # Python dependencies
├── .env.example                    # API key template
├── .gitignore
├── README.md
├── PROJECT_STATUS.md
│
├── config/
│   └── settings.py                 # Central configuration
│
├── database/
│   └── db_manager.py               # SQLite schema + CRUD (20+ tables)
│
├── modules/
│   ├── disaster_events/            # Event management
│   ├── data_collection/            # Data source integration
│   ├── nlp/                        # NLP disaster classifier
│   ├── location_intelligence/      # Location extraction + geocoding
│   ├── satellite_analysis/         # Satellite image processing
│   ├── flood_detection/            # U-Net flood model
│   ├── change_detection/           # Pre/post image comparison
│   ├── damage_assessment/          # CNN damage classifier
│   ├── population_analysis/        # Population exposure estimation
│   ├── weather_analysis/           # Weather + government alerts
│   ├── infrastructure/             # Hospitals, shelters, roads
│   ├── geospatial/                 # GIS map engine (Folium)
│   ├── emergency_priority/         # Priority scoring engine
│   ├── recommendation_engine/      # AI recommendations
│   └── orchestration/              # Pipeline orchestrator + demo data
│
├── dashboard/
│   └── pages/                      # 17 Streamlit dashboard pages
│
├── tests/
│   └── test_system.py              # Comprehensive test suite
│
├── docs/                           # Documentation
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── DATA_SOURCES.md
│   ├── AI_MODEL_DOCUMENTATION.md
│   ├── DATABASE_SCHEMA.md
│   ├── TESTING_REPORT.md
│   ├── LIMITATIONS.md
│   └── RUN_INSTRUCTIONS.md
│
├── ai_models/                      # Saved model checkpoints
├── data/                           # Data storage directories
└── reports/                        # Generated reports
```

---

## Running Tests

```bash
python -m pytest tests/test_system.py -v
# or
python -m unittest tests.test_system -v
```

---

## External Data Sources

| Source | Type | Access |
|--------|------|--------|
| Copernicus Data Space | Sentinel-1/2 imagery | API (free registration) |
| NASA Earthdata | Landsat imagery | API (free account) |
| ISRO Bhuvan | Indian satellite imagery | Web portal |
| IMD | Weather & warnings | Manual import |
| CWC | Flood alerts | Manual import |
| NDMA SACHET | Disaster alerts | Manual import |
| Census of India | Population | CSV download |
| WorldPop | Population grids | GeoTIFF download |
| OpenStreetMap | Infrastructure | OSMnx / Geofabrik |
| OpenWeatherMap | Weather data | API (free tier) |

See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) for details.

---

## Important Disclaimers

- All AI models are trained on **synthetic/demonstration data**. Production use requires real datasets (Sen1Floods11, xBD, CrisisNLP/HumAID).
- Population estimates use **Census 2011** data (most recent available) and are approximations.
- Satellite analysis requires valid imagery; demo mode uses placeholder analysis.
- API integrations require credentials configured in `.env` file.
- **This system is for academic demonstration only. It is NOT for official emergency management.**

---

## License

Academic Project — Not for commercial use.

---

## Acknowledgments

- Copernicus/ESA for Sentinel data access
- NASA for Earthdata services
- ISRO for Indian satellite data
- Census of India for population data
- OpenStreetMap contributors
- India Meteorological Department, Central Water Commission, NDMA
