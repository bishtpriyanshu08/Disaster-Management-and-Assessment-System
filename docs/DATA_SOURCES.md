# External Data Sources

Comprehensive documentation of all external data sources used by the system.

---

## 1. Satellite Imagery Sources

### Copernicus Data Space (Sentinel-1/2)
- **URL**: https://dataspace.copernicus.eu/
- **Data Type**: Sentinel-1 SAR, Sentinel-2 Optical
- **Access Method**: OAuth2 API
- **Registration**: Free registration required at https://dataspace.copernicus.eu/
- **Credentials**: Client ID + Client Secret (set `COPERNICUS_CLIENT_ID`, `COPERNICUS_CLIENT_SECRET` in `.env`)
- **Licensing**: Free and open data under Copernicus licence
- **What We Use**: Sentinel-1 SAR for flood mapping (works under clouds), Sentinel-2 for land cover
- **Resolution**: 10m (Sentinel-1 VV/VH), 10-60m (Sentinel-2)

### NASA Earthdata (Landsat)
- **URL**: https://www.earthdata.nasa.gov/
- **Data Type**: Landsat 8/9 imagery
- **Access Method**: REST API with Bearer token
- **Registration**: Free NASA Earthdata account required
- **Credentials**: Bearer token (set `NASA_EARTHDATA_TOKEN` in `.env`)
- **Licensing**: Free and open (US Government public domain)
- **What We Use**: Landsat imagery for historical analysis, land cover change
- **Resolution**: 30m

### ISRO Bhuvan
- **URL**: https://bhuvan.nrsc.gov.in/
- **Data Type**: Indian satellite imagery, GIS layers
- **Access Method**: Web portal, WMS (some products)
- **Registration**: May be required for certain products
- **Licensing**: ISRO/NRSC terms of use
- **What We Use**: Indian satellite data where accessible
- **Note**: Not all products have open API access. Some require manual download.

### ISRO Bhoonidhi
- **URL**: https://bhoonidhi.nrsc.gov.in/
- **Data Type**: Indian Remote Sensing satellite data
- **Access Method**: Web portal
- **Note**: Data procurement platform; may require official requests.

### USGS EarthExplorer
- **URL**: https://earthexplorer.usgs.gov/
- **Data Type**: Landsat, aerial imagery, historical data
- **Access Method**: Web portal + bulk download
- **Registration**: Free USGS account
- **Licensing**: Public domain

---

## 2. Weather & Disaster Alert Sources

### India Meteorological Department (IMD)
- **URL**: https://mausam.imd.gov.in/
- **Data Type**: Rainfall, cyclone, weather warnings, district forecasts
- **Access Method**: Web portal — **No public API**
- **Registration**: Not required for public information
- **What We Use**: Weather warnings, rainfall data, district-level alerts
- **Note**: Data must be manually imported. No free bulk API available.

### Central Water Commission (CWC)
- **URL**: https://ffs.india-water.gov.in/
- **Data Type**: Flood forecasting, water level data, inflow data
- **Access Method**: Web portal — **No public API**
- **What We Use**: Flood alerts, water level warnings
- **Note**: Data manually checked and imported.

### NDMA SACHET
- **URL**: https://sachet.ndma.gov.in/
- **Data Type**: National disaster alerts, early warnings
- **Access Method**: Web portal, SMS alerts
- **What We Use**: Official disaster alerts and warnings
- **Note**: No public bulk download API.

### MOSDAC (ISRO)
- **URL**: https://www.mosdac.gov.in/
- **Data Type**: Meteorological satellite data, cyclone tracking
- **Access Method**: Web portal
- **What We Use**: Weather satellite imagery, cyclone data

### OpenWeatherMap
- **URL**: https://openweathermap.org/api
- **Data Type**: Current weather, forecasts
- **Access Method**: REST API with API key
- **Registration**: Free tier (60 calls/min)
- **Credentials**: API key (set `OPENWEATHERMAP_API_KEY` in `.env`)
- **Licensing**: Free for limited use; CC BY-SA 4.0 for data
- **What We Use**: Temperature, humidity, rainfall, wind speed for disaster locations

---

## 3. Population Sources

### Census of India 2011
- **URL**: https://censusindia.gov.in/
- **Population Finder**: https://www.censusindia.gov.in/census.website/en/data/population-finder
- **Data Type**: State, district, city population data
- **Access Method**: CSV download from website
- **Registration**: Not required
- **Licensing**: Government of India open data
- **What We Use**: District/city population for exposure estimation
- **Data Year**: 2011 (most recent Census available)
- **⚠️ Limitation**: Data is from 2011. Current population may differ significantly.

### WorldPop
- **URL**: https://www.worldpop.org/
- **Data Type**: Gridded population estimates (GeoTIFF)
- **Access Method**: Direct download (GeoTIFF)
- **Registration**: Not required
- **Licensing**: CC BY 4.0
- **What We Use**: High-resolution (~100m) population density grids for India
- **Note**: Modeled estimates, not census counts. Available for multiple years.

---

## 4. Infrastructure Sources

### OpenStreetMap (via Geofabrik)
- **URL**: https://www.openstreetmap.org/ / https://download.geofabrik.de/asia/india.html
- **Data Type**: Roads, buildings, hospitals, schools, police stations, etc.
- **Access Method**: OSMnx library / Geofabrik bulk download / Overpass API
- **Registration**: Not required
- **Licensing**: ODbL (Open Database License)
- **What We Use**: Road network, hospital locations, emergency facilities, building footprints
- **Note**: Data quality varies by region. Urban areas better mapped than rural.

---

## 5. Social Media Sources

### X/Twitter API
- **URL**: https://developer.twitter.com/
- **Data Type**: Tweets, disaster-related social media posts
- **Access Method**: API v2 (Bearer token)
- **Registration**: Developer account required
- **Credentials**: Bearer token (set `TWITTER_BEARER_TOKEN` in `.env`)
- **⚠️ Important**: API access is **NOT free**. Basic tier costs apply.
- **Alternative**: The system supports CSV import of disaster report datasets (CrisisNLP, HumAID)

---

## 6. Credential Configuration

All API credentials are stored in environment variables via the `.env` file:

```
COPERNICUS_CLIENT_ID=your_id_here
COPERNICUS_CLIENT_SECRET=your_secret_here
NASA_EARTHDATA_TOKEN=your_token_here
OPENWEATHERMAP_API_KEY=your_key_here
TWITTER_BEARER_TOKEN=your_token_here
```

**Services work without credentials** using demo/simulated data or manual import mode.
