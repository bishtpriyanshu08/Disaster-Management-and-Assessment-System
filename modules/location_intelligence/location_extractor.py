"""
Location Intelligence Module - NER-based location extraction and geocoding.
Extracts geographic entities from text, resolves to coordinates, links to events.
"""
import sys
import re
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
import math

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import NOMINATIM_USER_AGENT, INDIA_BOUNDS, get_logger
from database.db_manager import execute_query, execute_insert

logger = get_logger(__name__)


# India Gazetteer: Major cities, state capitals, disaster-prone areas
INDIA_GAZETTEER = {
    # State Capitals and Major Cities
    "new delhi": {"state": "Delhi", "district": "New Delhi", "lat": 28.6139, "lon": 77.2090},
    "delhi": {"state": "Delhi", "district": "Delhi", "lat": 28.6139, "lon": 77.2090},
    "mumbai": {"state": "Maharashtra", "district": "Mumbai", "lat": 19.0760, "lon": 72.8777},
    "chennai": {"state": "Tamil Nadu", "district": "Chennai", "lat": 13.0827, "lon": 80.2707},
    "kolkata": {"state": "West Bengal", "district": "Kolkata", "lat": 22.5726, "lon": 88.3639},
    "bangalore": {"state": "Karnataka", "district": "Bangalore Urban", "lat": 12.9716, "lon": 77.5946},
    "bengaluru": {"state": "Karnataka", "district": "Bangalore Urban", "lat": 12.9716, "lon": 77.5946},
    "hyderabad": {"state": "Telangana", "district": "Hyderabad", "lat": 17.3850, "lon": 78.4867},
    "ahmedabad": {"state": "Gujarat", "district": "Ahmedabad", "lat": 23.0225, "lon": 72.5714},
    "pune": {"state": "Maharashtra", "district": "Pune", "lat": 18.5204, "lon": 73.8567},
    "jaipur": {"state": "Rajasthan", "district": "Jaipur", "lat": 26.9124, "lon": 75.7873},
    "lucknow": {"state": "Uttar Pradesh", "district": "Lucknow", "lat": 26.8467, "lon": 80.9462},
    "patna": {"state": "Bihar", "district": "Patna", "lat": 25.6093, "lon": 85.1376},
    "bhopal": {"state": "Madhya Pradesh", "district": "Bhopal", "lat": 23.2599, "lon": 77.4126},
    "bhubaneswar": {"state": "Odisha", "district": "Khordha", "lat": 20.2961, "lon": 85.8245},
    "thiruvananthapuram": {"state": "Kerala", "district": "Thiruvananthapuram", "lat": 8.5241, "lon": 76.9366},
    "guwahati": {"state": "Assam", "district": "Kamrup Metropolitan", "lat": 26.1445, "lon": 91.7362},
    "dehradun": {"state": "Uttarakhand", "district": "Dehradun", "lat": 30.3165, "lon": 78.0322},
    "shimla": {"state": "Himachal Pradesh", "district": "Shimla", "lat": 31.1048, "lon": 77.1734},
    "chandigarh": {"state": "Chandigarh", "district": "Chandigarh", "lat": 30.7333, "lon": 76.7794},
    "srinagar": {"state": "Jammu and Kashmir", "district": "Srinagar", "lat": 34.0837, "lon": 74.7973},
    "gangtok": {"state": "Sikkim", "district": "East Sikkim", "lat": 27.3389, "lon": 88.6065},
    "imphal": {"state": "Manipur", "district": "Imphal West", "lat": 24.8170, "lon": 93.9368},
    "shillong": {"state": "Meghalaya", "district": "East Khasi Hills", "lat": 25.5788, "lon": 91.8933},
    "aizawl": {"state": "Mizoram", "district": "Aizawl", "lat": 23.7271, "lon": 92.7176},
    "kohima": {"state": "Nagaland", "district": "Kohima", "lat": 25.6751, "lon": 94.1086},
    "agartala": {"state": "Tripura", "district": "West Tripura", "lat": 23.8315, "lon": 91.2868},
    "itanagar": {"state": "Arunachal Pradesh", "district": "Papum Pare", "lat": 27.0844, "lon": 93.6053},
    "ranchi": {"state": "Jharkhand", "district": "Ranchi", "lat": 23.3441, "lon": 85.3096},
    "raipur": {"state": "Chhattisgarh", "district": "Raipur", "lat": 21.2514, "lon": 81.6296},
    "panaji": {"state": "Goa", "district": "North Goa", "lat": 15.4909, "lon": 73.8278},
    "amaravati": {"state": "Andhra Pradesh", "district": "Guntur", "lat": 16.5062, "lon": 80.6480},
    "visakhapatnam": {"state": "Andhra Pradesh", "district": "Visakhapatnam", "lat": 17.6868, "lon": 83.2185},
    # Disaster-prone areas
    "haldwani": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.2183, "lon": 79.5130},
    "nainital": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.3803, "lon": 79.4636},
    "kathgodam": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.2727, "lon": 79.5247},
    "lalkuan": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.1079, "lon": 79.5416},
    "chamoli": {"state": "Uttarakhand", "district": "Chamoli", "lat": 30.4025, "lon": 79.3210},
    "joshimath": {"state": "Uttarakhand", "district": "Chamoli", "lat": 30.5550, "lon": 79.5660},
    "rishikesh": {"state": "Uttarakhand", "district": "Dehradun", "lat": 30.0869, "lon": 78.2676},
    "haridwar": {"state": "Uttarakhand", "district": "Haridwar", "lat": 29.9457, "lon": 78.1642},
    "kedarnath": {"state": "Uttarakhand", "district": "Rudraprayag", "lat": 30.7352, "lon": 79.0669},
    "badrinath": {"state": "Uttarakhand", "district": "Chamoli", "lat": 30.7433, "lon": 79.4938},
    "rudraprayag": {"state": "Uttarakhand", "district": "Rudraprayag", "lat": 30.2840, "lon": 78.9810},
    "uttarkashi": {"state": "Uttarakhand", "district": "Uttarkashi", "lat": 30.7268, "lon": 78.4354},
    "pithoragarh": {"state": "Uttarakhand", "district": "Pithoragarh", "lat": 29.5829, "lon": 80.2182},
    "mukteshwar": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.4719, "lon": 79.6499},
    "bhimtal": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.3476, "lon": 79.5581},
    "ranibagh": {"state": "Uttarakhand", "district": "Nainital", "lat": 29.2863, "lon": 79.5062},
    "wayanad": {"state": "Kerala", "district": "Wayanad", "lat": 11.6854, "lon": 76.1320},
    "munnar": {"state": "Kerala", "district": "Idukki", "lat": 10.0889, "lon": 77.0595},
    "idukki": {"state": "Kerala", "district": "Idukki", "lat": 9.8502, "lon": 76.9711},
    "kochi": {"state": "Kerala", "district": "Ernakulam", "lat": 9.9312, "lon": 76.2673},
    "kozhikode": {"state": "Kerala", "district": "Kozhikode", "lat": 11.2588, "lon": 75.7804},
    "darjeeling": {"state": "West Bengal", "district": "Darjeeling", "lat": 27.0410, "lon": 88.2663},
    "silchar": {"state": "Assam", "district": "Cachar", "lat": 24.8333, "lon": 92.7789},
    "dibrugarh": {"state": "Assam", "district": "Dibrugarh", "lat": 27.4728, "lon": 94.9120},
    "jorhat": {"state": "Assam", "district": "Jorhat", "lat": 26.7509, "lon": 94.2037},
    "kutch": {"state": "Gujarat", "district": "Kutch", "lat": 23.7337, "lon": 69.8597},
    "bhuj": {"state": "Gujarat", "district": "Kutch", "lat": 23.2420, "lon": 69.6669},
    "puri": {"state": "Odisha", "district": "Puri", "lat": 19.8135, "lon": 85.8312},
    "cuttack": {"state": "Odisha", "district": "Cuttack", "lat": 20.4625, "lon": 85.8830},
    "manali": {"state": "Himachal Pradesh", "district": "Kullu", "lat": 32.2396, "lon": 77.1887},
    "kullu": {"state": "Himachal Pradesh", "district": "Kullu", "lat": 31.9592, "lon": 77.1089},
    "kinnaur": {"state": "Himachal Pradesh", "district": "Kinnaur", "lat": 31.5833, "lon": 78.4000},
    "leh": {"state": "Ladakh", "district": "Leh", "lat": 34.1526, "lon": 77.5771},
    "varanasi": {"state": "Uttar Pradesh", "district": "Varanasi", "lat": 25.3176, "lon": 83.0064},
    "allahabad": {"state": "Uttar Pradesh", "district": "Prayagraj", "lat": 25.4358, "lon": 81.8463},
    "prayagraj": {"state": "Uttar Pradesh", "district": "Prayagraj", "lat": 25.4358, "lon": 81.8463},
    "sundarbans": {"state": "West Bengal", "district": "South 24 Parganas", "lat": 21.9497, "lon": 89.1833},
    "andaman": {"state": "Andaman and Nicobar Islands", "district": "South Andaman", "lat": 11.7401, "lon": 92.6586},
}

