"""
Data Collection Module - Centralized data acquisition and source management.
Handles satellite imagery, social media, weather, and infrastructure data import.
"""
import sys
import os
import csv
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import (
    SATELLITE_DATA_DIR, SOCIAL_MEDIA_DIR, WEATHER_DIR, INFRASTRUCTURE_DIR,
    COPERNICUS_CLIENT_ID, COPERNICUS_CLIENT_SECRET, OPENWEATHERMAP_API_KEY,
    TWITTER_BEARER_TOKEN, NASA_EARTHDATA_TOKEN, get_logger
)
from database.db_manager import (
    execute_query, execute_insert, insert_satellite_image,
    insert_disaster_report, insert_weather_observation,
    insert_infrastructure_asset, insert_hospital, insert_shelter,
    insert_government_alert
)

logger = get_logger(__name__)


class DataSourceManager:
    """Manages external data source registrations."""

    def register_source(self, name: str, source_type: str, url: str = "",
                        access_method: str = "Manual Import") -> int:
        query = """INSERT INTO data_sources (source_name, source_type, base_url, access_method, 
                   data_status) VALUES (?, ?, ?, ?, 'Registered')"""
        return execute_insert(query, (name, source_type, url, access_method))

    def update_source_status(self, source_id: int, status: str, timestamp: str = None):
        ts = timestamp or datetime.now().isoformat()
        execute_insert(
            "UPDATE data_sources SET data_status=?, last_successful_update=? WHERE source_id=?",
            (status, ts, source_id)
        )

    def get_all_sources(self) -> List[Dict[str, Any]]:
        return execute_query("SELECT * FROM data_sources ORDER BY created_at DESC")

    def get_source(self, source_id: int) -> Optional[Dict[str, Any]]:
        results = execute_query("SELECT * FROM data_sources WHERE source_id=?", (source_id,))
        return results[0] if results else None


