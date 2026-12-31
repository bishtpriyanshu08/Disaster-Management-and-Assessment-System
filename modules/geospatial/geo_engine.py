"""
GIS/Geospatial Engine - Central geographical intelligence using Folium maps.
"""
import sys
import math
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import INDIA_BOUNDS, get_logger
from database.db_manager import execute_query

logger = get_logger(__name__)

try:
    import folium
    from folium.plugins import MarkerCluster, HeatMap
    FOLIUM_AVAILABLE = True
except ImportError:
    FOLIUM_AVAILABLE = False
    logger.warning("Folium not installed. Map features unavailable.")


class GeoEngine:
    """Central geographical intelligence module."""

    def create_base_map(self, center_lat: float = 22.0, center_lon: float = 78.0,
                         zoom: int = 5) -> 'folium.Map':
        if not FOLIUM_AVAILABLE:
            raise RuntimeError("Folium not installed")
        m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom,
                       tiles="OpenStreetMap")
        return m

    def add_disaster_boundary(self, map_obj, boundary_geojson, event_id: str = ""):
        """Add disaster boundary polygon to map."""
        if boundary_geojson:
            if isinstance(boundary_geojson, str):
                boundary_geojson = json.loads(boundary_geojson)
            folium.GeoJson(
                boundary_geojson,
                name="Disaster Boundary",
                style_function=lambda x: {"fillColor": "red", "color": "red",
                                           "weight": 2, "fillOpacity": 0.2},
                tooltip=f"Disaster Boundary - {event_id}"
            ).add_to(map_obj)
        return map_obj

    def add_report_locations(self, map_obj, locations: List[Dict],
                              event_id: str = ""):
        """Add report locations with color-coded markers."""
        fg = folium.FeatureGroup(name="Disaster Reports")
        color_map = {
            "Rescue Required": "red",
            "Medical Emergency": "orange",
            "Road Blockage": "darkred",
            "Infrastructure Damage": "purple",
            "Flood": "blue",
            "Earthquake": "gray",
            "Landslide": "brown" if hasattr(folium, '_version') else "beige",
            "Fire": "red",
            "Cyclone": "darkblue",
            "Normal": "green",
        }
        for loc in locations:
            lat = loc.get("latitude")
            lon = loc.get("longitude")
            if lat is None or lon is None:
                continue
            category = loc.get("emergency_category") or loc.get("predicted_category") or "General"
            color = color_map.get(category, "blue")
            popup_html = (f"<b>{loc.get('location_name', loc.get('name', 'Report'))}</b><br>"
                         f"Category: {category}<br>"
                         f"Confidence: {loc.get('confidence_score', 'N/A')}")
            folium.Marker(
                [lat, lon], popup=popup_html,
                icon=folium.Icon(color=color, icon="info-sign"),
                tooltip=loc.get("location_name", category)
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_hospitals_layer(self, map_obj, hospitals: List[Dict]):
        """Add hospital markers."""
        fg = folium.FeatureGroup(name="Hospitals")
        for h in hospitals:
            lat, lon = h.get("latitude"), h.get("longitude")
            if lat is None or lon is None:
                continue
            popup = (f"<b>🏥 {h.get('hospital_name', 'Hospital')}</b><br>"
                    f"Type: {h.get('hospital_type', 'N/A')}<br>"
                    f"Beds: {h.get('beds', 'N/A')}<br>"
                    f"Distance: {h.get('distance_km', 'N/A')} km")
            folium.Marker(
                [lat, lon], popup=popup,
                icon=folium.Icon(color="green", icon="plus-sign"),
                tooltip=h.get("hospital_name", "Hospital")
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_shelters_layer(self, map_obj, shelters: List[Dict]):
        """Add shelter markers."""
        fg = folium.FeatureGroup(name="Shelters")
        for s in shelters:
            lat, lon = s.get("latitude"), s.get("longitude")
            if lat is None or lon is None:
                continue
            status = s.get("verification_status", "Unverified")
            color = "lightgreen" if "Verified" in status else "lightgray"
            popup = (f"<b>🏠 {s.get('shelter_name', 'Shelter')}</b><br>"
                    f"Capacity: {s.get('capacity', 'N/A')}<br>"
                    f"Status: {status}")
            folium.Marker(
                [lat, lon], popup=popup,
                icon=folium.Icon(color=color, icon="home"),
                tooltip=s.get("shelter_name", "Shelter")
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_infrastructure_layer(self, map_obj, assets: List[Dict],
                                  layer_name: str = "Infrastructure"):
        """Add infrastructure markers."""
        fg = folium.FeatureGroup(name=layer_name)
        icon_map = {
            "Police Station": ("blue", "star"),
            "Fire Station": ("red", "fire"),
            "School": ("purple", "book" if hasattr(folium, '_version') else "info-sign"),
        }
        for a in assets:
            lat, lon = a.get("latitude"), a.get("longitude")
            if lat is None or lon is None:
                continue
            atype = a.get("asset_type", "")
            color, icon = icon_map.get(atype, ("gray", "info-sign"))
            popup = (f"<b>{a.get('asset_name', atype)}</b><br>"
                    f"Type: {atype}<br>"
                    f"Status: {a.get('operational_status', 'Unknown')}")
            folium.Marker(
                [lat, lon], popup=popup,
                icon=folium.Icon(color=color, icon=icon),
                tooltip=a.get("asset_name", atype)
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_road_network(self, map_obj, roads: List[Dict]):
        """Add road network with blockage status."""
        fg = folium.FeatureGroup(name="Road Network")
        for r in roads:
            slat = r.get("start_lat")
            slon = r.get("start_lon")
            elat = r.get("end_lat")
            elon = r.get("end_lon")
            if None in (slat, slon, elat, elon):
                continue
            blocked = r.get("is_blocked", 0)
            color = "red" if blocked else "green"
            weight = 4 if blocked else 2
            popup = (f"<b>{r.get('road_name', 'Road')}</b><br>"
                    f"Type: {r.get('road_type', 'N/A')}<br>"
                    f"Status: {'⛔ BLOCKED' if blocked else '✅ Open/Unknown'}<br>"
                    f"Length: {r.get('length_km', 'N/A')} km")
            folium.PolyLine(
                [(slat, slon), (elat, elon)],
                color=color, weight=weight, popup=popup,
                tooltip=r.get("road_name", "Road")
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_priority_locations(self, map_obj, priorities: List[Dict]):
        """Add priority location markers sized by severity."""
        fg = folium.FeatureGroup(name="Priority Locations")
        size_map = {"Critical": 20, "High": 15, "Medium": 10, "Low": 7}
        color_map = {"Critical": "red", "High": "orange", "Medium": "yellow", "Low": "green"}
        for p in priorities:
            lat, lon = p.get("latitude"), p.get("longitude")
            if lat is None or lon is None:
                continue
            level = p.get("priority_level", "Medium")
            radius = size_map.get(level, 10)
            color = color_map.get(level, "blue")
            popup = (f"<b>🚨 {p.get('location_name', 'Location')}</b><br>"
                    f"Priority: {level}<br>"
                    f"Score: {p.get('priority_score', 'N/A')}<br>"
                    f"Rescue Reports: {p.get('rescue_reports_count', 0)}<br>"
                    f"Medical Reports: {p.get('medical_reports_count', 0)}")
            folium.CircleMarker(
                [lat, lon], radius=radius, color=color, fill=True,
                fill_color=color, fill_opacity=0.7, popup=popup,
                tooltip=f"{level}: {p.get('location_name', '')}"
            ).add_to(fg)
        fg.add_to(map_obj)
        return map_obj

    def add_flood_extent(self, map_obj, center_lat: float, center_lon: float,
                          flood_percentage: float = 0, radius_km: float = 5):
        """Add approximate flood extent circle."""
        if flood_percentage > 0:
            fg = folium.FeatureGroup(name="Flood Extent (Approximate)")
            folium.Circle(
                [center_lat, center_lon],
                radius=radius_km * 1000 * (flood_percentage / 100) ** 0.5,
                color="blue", fill=True, fill_opacity=0.3,
                popup=f"Approx. Flood Extent: {flood_percentage:.1f}%",
                tooltip="AI-Detected Flood Area"
            ).add_to(fg)
            fg.add_to(map_obj)
        return map_obj

    def create_disaster_map(self, event_id: str) -> 'folium.Map':
        """Create comprehensive disaster map with all available layers."""
        if not FOLIUM_AVAILABLE:
            raise RuntimeError("Folium not installed")

        # Get event info
        events = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
        if not events:
            return self.create_base_map()
        event = events[0]

        lat = event.get("latitude") or 22.0
        lon = event.get("longitude") or 78.0
        m = self.create_base_map(lat, lon, zoom=11)

        # Event marker
        folium.Marker(
            [lat, lon],
            popup=f"<b>🎯 {event.get('disaster_type', 'Disaster')}</b><br>"
                  f"Event: {event_id}<br>"
                  f"Location: {event.get('city', '')}, {event.get('district', '')}<br>"
                  f"Status: {event.get('disaster_status', '')}",
            icon=folium.Icon(color="red", icon="warning-sign"),
            tooltip=f"{event_id} - {event.get('disaster_type', '')}"
        ).add_to(m)

        # Boundary
        if event.get("boundary_geojson"):
            self.add_disaster_boundary(m, event["boundary_geojson"], event_id)

        # Report locations with NLP predictions
        locations = execute_query(
            """SELECT gl.*, np.predicted_category, np.emergency_category, np.confidence_score
               FROM geographical_locations gl 
               LEFT JOIN nlp_predictions np ON gl.event_id = np.event_id
               WHERE gl.event_id=? AND gl.latitude IS NOT NULL""", (event_id,))
        if locations:
            self.add_report_locations(m, locations, event_id)

        # Hospitals
        hospitals = execute_query("SELECT * FROM hospitals WHERE event_id=?", (event_id,))
        if hospitals:
            self.add_hospitals_layer(m, hospitals)

        # Shelters
        shelters = execute_query("SELECT * FROM shelters WHERE event_id=?", (event_id,))
        if shelters:
            self.add_shelters_layer(m, shelters)

        # Infrastructure
        assets = execute_query("SELECT * FROM infrastructure_assets WHERE event_id=?", (event_id,))
        if assets:
            self.add_infrastructure_layer(m, assets)

        # Roads
        roads = execute_query("SELECT * FROM road_network WHERE event_id=?", (event_id,))
        if roads:
            self.add_road_network(m, roads)

        # Priorities
        priorities = execute_query("SELECT * FROM emergency_priorities WHERE event_id=?", (event_id,))
        if priorities:
            self.add_priority_locations(m, priorities)

        # Flood extent from satellite analysis
        sat_analysis = execute_query(
            "SELECT * FROM satellite_analysis_results WHERE event_id=? ORDER BY analysis_date DESC LIMIT 1",
            (event_id,))
        if sat_analysis:
            flood_pct = sat_analysis[0].get("flooded_percentage", 0)
            self.add_flood_extent(m, lat, lon, flood_pct)

        # ISRO Bhuvan satellite tile layer
        try:
            folium.TileLayer(
                tiles="https://bhuvan-vec1.nrsc.gov.in/bhuvan/gwc/service/gmaps?layers=india3&zoom={z}&x={x}&y={y}",
                attr="ISRO Bhuvan | NRSC",
                name="🇮🇳 Bhuvan Satellite",
                overlay=True,
                control=True,
            ).add_to(m)
        except Exception:
            pass  # Bhuvan layer is optional — map works without it

        folium.LayerControl(collapsed=False).add_to(m)
        return m

    @staticmethod
    def calculate_distance(lat1, lon1, lat2, lon2) -> float:
        R = 6371
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat, dlon = lat2 - lat1, lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
        return round(R * 2 * math.asin(math.sqrt(a)), 2)

    @staticmethod
    def point_in_bounds(lat, lon, bounds_geojson) -> bool:
        if isinstance(bounds_geojson, str):
            bounds_geojson = json.loads(bounds_geojson)
        if not bounds_geojson:
            return False
        try:
            from shapely.geometry import Point, shape
            point = Point(lon, lat)
            geom = shape(bounds_geojson)
            return geom.contains(point)
        except ImportError:
            # Simple bounding box check
            if "coordinates" in bounds_geojson:
                coords = bounds_geojson["coordinates"]
                if coords:
                    flat = [c for ring in coords for c in (ring if isinstance(ring[0], list) else [ring])]
                    lons = [c[0] for c in flat]
                    lats = [c[1] for c in flat]
                    return min(lats) <= lat <= max(lats) and min(lons) <= lon <= max(lons)
            return False

    @staticmethod
    def create_buffer_zone(lat, lon, radius_km) -> Dict:
        """Create approximate circular GeoJSON polygon."""
        import math
        points = []
        for angle in range(0, 360, 10):
            rad = math.radians(angle)
            dlat = radius_km / 111.32 * math.cos(rad)
            dlon = radius_km / (111.32 * math.cos(math.radians(lat))) * math.sin(rad)
            points.append([lon + dlon, lat + dlat])
        points.append(points[0])
        return {"type": "Polygon", "coordinates": [points]}