# Indian states for context matching
INDIAN_STATE_NAMES = {s.lower(): s for s in [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim",
    "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
    "West Bengal", "Delhi", "Jammu and Kashmir", "Ladakh",
]}


class LocationExtractor:
    """Extracts and resolves geographical locations from text."""

    def __init__(self):
        self.nlp = None
        self._last_geocode_time = 0
        self._load_spacy()

    def _load_spacy(self):
        """Load spaCy model."""
        try:
            import spacy
            try:
                self.nlp = spacy.load("en_core_web_sm")
            except OSError:
                logger.warning("spaCy model 'en_core_web_sm' not found. "
                               "Install with: python -m spacy download en_core_web_sm")
                self.nlp = None
        except ImportError:
            logger.warning("spaCy not installed. Location extraction will use gazetteer only.")
            self.nlp = None

    def extract_locations(self, text: str) -> List[Dict[str, Any]]:
        """Extract location entities from text using NER + gazetteer."""
        locations = []
        seen = set()

        # Method 1: spaCy NER
        if self.nlp:
            doc = self.nlp(text)
            for ent in doc.ents:
                if ent.label_ in ("GPE", "LOC", "FAC"):
                    name = ent.text.strip()
                    name_lower = name.lower()
                    if name_lower not in seen and len(name) > 1:
                        seen.add(name_lower)
                        locations.append({
                            "name": name,
                            "type": "NER",
                            "entity_label": ent.label_,
                            "context": text[max(0, ent.start_char - 50):ent.end_char + 50],
                        })

        # Method 2: Gazetteer matching
        text_lower = text.lower()
        for place_name, info in INDIA_GAZETTEER.items():
            if place_name in text_lower and place_name not in seen:
                # Check word boundary
                pattern = r'\b' + re.escape(place_name) + r'\b'
                if re.search(pattern, text_lower):
                    seen.add(place_name)
                    locations.append({
                        "name": place_name.title(),
                        "type": "Gazetteer",
                        "entity_label": "GPE",
                        "context": "",
                    })

        # Method 3: State name matching
        for state_lower, state_name in INDIAN_STATE_NAMES.items():
            if state_lower in text_lower and state_lower not in seen:
                pattern = r'\b' + re.escape(state_lower) + r'\b'
                if re.search(pattern, text_lower):
                    seen.add(state_lower)
                    locations.append({
                        "name": state_name,
                        "type": "State",
                        "entity_label": "GPE",
                        "context": "",
                    })

        return locations

    def resolve_location(self, location_name: str, context_state: str = None,
                         context_district: str = None) -> Dict[str, Any]:
        """Resolve a location name to coordinates."""
        name_lower = location_name.lower().strip()

        # Check gazetteer first
        if name_lower in INDIA_GAZETTEER:
            info = INDIA_GAZETTEER[name_lower]
            return {
                "name": location_name,
                "state": info["state"],
                "district": info["district"],
                "latitude": info["lat"],
                "longitude": info["lon"],
                "geocoding_status": "Resolved",
                "geocoding_source": "India Gazetteer",
                "confidence_score": 0.95,
            }

        # Check if it's a state name
        if name_lower in INDIAN_STATE_NAMES:
            state_name = INDIAN_STATE_NAMES[name_lower]
            # Find a representative point for the state
            for place, info in INDIA_GAZETTEER.items():
                if info["state"] == state_name:
                    return {
                        "name": state_name,
                        "state": state_name,
                        "district": info["district"],
                        "latitude": info["lat"],
                        "longitude": info["lon"],
                        "geocoding_status": "Resolved (State Capital)",
                        "geocoding_source": "India Gazetteer",
                        "confidence_score": 0.8,
                    }

        # Try Nominatim geocoding
        result = self.geocode_location(location_name)
        if result:
            return {
                "name": location_name,
                "state": result.get("state", context_state or ""),
                "district": result.get("district", context_district or ""),
                "latitude": result["lat"],
                "longitude": result["lon"],
                "geocoding_status": "Resolved",
                "geocoding_source": "Nominatim Geocoding",
                "confidence_score": 0.7,
                "full_address": result.get("address", ""),
            }

        return {
            "name": location_name,
            "state": context_state or "",
            "district": context_district or "",
            "latitude": None,
            "longitude": None,
            "geocoding_status": "Unresolved",
            "geocoding_source": None,
            "confidence_score": 0.0,
        }

    def geocode_location(self, place_name: str, country: str = "India") -> Optional[Dict]:
        """Geocode using Nominatim with rate limiting."""
        try:
            from geopy.geocoders import Nominatim
            from geopy.exc import GeocoderTimedOut, GeocoderServiceError

            # Rate limit: 1 request per second
            elapsed = time.time() - self._last_geocode_time
            if elapsed < 1.0:
                time.sleep(1.0 - elapsed)

            geolocator = Nominatim(user_agent=NOMINATIM_USER_AGENT, timeout=10)
            query = f"{place_name}, {country}"
            location = geolocator.geocode(query, exactly_one=True)
            self._last_geocode_time = time.time()

            if location:
                # Verify within India bounds
                lat, lon = location.latitude, location.longitude
                if (INDIA_BOUNDS["min_lat"] <= lat <= INDIA_BOUNDS["max_lat"] and
                    INDIA_BOUNDS["min_lon"] <= lon <= INDIA_BOUNDS["max_lon"]):
                    return {
                        "lat": lat,
                        "lon": lon,
                        "address": location.address,
                        "state": "",
                        "district": "",
                    }
            return None
        except ImportError:
            logger.warning("geopy not installed. Geocoding unavailable.")
            return None
        except Exception as e:
            logger.warning(f"Geocoding failed for '{place_name}': {e}")
            return None

    def process_text_locations(self, text: str, event_id: str) -> List[Dict[str, Any]]:
        """Extract, resolve, and store locations from text."""
        extracted = self.extract_locations(text)
        results = []

        # Collect state context from text
        context_state = None
        for loc in extracted:
            if loc["type"] == "State":
                context_state = loc["name"]
                break

        for loc in extracted:
            resolved = self.resolve_location(loc["name"], context_state)
            # Store in DB
            if resolved["latitude"] is not None:
                execute_insert(
                    """INSERT INTO geographical_locations 
                       (event_id, location_name, state, district, latitude, longitude,
                        location_type, geocoding_status, geocoding_source, confidence_score)
                       SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE NOT EXISTS (
                         SELECT 1 FROM geographical_locations WHERE event_id=? AND location_name=?
                         AND latitude=? AND longitude=?)""",
                    (event_id, resolved["name"], resolved.get("state", ""),
                     resolved.get("district", ""), resolved["latitude"], resolved["longitude"],
                     loc["type"], resolved["geocoding_status"],
                     resolved.get("geocoding_source", ""), resolved.get("confidence_score", 0),
                     event_id, resolved["name"], resolved["latitude"], resolved["longitude"])
                )
            results.append({**loc, **resolved})

        return results

    def process_report_locations(self, report_id: int, event_id: str) -> List[Dict[str, Any]]:
        """Process locations from a stored report."""
        reports = execute_query(
            "SELECT original_text FROM disaster_reports WHERE report_id=?", (report_id,)
        )
        if not reports:
            return []
        return self.process_text_locations(reports[0]["original_text"], event_id)

    def get_location_context(self, lat: float, lon: float) -> Dict[str, Any]:
        """Get nearby state/district context for coordinates."""
        # Find nearest gazetteer entry
        min_dist = float("inf")
        nearest = None
        for name, info in INDIA_GAZETTEER.items():
            dist = self._haversine(lat, lon, info["lat"], info["lon"])
            if dist < min_dist:
                min_dist = dist
                nearest = {"name": name.title(), **info, "distance_km": round(dist, 1)}
        return nearest or {}

    def find_nearby_locations(self, lat: float, lon: float, radius_km: float = 50) -> List[Dict]:
        """Find known locations within radius."""
        nearby = []
        for name, info in INDIA_GAZETTEER.items():
            dist = self._haversine(lat, lon, info["lat"], info["lon"])
            if dist <= radius_km:
                nearby.append({
                    "name": name.title(),
                    "state": info["state"],
                    "district": info["district"],
                    "latitude": info["lat"],
                    "longitude": info["lon"],
                    "distance_km": round(dist, 2),
                })
        nearby.sort(key=lambda x: x["distance_km"])
        return nearby

    def get_state_district_for_coordinates(self, lat: float, lon: float) -> Tuple[Optional[str], Optional[str]]:
        """Get approximate state and district for coordinates."""
        context = self.get_location_context(lat, lon)
        if context and context.get("distance_km", 999) < 100:
            return context.get("state"), context.get("district")
        return None, None

    @staticmethod
    def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two points in km."""
        R = 6371
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        return R * 2 * math.asin(math.sqrt(a))