class SatelliteDataCollector:
    """Handles satellite imagery acquisition and import."""

    def validate_satellite_image(self, file_path: str) -> Dict[str, Any]:
        """Validate a satellite image file."""
        result = {"is_valid": False, "file_path": file_path, "format": None, "bands": None,
                  "crs": None, "width": None, "height": None, "errors": []}
        path = Path(file_path)
        if not path.exists():
            result["errors"].append("File does not exist")
            return result
        ext = path.suffix.lower()
        if ext in ('.tif', '.tiff'):
            try:
                import rasterio
                with rasterio.open(file_path) as src:
                    result["format"] = "GeoTIFF"
                    result["bands"] = src.count
                    result["crs"] = str(src.crs) if src.crs else None
                    result["width"] = src.width
                    result["height"] = src.height
                    result["bounds"] = dict(zip(["left", "bottom", "right", "top"], src.bounds))
                    result["resolution"] = src.res
                    result["is_valid"] = True
            except ImportError:
                result["format"] = "GeoTIFF"
                result["errors"].append("rasterio not installed - limited validation")
                result["is_valid"] = True
            except Exception as e:
                result["errors"].append(f"Cannot read GeoTIFF: {e}")
        elif ext in ('.png', '.jpg', '.jpeg'):
            try:
                from PIL import Image
                img = Image.open(file_path)
                result["format"] = ext.upper().strip('.')
                result["width"], result["height"] = img.size
                result["bands"] = len(img.getbands())
                result["is_valid"] = True
                result["errors"].append("No geospatial metadata - standard image file")
            except Exception as e:
                result["errors"].append(f"Cannot read image: {e}")
        else:
            result["errors"].append(f"Unsupported format: {ext}")
        return result

    def import_local_satellite(self, file_path: str, event_id: str,
                                source_satellite: str = "Unknown",
                                acquisition_date: str = "",
                                satellite_type: str = "Unknown") -> int:
        """Import a local satellite image file."""
        validation = self.validate_satellite_image(file_path)
        if not validation["is_valid"]:
            raise ValueError(f"Invalid image: {validation['errors']}")

        # Copy to satellite data directory
        dest_dir = SATELLITE_DATA_DIR / event_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / Path(file_path).name

        import shutil
        if str(Path(file_path).resolve()) != str(dest_path.resolve()):
            shutil.copy2(file_path, dest_path)

        img_data = {
            "event_id": event_id,
            "source_satellite": source_satellite,
            "satellite_type": satellite_type,
            "acquisition_date": acquisition_date or datetime.now().strftime("%Y-%m-%d"),
            "file_path": str(dest_path),
            "file_name": Path(file_path).name,
            "image_type": validation["format"],
            "bands": str(validation.get("bands", "")),
            "resolution": str(validation.get("resolution", "")),
            "crs": validation.get("crs", ""),
            "width": validation.get("width"),
            "height": validation.get("height"),
            "bounds_geojson": validation.get("bounds"),
            "verification_status": "Imported",
        }
        image_id = insert_satellite_image(img_data)
        logger.info(f"Imported satellite image {image_id} for event {event_id}")
        return image_id

    def search_copernicus(self, bbox: tuple, date_range: tuple,
                          satellite: str = "Sentinel-1") -> List[Dict]:
        """Search Copernicus for satellite imagery. Requires credentials."""
        if not COPERNICUS_CLIENT_ID or not COPERNICUS_CLIENT_SECRET:
            return [{
                "status": "credentials_required",
                "message": "Copernicus Data Space credentials required. "
                           "Register at https://dataspace.copernicus.eu/ and set "
                           "COPERNICUS_CLIENT_ID and COPERNICUS_CLIENT_SECRET in .env",
                "search_params": {"bbox": bbox, "date_range": date_range, "satellite": satellite}
            }]
        try:
            import requests
            # Copernicus OData catalog search
            token_url = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
            token_resp = requests.post(token_url, data={
                "grant_type": "client_credentials",
                "client_id": COPERNICUS_CLIENT_ID,
                "client_secret": COPERNICUS_CLIENT_SECRET,
            }, timeout=30)
            if token_resp.status_code != 200:
                return [{"status": "auth_failed", "message": "Authentication failed"}]
            access_token = token_resp.json().get("access_token")
            collection = "SENTINEL-1" if "1" in satellite else "SENTINEL-2"
            search_url = f"https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
            params = {
                "$filter": (f"Collection/Name eq '{collection}' and "
                           f"OData.CSC.Intersects(area=geography'SRID=4326;POLYGON(("
                           f"{bbox[0]} {bbox[1]},{bbox[2]} {bbox[1]},{bbox[2]} {bbox[3]},"
                           f"{bbox[0]} {bbox[3]},{bbox[0]} {bbox[1]}))') and "
                           f"ContentDate/Start ge {date_range[0]}T00:00:00.000Z and "
                           f"ContentDate/Start le {date_range[1]}T23:59:59.999Z"),
                "$top": 10,
            }
            headers = {"Authorization": f"Bearer {access_token}"}
            resp = requests.get(search_url, params=params, headers=headers, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                return [{"id": p["Id"], "name": p["Name"], "date": p.get("ContentDate", {}).get("Start"),
                         "size": p.get("ContentLength"), "collection": collection}
                        for p in data.get("value", [])]
            return [{"status": "search_failed", "message": f"HTTP {resp.status_code}"}]
        except Exception as e:
            return [{"status": "error", "message": str(e)}]

    def search_earthdata(self, bbox: tuple, date_range: tuple) -> List[Dict]:
        """Search NASA Earthdata. Requires token."""
        if not NASA_EARTHDATA_TOKEN:
            return [{"status": "credentials_required",
                     "message": "NASA Earthdata token required. Register at https://earthdata.nasa.gov/"}]
        return [{"status": "not_implemented", "message": "Use NASA Earthdata Search directly"}]


class SocialMediaCollector:
    """Handles social media and disaster report collection."""

    def import_csv_reports(self, csv_path: str, event_id: str,
                           text_column: str = "text") -> int:
        """Import disaster reports from CSV file."""
        count = 0
        with open(csv_path, 'r', encoding='utf-8', errors='replace') as f:
            reader = csv.DictReader(f)
            for row in reader:
                text = row.get(text_column, "")
                if not text.strip():
                    continue
                report_data = {
                    "event_id": event_id,
                    "source_type": "CSV Import",
                    "source_name": Path(csv_path).name,
                    "original_text": text,
                    "cleaned_text": text.strip(),
                    "report_timestamp": row.get("timestamp", row.get("date", "")),
                    "author": row.get("author", row.get("user", "")),
                    "data_verification_status": "Unverified Public Report",
                }
                insert_disaster_report(report_data)
                count += 1
        logger.info(f"Imported {count} reports from {csv_path} for event {event_id}")
        return count

    def add_manual_report(self, text: str, event_id: str,
                          source: str = "Manual Entry") -> int:
        """Add a single manual report."""
        report_data = {
            "event_id": event_id,
            "source_type": "Manual Entry",
            "source_name": source,
            "original_text": text,
            "cleaned_text": text.strip(),
            "report_timestamp": datetime.now().isoformat(),
            "data_verification_status": "Unverified Public Report",
        }
        return insert_disaster_report(report_data)

    def import_twitter_data(self, query: str, event_id: str, count: int = 100) -> int:
        """Import Twitter/X data. Requires API access."""
        if not TWITTER_BEARER_TOKEN:
            logger.warning("Twitter API not configured. Set TWITTER_BEARER_TOKEN in .env")
            return 0
        try:
            import requests
            url = "https://api.twitter.com/2/tweets/search/recent"
            headers = {"Authorization": f"Bearer {TWITTER_BEARER_TOKEN}"}
            params = {"query": query, "max_results": min(count, 100),
                      "tweet.fields": "created_at,author_id,text"}
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            if resp.status_code != 200:
                logger.warning(f"Twitter API error: {resp.status_code}")
                return 0
            imported = 0
            for tweet in resp.json().get("data", []):
                report_data = {
                    "event_id": event_id,
                    "source_type": "Twitter/X API",
                    "source_name": "Twitter",
                    "original_text": tweet.get("text", ""),
                    "cleaned_text": tweet.get("text", "").strip(),
                    "report_timestamp": tweet.get("created_at", ""),
                    "author": tweet.get("author_id", ""),
                    "data_verification_status": "Unverified Public Report",
                }
                insert_disaster_report(report_data)
                imported += 1
            return imported
        except Exception as e:
            logger.error(f"Twitter import failed: {e}")
            return 0


class WeatherCollector:
    """Handles weather data collection."""

    def fetch_openweathermap(self, lat: float, lon: float) -> Dict[str, Any]:
        """Fetch weather from OpenWeatherMap API."""
        if not OPENWEATHERMAP_API_KEY:
            return {"status": "unavailable",
                    "message": "OpenWeatherMap API key required. Get free key at https://openweathermap.org/api"}
        try:
            import requests
            url = f"https://api.openweathermap.org/data/2.5/weather"
            params = {"lat": lat, "lon": lon, "appid": OPENWEATHERMAP_API_KEY, "units": "metric"}
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "status": "live",
                    "temperature_c": data["main"]["temp"],
                    "humidity_percent": data["main"]["humidity"],
                    "wind_speed_kmh": data["wind"]["speed"] * 3.6,
                    "weather_condition": data["weather"][0]["description"],
                    "rainfall_mm": data.get("rain", {}).get("1h", 0),
                    "data_source": "OpenWeatherMap API",
                }
            return {"status": "error", "message": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def import_weather_csv(self, csv_path: str, event_id: str) -> int:
        """Import weather data from CSV."""
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                weather_data = {
                    "event_id": event_id,
                    "location_name": row.get("location", ""),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "observation_timestamp": row.get("timestamp", ""),
                    "temperature_c": float(row["temperature"]) if row.get("temperature") else None,
                    "humidity_percent": float(row["humidity"]) if row.get("humidity") else None,
                    "rainfall_mm": float(row["rainfall"]) if row.get("rainfall") else None,
                    "wind_speed_kmh": float(row["wind_speed"]) if row.get("wind_speed") else None,
                    "weather_condition": row.get("condition", ""),
                    "data_source": "CSV Import",
                    "data_status": "Imported",
                }
                insert_weather_observation(weather_data)
                count += 1
        return count

    def import_manual_weather(self, data: Dict[str, Any], event_id: str) -> int:
        """Import manually entered weather data."""
        data["event_id"] = event_id
        data.setdefault("data_source", "Manual Entry")
        data.setdefault("data_status", "Manually Imported")
        data.setdefault("observation_timestamp", datetime.now().isoformat())
        return insert_weather_observation(data)


class InfrastructureCollector:
    """Handles infrastructure data import."""

    def import_infrastructure_csv(self, csv_path: str, event_id: str) -> int:
        """Import infrastructure from CSV."""
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                asset_data = {
                    "event_id": event_id,
                    "asset_type": row.get("type", "Unknown"),
                    "asset_name": row.get("name", ""),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""),
                    "district": row.get("district", ""),
                    "address": row.get("address", ""),
                    "data_source": "CSV Import",
                }
                insert_infrastructure_asset(asset_data)
                count += 1
        return count

    def import_hospitals_csv(self, csv_path: str, event_id: str) -> int:
        """Import hospitals from CSV."""
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                hospital_data = {
                    "event_id": event_id,
                    "hospital_name": row.get("name", ""),
                    "hospital_type": row.get("type", "General"),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""),
                    "district": row.get("district", ""),
                    "address": row.get("address", ""),
                    "phone": row.get("phone", ""),
                    "beds": int(row["beds"]) if row.get("beds") else None,
                    "data_source": "CSV Import",
                }
                insert_hospital(hospital_data)
                count += 1
        return count

    def import_shelters_csv(self, csv_path: str, event_id: str) -> int:
        """Import shelters from CSV."""
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                shelter_data = {
                    "event_id": event_id,
                    "shelter_name": row.get("name", ""),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""),
                    "district": row.get("district", ""),
                    "capacity": int(row["capacity"]) if row.get("capacity") else None,
                    "contact_info": row.get("contact", ""),
                    "shelter_type": row.get("type", ""),
                    "verification_status": "Unverified",
                    "data_source": "CSV Import",
                }
                insert_shelter(shelter_data)
                count += 1
        return count
