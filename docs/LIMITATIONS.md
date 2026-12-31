# Known Limitations

Honest documentation of all system limitations for academic transparency.

---

## 1. AI Model Limitations

### Synthetic Training Data
All AI models are trained on **synthetically generated demonstration data**, not real-world datasets.

| Model | Demo Data | Required for Production |
|-------|-----------|----------------------|
| NLP Classifier | 180+ built-in samples | CrisisNLP or HumAID (10,000+ real tweets) |
| Flood U-Net | Synthetic SAR patterns | Sen1Floods11 (real Sentinel-1 flood imagery) |
| Damage CNN | Synthetic colored images | xBD (real pre/post satellite damage imagery) |

**Impact**: Model accuracy on real disaster data will be significantly lower than on demo data. Models demonstrate the architecture and pipeline — not production-level performance.

### NLP Limitations
- English language only (India has 20+ official languages)
- Bag-of-words approach (TF-IDF) — no semantic understanding
- Cannot understand sarcasm, context, or implicit references
- Cannot process images or videos embedded in social media posts
- No multi-lingual support for Hindi, Marathi, Bengali, etc.

### Flood Detection Limitations
- Single-channel input (real SAR has VV+VH polarizations)
- Cannot distinguish flood water from permanent water bodies (rivers, lakes)
- Fixed input size (256×256) — real satellite imagery is much larger
- No terrain or elevation awareness
- No temporal analysis (single image only)

### Damage Assessment Limitations
- Trained on synthetic patterns — cannot reliably assess real structural damage
- Requires clear overhead imagery
- Cannot assess internal/structural damage from exterior images
- No multi-temporal comparison

---

## 2. Data Limitations

### Population Data
- Uses **Census 2011** data (most recent Indian Census available)
- Current population (2024) differs significantly in growing cities
- Population exposure is an **approximation** based on density, not individual tracking
- Cannot account for population displacement already in progress
- Rural population distribution may be highly inaccurate

### Satellite Imagery
- Requires valid API credentials for real satellite data download
- Without credentials, the system operates in demo/manual-upload mode only
- Satellite imagery is not real-time — typically 1-5 day revisit time
- Cloud cover affects optical imagery (Sentinel-2, Landsat)
- SAR imagery requires specialized interpretation

### Weather Data
- OpenWeatherMap free tier has rate limits (60 calls/min)
- IMD and CWC data must be manually imported (no public API)
- Demo mode uses pre-configured weather profiles, not real observations
- Weather data is point-based, not spatial field data

### Infrastructure Data
- OpenStreetMap data quality varies significantly by region
- Rural areas may have incomplete hospital/school/road mapping
- Building footprints may be outdated or missing
- Road blockage status is based on reports, not real-time sensing

### Emergency Shelters
- No comprehensive verified shelter database for India exists in this system
- System does NOT automatically classify schools/halls as operational shelters
- Shelter verification status defaults to "Unverified"
- Capacity and contact information may not be available

---

## 3. System Architecture Limitations

### No Real-Time Processing
- Data is refreshed on user action (button click), not streaming
- No WebSocket or push notification for new data
- Suitable for academic demonstration, not operational emergency management

### SQLite Database
- Single-file database — not suitable for concurrent multi-user access
- No built-in backup/recovery mechanism
- Limited to local deployment

### No User Authentication
- No login system or role-based access control
- Not suitable for multi-user deployment without authentication layer

### Single Machine Deployment
- Runs on a single machine (Streamlit + SQLite)
- No distributed processing for large satellite images
- Model inference is CPU-based (can be slow for large images)

---

## 4. External Service Limitations

### API Dependencies
- Copernicus, NASA Earthdata, OpenWeatherMap require free registration
- Twitter/X API is **NOT free** — requires paid developer account
- Government portals (IMD, CWC, NDMA) do not provide public APIs
- API rate limits may restrict data collection volume

### Geocoding
- Uses Nominatim (OpenStreetMap) with rate limiting (1 request/second)
- Some Indian village names may not resolve correctly
- Ambiguous place names may return wrong locations
- Offline gazetteer covers only ~60 major Indian disaster-prone locations

---

## 5. Accuracy and Reliability Disclaimers

- **All AI predictions are labeled as "AI Generated Prediction"**
- **All demo data is labeled as "Simulated Demonstration Data"**
- Population exposure estimates are approximations with documented methodology
- Priority scores are rule-based heuristics, not validated against real outcomes
- Recommendations are decision support suggestions — **NOT official instructions**
- The system cannot replace trained emergency management professionals
- No liability for decisions made based on system outputs

---

## 6. What Would Be Needed for Production

1. Real training datasets (Sen1Floods11, xBD, CrisisNLP)
2. Multi-lingual NLP support (Hindi, regional languages)
3. PostgreSQL/PostGIS database for concurrent access
4. User authentication and role-based access
5. Real-time data ingestion pipeline
6. Cloud deployment (AWS/GCP/Azure)
7. GPU for model inference
8. Validated against historical disaster outcomes
9. Official government data integration agreements
10. Compliance with Indian disaster management regulations
