"""
Weather Analysis Module - Weather data processing and risk assessment.
"""
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import OPENWEATHERMAP_API_KEY, get_logger
from database.db_manager import (
    insert_weather_observation, insert_government_alert,
    execute_query, execute_insert
)

logger = get_logger(__name__)


class WeatherAnalyzer:
    """Weather and disaster risk analysis."""

    def fetch_weather(self, lat: float, lon: float) -> Dict[str, Any]:
        """Fetch current weather from OpenWeatherMap API."""
        if not OPENWEATHERMAP_API_KEY:
            import requests
            try:
                result = requests.get("https://api.open-meteo.com/v1/forecast",
                    params={"latitude": lat, "longitude": lon, "timezone": "UTC",
                            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                            "hourly":"precipitation", "past_days":1, "forecast_days":1},
                    timeout=15)
                result.raise_for_status()
                data = result.json()
                current = data["current"]
                hourly = data["hourly"]
                hour = current["time"][:13] + ":00"
                rain = hourly["precipitation"][hourly["time"].index(hour)]
                if None in (rain, current["temperature_2m"], current["wind_speed_10m"],
                            current["relative_humidity_2m"]):
                    raise ValueError("Incomplete observation")
                return dict(status="live", data_status="Model estimate · UTC",
                            temperature_c=current["temperature_2m"], wind_speed_kmh=current["wind_speed_10m"],
                            humidity_percent=current["relative_humidity_2m"], rainfall_mm=rain,
                            weather_condition=f"Precipitation for hour ending {hour} UTC",
                            observation_timestamp=current["time"]+"Z",
                            data_source="Open-Meteo · CC BY 4.0 · https://open-meteo.com/")
            except (requests.RequestException, TypeError, ValueError, LookupError):
                return {"status":"error", "message":"Open-Meteo unavailable or missing hourly data. Try again later."}
        try:
            import requests
            resp = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"lat": lat, "lon": lon, "appid": OPENWEATHERMAP_API_KEY, "units": "metric"},
                timeout=15
            )
            if resp.status_code == 200:
                d = resp.json()
                return {
                    "status": "live",
                    "temperature_c": d["main"]["temp"],
                    "humidity_percent": d["main"]["humidity"],
                    "wind_speed_kmh": round(d["wind"]["speed"] * 3.6, 1),
                    "wind_direction": d["wind"].get("deg", ""),
                    "weather_condition": d["weather"][0]["description"],
                    "rainfall_mm": d.get("rain", {}).get("1h", 0),
                    "data_source": "OpenWeatherMap API (Live)",
                }
            return {"status": "error", "message": f"HTTP {resp.status_code}"}
        except Exception:
            return {"status": "error", "message": "Weather request failed. Check provider settings."}

    def import_weather_data(self, data: Dict[str, Any], event_id: str) -> int:
        """Import weather data manually."""
        data["event_id"] = event_id
        data.setdefault("data_source", "Manual Import")
        data.setdefault("data_status", "Imported")
        data.setdefault("observation_timestamp", datetime.now().isoformat())
        return insert_weather_observation(data)

    def import_weather_csv(self, csv_path: str, event_id: str) -> int:
        """Import weather data from CSV."""
        import csv
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                data = {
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
                insert_weather_observation(data)
                count += 1
        return count

    def create_demo_weather_data(self, event_id: str, location: str = "Haldwani",
                                  disaster_type: str = "Flood",
                                  lat: float = 29.2183, lon: float = 79.5130) -> int:
        """Generate realistic demo weather data."""
        weather_profiles = {
            "Flood": {
                "temperature_c": 22.5, "humidity_percent": 95, "rainfall_mm": 185.0,
                "wind_speed_kmh": 45, "wind_direction": "SW",
                "weather_condition": "Heavy rainfall, overcast skies, continuous downpour",
            },
            "Cyclone": {
                "temperature_c": 28.0, "humidity_percent": 90, "rainfall_mm": 220.0,
                "wind_speed_kmh": 150, "wind_direction": "NE",
                "weather_condition": "Very severe cyclonic storm, extremely heavy rain",
            },
            "Landslide": {
                "temperature_c": 18.0, "humidity_percent": 92, "rainfall_mm": 120.0,
                "wind_speed_kmh": 30, "wind_direction": "SW",
                "weather_condition": "Sustained heavy rainfall, saturated soil conditions",
            },
            "Earthquake": {
                "temperature_c": 25.0, "humidity_percent": 60, "rainfall_mm": 0.0,
                "wind_speed_kmh": 10, "wind_direction": "N",
                "weather_condition": "Clear weather, no precipitation",
            },
            "Forest Fire": {
                "temperature_c": 38.0, "humidity_percent": 20, "rainfall_mm": 0.0,
                "wind_speed_kmh": 35, "wind_direction": "NW",
                "weather_condition": "Hot and dry, low humidity, strong winds",
            },
        }

        profile = weather_profiles.get(disaster_type, weather_profiles["Flood"])
        weather_data = {
            "event_id": event_id,
            "location_name": f"{location} [DEMONSTRATION DATA]",
            "latitude": lat,
            "longitude": lon,
            "observation_timestamp": datetime.now().isoformat(),
            **profile,
            "data_source": "DEMONSTRATION DATA - Simulated Weather",
            "data_status": "Simulated",
        }
        return insert_weather_observation(weather_data)

    def calculate_weather_risk(self, event_id: str) -> Dict[str, Any]:
        """Calculate weather-based risk indicator (rule-based)."""
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC",
            (event_id,))
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=? ORDER BY issued_date DESC",
            (event_id,))

        if not weather and not alerts:
            return {
                "risk_level": "Unknown",
                "factors": [],
                "description": "No weather or alert data available",
                "scoring_method": "Rule-Based Weather Risk Indicator",
            }

        risk_score = 0
        factors = []

        # Rainfall analysis
        if weather:
            latest = weather[0]
            rainfall = latest.get("rainfall_mm") or 0
            wind = latest.get("wind_speed_kmh") or 0
            humidity = latest.get("humidity_percent") or 0

            if rainfall > 200:
                risk_score += 40
                factors.append(f"Extremely heavy rainfall: {rainfall}mm (Critical)")
            elif rainfall > 100:
                risk_score += 30
                factors.append(f"Very heavy rainfall: {rainfall}mm (High)")
            elif rainfall > 50:
                risk_score += 20
                factors.append(f"Heavy rainfall: {rainfall}mm (Medium)")
            elif rainfall > 20:
                risk_score += 10
                factors.append(f"Moderate rainfall: {rainfall}mm (Low)")

            if wind > 100:
                risk_score += 25
                factors.append(f"Severe winds: {wind} km/h (Critical)")
            elif wind > 60:
                risk_score += 15
                factors.append(f"Strong winds: {wind} km/h (High)")
            elif wind > 30:
                risk_score += 8
                factors.append(f"Moderate winds: {wind} km/h")

            if humidity > 90:
                risk_score += 10
                factors.append(f"Very high humidity: {humidity}% (saturated conditions)")
            elif humidity > 75:
                risk_score += 5
                factors.append(f"High humidity: {humidity}%")

        # Government alerts
        for alert in alerts:
            severity = (alert.get("severity") or "").lower()
            if "red" in severity or "extreme" in severity:
                risk_score += 25
                factors.append(f"RED ALERT: {alert.get('title', 'Official warning')}")
            elif "orange" in severity or "severe" in severity:
                risk_score += 15
                factors.append(f"ORANGE ALERT: {alert.get('title', 'Official warning')}")
            elif "yellow" in severity:
                risk_score += 8
                factors.append(f"YELLOW ALERT: {alert.get('title', '')}")

        # Determine risk level
        if risk_score >= 60:
            risk_level = "Critical"
        elif risk_score >= 40:
            risk_level = "High"
        elif risk_score >= 20:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "factors": factors,
            "description": f"Weather risk assessment: {risk_level} (score: {risk_score}/100)",
            "scoring_method": "Rule-Based Weather Risk Indicator",
            "data_sources": ["Weather observations", "Government alerts"],
        }

    def import_government_alert(self, alert_data: Dict, event_id: str) -> int:
        """Import a government/official alert."""
        alert_data["event_id"] = event_id
        return insert_government_alert(alert_data)

    def create_demo_alerts(self, event_id: str, disaster_type: str = "Flood",
                           state: str = "Uttarakhand", district: str = "Nainital") -> List[int]:
        """Create realistic demo government alerts."""
        alerts = []
        now = datetime.now().isoformat()

        demo_alerts = [
            {
                "alert_source": "India Meteorological Department (IMD)",
                "alert_type": "Heavy Rainfall Warning",
                "severity": "Red Alert",
                "title": f"[DEMO] IMD Red Alert: Extremely Heavy Rainfall - {district}",
                "description": f"[DEMONSTRATION DATA] IMD has issued RED alert for extremely heavy rainfall "
                              f"(>200mm in 24 hours) for {district} district, {state}. All departments on high alert.",
                "affected_states": state,
                "affected_districts": district,
                "issued_date": now,
                "valid_until": now,
                "source_url": "https://mausam.imd.gov.in/",
                "verification_status": "Simulated Demonstration Data",
            },
            {
                "alert_source": "Central Water Commission (CWC)",
                "alert_type": "Flood Warning",
                "severity": "Orange Alert",
                "title": f"[DEMO] CWC Flood Warning: River Above Danger Level - {district}",
                "description": f"[DEMONSTRATION DATA] CWC reports water level in Gaula River has crossed "
                              f"danger mark at Haldwani gauge station. Flood warning for surrounding areas.",
                "affected_states": state,
                "affected_districts": district,
                "issued_date": now,
                "source_url": "https://ffs.india-water.gov.in/",
                "verification_status": "Simulated Demonstration Data",
            },
            {
                "alert_source": "National Disaster Management Authority (NDMA)",
                "alert_type": "Disaster Advisory",
                "severity": "Orange Alert",
                "title": f"[DEMO] NDMA Advisory: Flood Preparedness - {state}",
                "description": f"[DEMONSTRATION DATA] NDMA advises all state agencies to maintain heightened "
                              f"preparedness for flood emergency in {district}, {state}.",
                "affected_states": state,
                "affected_districts": district,
                "issued_date": now,
                "source_url": "https://sachet.ndma.gov.in/",
                "verification_status": "Simulated Demonstration Data",
            },
        ]

        for alert in demo_alerts:
            alert_id = self.import_government_alert(alert, event_id)
            alerts.append(alert_id)

        return alerts

    def get_weather_summary(self, event_id: str) -> Dict[str, Any]:
        """Get weather summary for an event."""
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC",
            (event_id,))
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=? ORDER BY issued_date DESC",
            (event_id,))
        risk = self.calculate_weather_risk(event_id)

        return {
            "weather_observations": weather,
            "government_alerts": alerts,
            "risk_assessment": risk,
            "total_observations": len(weather),
            "total_alerts": len(alerts),
        }

    def get_rainfall_analysis(self, event_id: str) -> Dict[str, Any]:
        """Analyse rainfall data for event."""
        weather = execute_query(
            "SELECT rainfall_mm FROM weather_observations WHERE event_id=? AND rainfall_mm IS NOT NULL",
            (event_id,))
        if not weather:
            return {"status": "No rainfall data"}
        rainfalls = [w["rainfall_mm"] for w in weather if w["rainfall_mm"] is not None]
        if not rainfalls:
            return {"status": "No rainfall data"}
        return {
            "total_mm": round(sum(rainfalls), 1),
            "max_mm": round(max(rainfalls), 1),
            "average_mm": round(sum(rainfalls) / len(rainfalls), 1),
            "observations": len(rainfalls),
            "alert_level": "Red" if max(rainfalls) > 200 else "Orange" if max(rainfalls) > 100 else "Yellow" if max(rainfalls) > 50 else "Green",
        }

    def get_alerts_summary(self, event_id: str) -> Dict[str, Any]:
        """Get alerts grouped by severity."""
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=?", (event_id,))
        by_severity = {}
        for a in alerts:
            sev = a.get("severity", "Unknown")
            by_severity.setdefault(sev, []).append(a)
        return {"total": len(alerts), "by_severity": by_severity}
