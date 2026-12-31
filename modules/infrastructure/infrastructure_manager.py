"""
Infrastructure Intelligence Manager - Roads, hospitals, shelters, emergency facilities.
"""
import sys
import math
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import get_logger
from database.db_manager import (
    insert_infrastructure_asset, insert_hospital, insert_shelter,
    execute_query, execute_insert
)

logger = get_logger(__name__)


class InfrastructureManager:
    """Manages infrastructure data including hospitals, shelters, and roads."""

    @staticmethod
    def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
        return R * 2 * math.asin(math.sqrt(a))

    def calculate_distance_km(self, lat1, lon1, lat2, lon2) -> float:
        return round(self._haversine(lat1, lon1, lat2, lon2), 2)

    def import_infrastructure_csv(self, csv_path: str, event_id: str) -> int:
        import csv
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                insert_infrastructure_asset({
                    "event_id": event_id, "asset_type": row.get("type", ""),
                    "asset_name": row.get("name", ""),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""), "district": row.get("district", ""),
                    "data_source": "CSV Import",
                })
                count += 1
        return count

    def import_hospitals_csv(self, csv_path: str, event_id: str) -> int:
        import csv
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                insert_hospital({
                    "event_id": event_id, "hospital_name": row.get("name", ""),
                    "hospital_type": row.get("type", "General"),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""), "district": row.get("district", ""),
                    "beds": int(row["beds"]) if row.get("beds") else None,
                    "data_source": "CSV Import",
                })
                count += 1
        return count

    def import_shelters_csv(self, csv_path: str, event_id: str) -> int:
        import csv
        count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                insert_shelter({
                    "event_id": event_id, "shelter_name": row.get("name", ""),
                    "latitude": float(row["latitude"]) if row.get("latitude") else None,
                    "longitude": float(row["longitude"]) if row.get("longitude") else None,
                    "state": row.get("state", ""), "district": row.get("district", ""),
                    "capacity": int(row["capacity"]) if row.get("capacity") else None,
                    "verification_status": "Unverified", "data_source": "CSV Import",
                })
                count += 1
        return count

    def create_demo_infrastructure(self, event_id: str, lat: float, lon: float,
                                    state: str, district: str) -> Dict[str, int]:
        """Create realistic demo infrastructure near location."""
        counts = {"hospitals": 0, "police_stations": 0, "fire_stations": 0, "schools": 0, "roads": 0}

        # Hospitals
        hospitals = [
            ("Sushila Tiwari Government Hospital", "Government", 200, 0.008, 0.005),
            ("B.D. Pandey District Hospital", "Government", 150, -0.012, 0.009),
            ("Haldwani Medical College", "Medical College", 300, 0.015, -0.008),
            ("Shree Balaji Hospital", "Private", 50, -0.005, 0.015),
            ("Dr. Lal Path Labs & Hospital", "Private", 30, 0.003, -0.012),
        ]
        for name, htype, beds, dlat, dlon in hospitals:
            insert_hospital({
                "event_id": event_id,
                "hospital_name": f"{name} [DEMO]",
                "hospital_type": htype,
                "latitude": lat + dlat,
                "longitude": lon + dlon,
                "state": state, "district": district,
                "beds": beds,
                "operational_status": "Unknown",
                "data_source": "DEMONSTRATION DATA",
                "verification_status": "Simulated Demonstration Data",
            })
            counts["hospitals"] += 1

        # Police Stations
        police = [
            ("Haldwani Kotwali Police Station", 0.004, -0.003),
            ("Kathgodam Police Station", 0.055, 0.015),
            ("City Police Station Haldwani", -0.008, 0.007),
        ]
        for name, dlat, dlon in police:
            insert_infrastructure_asset({
                "event_id": event_id, "asset_type": "Police Station",
                "asset_name": f"{name} [DEMO]",
                "latitude": lat + dlat, "longitude": lon + dlon,
                "state": state, "district": district,
                "data_source": "DEMONSTRATION DATA",
                "verification_status": "Simulated Demonstration Data",
            })
            counts["police_stations"] += 1

        # Fire Stations
        fire = [
            ("Haldwani Fire Station", 0.006, 0.002),
            ("Nainital Fire Service", 0.16, -0.06),
        ]
        for name, dlat, dlon in fire:
            insert_infrastructure_asset({
                "event_id": event_id, "asset_type": "Fire Station",
                "asset_name": f"{name} [DEMO]",
                "latitude": lat + dlat, "longitude": lon + dlon,
                "state": state, "district": district,
                "data_source": "DEMONSTRATION DATA",
                "verification_status": "Simulated Demonstration Data",
            })
            counts["fire_stations"] += 1

        # Schools
        schools = [
            ("Government Inter College Haldwani", 0.003, 0.004),
            ("Kendriya Vidyalaya Haldwani", -0.007, 0.011),
            ("St. Joseph's School", 0.009, -0.005),
            ("DAV Public School Haldwani", -0.004, -0.008),
            ("Birla Vidya Mandir", 0.012, 0.003),
        ]
        for name, dlat, dlon in schools:
            insert_infrastructure_asset({
                "event_id": event_id, "asset_type": "School",
                "asset_name": f"{name} [DEMO]",
                "latitude": lat + dlat, "longitude": lon + dlon,
                "state": state, "district": district,
                "data_source": "DEMONSTRATION DATA",
                "verification_status": "Simulated Demonstration Data",
            })
            counts["schools"] += 1

        # Roads
        roads = [
            ("NH9 (National Highway 9)", "Highway", 0.0, 0.0, 0.1, 0.0, 15.0),
            ("Haldwani-Nainital Road", "State Highway", 0.0, 0.0, 0.16, -0.06, 20.0),
            ("Haldwani-Kathgodam Road", "District Road", 0.0, 0.0, 0.055, 0.015, 7.0),
            ("Ranibagh-Haldwani Road", "District Road", -0.07, -0.03, 0.0, 0.0, 8.0),
            ("Lalkuan Road", "Local Road", 0.0, 0.0, -0.11, 0.03, 12.0),
        ]
        for name, rtype, slat, slon, elat, elon, length in roads:
            execute_insert(
                """INSERT INTO road_network (event_id, road_name, road_type, start_lat, start_lon,
                   end_lat, end_lon, length_km, road_condition, data_source, verification_status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (event_id, f"{name} [DEMO]", rtype,
                 lat + slat, lon + slon, lat + elat, lon + elon,
                 length, "Unknown", "DEMONSTRATION DATA", "Simulated Demonstration Data")
            )
            counts["roads"] += 1

        logger.info(f"Created demo infrastructure for {event_id}: {counts}")
        return counts

    def create_demo_shelters(self, event_id: str, state: str, district: str,
                              lat: float = 29.2183, lon: float = 79.5130) -> List[int]:
        """Create demo shelter data. Marked as UNVERIFIED."""
        shelters = [
            ("Community Hall Haldwani", 300, 0.005, 0.003, "Community Hall"),
            ("Government School Gymnasium", 200, -0.01, 0.008, "School Building"),
            ("ITI Campus Shelter", 150, 0.012, -0.006, "Educational Institution"),
        ]
        ids = []
        for name, cap, dlat, dlon, stype in shelters:
            sid = insert_shelter({
                "event_id": event_id,
                "shelter_name": f"{name} [DEMO - UNVERIFIED]",
                "latitude": lat + dlat, "longitude": lon + dlon,
                "state": state, "district": district,
                "capacity": cap,
                "shelter_type": stype,
                "operational_status": "Unverified",
                "data_source": "DEMONSTRATION DATA",
                "verification_status": "Unverified - Not confirmed as operational shelter",
            })
            ids.append(sid)
        return ids

    def find_nearby_hospitals(self, lat: float, lon: float,
                               radius_km: float = 50, event_id: str = None) -> List[Dict]:
        """Find hospitals near a location."""
        if event_id:
            hospitals = execute_query("SELECT * FROM hospitals WHERE event_id=?", (event_id,))
        else:
            hospitals = execute_query("SELECT * FROM hospitals")
        nearby = []
        for h in hospitals:
            if h.get("latitude") and h.get("longitude"):
                dist = self._haversine(lat, lon, h["latitude"], h["longitude"])
                if dist <= radius_km:
                    nearby.append({**h, "distance_km": round(dist, 2)})
        nearby.sort(key=lambda x: x["distance_km"])
        return nearby

    def find_nearby_shelters(self, lat: float, lon: float,
                              radius_km: float = 50, event_id: str = None) -> List[Dict]:
        """Find shelters near a location."""
        if event_id:
            shelters = execute_query("SELECT * FROM shelters WHERE event_id=?", (event_id,))
        else:
            shelters = execute_query("SELECT * FROM shelters")
        nearby = []
        for s in shelters:
            if s.get("latitude") and s.get("longitude"):
                dist = self._haversine(lat, lon, s["latitude"], s["longitude"])
                if dist <= radius_km:
                    nearby.append({**s, "distance_km": round(dist, 2)})
        nearby.sort(key=lambda x: x["distance_km"])
        return nearby

    def find_nearby_infrastructure(self, lat: float, lon: float,
                                    radius_km: float = 50, asset_type: str = None,
                                    event_id: str = None) -> List[Dict]:
        """Find infrastructure assets near a location."""
        if event_id:
            q = "SELECT * FROM infrastructure_assets WHERE event_id=?"
            p = (event_id,)
        else:
            q = "SELECT * FROM infrastructure_assets"
            p = ()
        if asset_type:
            q += " AND asset_type=?" if "WHERE" in q else " WHERE asset_type=?"
            p += (asset_type,)
        assets = execute_query(q, p)
        nearby = []
        for a in assets:
            if a.get("latitude") and a.get("longitude"):
                dist = self._haversine(lat, lon, a["latitude"], a["longitude"])
                if dist <= radius_km:
                    nearby.append({**a, "distance_km": round(dist, 2)})
        nearby.sort(key=lambda x: x["distance_km"])
        return nearby

    def check_road_blockages(self, event_id: str) -> List[Dict]:
        """Get blocked roads for an event."""
        return execute_query(
            "SELECT * FROM road_network WHERE event_id=? AND is_blocked=1", (event_id,))

    def report_road_blockage(self, road_id: int, source: str, event_id: str = None):
        """Report a road blockage."""
        execute_insert(
            "UPDATE road_network SET is_blocked=1, blockage_source=?, road_condition='Blocked' WHERE road_id=?",
            (source, road_id))

    def get_affected_infrastructure(self, event_id: str, lat: float = None,
                                     lon: float = None, radius_km: float = 20) -> List[Dict]:
        """Get infrastructure potentially affected by disaster."""
        event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
        if not event:
            return []
        e = event[0]
        clat = lat or e.get("latitude")
        clon = lon or e.get("longitude")
        if clat is None or clon is None:
            return []
        affected = self.find_nearby_infrastructure(clat, clon, radius_km, event_id=event_id)
        # Mark as potentially affected
        for a in affected:
            execute_insert(
                "UPDATE infrastructure_assets SET potentially_affected=1 WHERE asset_id=?",
                (a["asset_id"],))
        return affected

    def get_nearest_hospital(self, lat: float, lon: float,
                              event_id: str = None) -> Optional[Dict]:
        """Find the single nearest hospital."""
        hospitals = self.find_nearby_hospitals(lat, lon, radius_km=100, event_id=event_id)
        return hospitals[0] if hospitals else None

    def get_infrastructure_summary(self, event_id: str) -> Dict[str, Any]:
        """Get infrastructure summary for event."""
        assets = execute_query(
            "SELECT asset_type, COUNT(*) as count FROM infrastructure_assets WHERE event_id=? GROUP BY asset_type",
            (event_id,))
        hospitals = execute_query("SELECT COUNT(*) as c FROM hospitals WHERE event_id=?", (event_id,))
        shelters = execute_query("SELECT COUNT(*) as c FROM shelters WHERE event_id=?", (event_id,))
        roads = execute_query("SELECT COUNT(*) as c FROM road_network WHERE event_id=?", (event_id,))
        blocked = execute_query("SELECT COUNT(*) as c FROM road_network WHERE event_id=? AND is_blocked=1", (event_id,))

        return {
            "infrastructure_by_type": {a["asset_type"]: a["count"] for a in assets},
            "hospitals": hospitals[0]["c"] if hospitals else 0,
            "shelters": shelters[0]["c"] if shelters else 0,
            "roads": roads[0]["c"] if roads else 0,
            "blocked_roads": blocked[0]["c"] if blocked else 0,
        }
