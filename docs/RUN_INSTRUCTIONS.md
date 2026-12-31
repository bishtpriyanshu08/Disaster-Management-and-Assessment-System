# Run Instructions

Step-by-step instructions for setting up and running the AI Disaster Intelligence System.

---

## Prerequisites

- **Python**: 3.9 or later (tested with Python 3.9.13)
- **Operating System**: Windows 10/11 (also works on Linux/macOS)
- **Disk Space**: ~2 GB (for dependencies + model checkpoints)
- **RAM**: 4 GB minimum, 8 GB recommended

---

## Step 1: Navigate to Project Directory

```bash
cd "c:\Users\Hp\Desktop\Disaster Management and Assisment system"
```

---

## Step 2: Create Virtual Environment (Recommended)

```bash
# Create virtual environment
python -m venv venv

# Activate it (Windows)
venv\Scripts\activate

# Activate it (Linux/macOS)
# source venv/bin/activate
```

---

## Step 3: Install Python Dependencies

```bash
pip install -r requirements.txt
```

This installs: numpy, pandas, scikit-learn, torch, torchvision, spacy, opencv-python-headless, Pillow, rasterio, geopandas, shapely, folium, plotly, matplotlib, streamlit, streamlit-folium, fpdf2, requests, python-dotenv, tqdm, and more.

---

## Step 4: Download spaCy English Model

```bash
python -m spacy download en_core_web_sm
```

This is required for the Location Intelligence module (Named Entity Recognition).

---

## Step 5: Initialize Database

```bash
python -c "from database.db_manager import initialize_database; initialize_database()"
```

This creates `database/disaster.db` with all 20+ tables.

---

## Step 6: Configure API Keys (Optional)

```bash
# Copy the example file
copy .env.example .env
```

Edit `.env` and add your API keys:
```
COPERNICUS_CLIENT_ID=your_id
COPERNICUS_CLIENT_SECRET=your_secret
NASA_EARTHDATA_TOKEN=your_token
OPENWEATHERMAP_API_KEY=your_key
TWITTER_BEARER_TOKEN=your_token
```

> **Note**: The system works without API keys using demo/simulated data.

---

## Step 7: Run the Application

```bash
streamlit run app.py
```

The dashboard opens at **http://localhost:8501**.

---

## Step 8: Generate Demo Data

1. Open the application in your browser
2. Go to **Event Management** page
3. Click **"Generate Demo Data"**, OR:
4. Go to **Disaster Overview** and click **"Generate Demo Data"**

This creates a complete Uttarakhand/Haldwani flood scenario with:
- 30 disaster reports
- Weather observations
- 3 government alerts
- Hospitals, shelters, roads
- NLP analysis
- Population data
- Priority calculation
- AI recommendations

---

## Step 9: Run Full Assessment

1. Select the demo event from the sidebar
2. On the **Disaster Overview** page, click **"Run Full Assessment"**
3. This runs the complete pipeline through all modules

---

## Step 10: Train AI Models (Optional)

Go to **AI Model Center** page and train each model:

1. **NLP Classifier**: Click "Train NLP Model" (takes ~2-5 seconds)
2. **Flood U-Net**: Click "Train Flood Model" (takes ~1-5 minutes depending on epochs)
3. **Damage CNN**: Click "Train Damage Model" (takes ~1-3 minutes)

Models are saved to `ai_models/` and loaded from checkpoints on subsequent runs.

---

## Running Tests

```bash
# Full test suite
python -m pytest tests/test_system.py -v

# Using unittest
python -m unittest tests.test_system -v
```

Tests use a separate `tests/disaster_test.db` database (automatically cleaned up).

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'xxx'"
Install the missing package: `pip install xxx`

### "OSError: [E050] Can't find model 'en_core_web_sm'"
Run: `python -m spacy download en_core_web_sm`

### Database errors
Reinitialize: `python -c "from database.db_manager import initialize_database; initialize_database()"`

### Streamlit port conflict
Use a different port: `streamlit run app.py --server.port 8502`

### PyTorch/CUDA issues
The system uses CPU by default. No GPU required. If PyTorch installation fails, try:
```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

### "EPERM" or permission errors on Windows
Run your terminal as Administrator, or ensure the project folder has write permissions.
