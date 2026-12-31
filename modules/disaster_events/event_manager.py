"""
Disaster Event Manager - Central event management for the disaster intelligence system.
"""
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import (
    DISASTER_TYPES, INDIAN_STATES, DISASTER_STATUSES,
    DATA_COLLECTION_STATUSES, get_logger
)
from database.db_manager import (
    create_disaster_event, get_disaster_event, get_all_disaster_events,
    update_disaster_event, execute_query, execute_insert, generate_event_id,
    register_dependency
)

logger = get_logger(__name__)

# Module dependency chain
MODULE_DEPENDENCIES = {
    "disaster_reports": ["nlp_predictions", "location_extraction"],
    "satellite_images": ["satellite_analysis", "change_detection"],
    "satellite_analysis": ["flood_detection", "population_exposure"],
    "flood_detection": ["population_exposure", "emergency_priority"],
    "nlp_predictions": ["emergency_priority"],
    "location_extraction": ["infrastructure_analysis", "population_exposure"],
    "weather_observations": ["emergency_priority"],
    "government_alerts": ["emergency_priority"],
    "infrastructure_assets": ["emergency_priority"],
    "population_exposure": ["emergency_priority"],
    "emergency_priority": ["recommendations"],
}


class EventManager:
    """Manages disaster events and their lifecycle."""

    def create_event(
        self,
        disaster_type: str,
        state: str,
        district: str = "",
        city: str = "",
        latitude: float = None,
        longitude: float = None,
        description: str = "",
        start_date: str = "",
        boundary_geojson: dict = None,
        status: str = "Active",
    ) -> str:
        """Create a new disaster event."""
        if disaster_type not in DISASTER_TYPES:
            logger.warning(f"Non-standard disaster type: {disaster_type}")
        if state and state not in INDIAN_STATES:
            logger.warning(f"Non-standard state name: {state}")

        event_data = {
            "disaster_type": disaster_type,
            "state": state,
            "district": district,
            "city": city,
            "latitude": latitude,
            "longitude": longitude,
            "description": description,
            "disaster_start_date": start_date or datetime.now().strftime("%Y-%m-%d"),
            "reported_date": datetime.now().isoformat(),
            "disaster_status": status,
            "data_collection_status": "Not Started",
            "boundary_geojson": boundary_geojson,
        }
        event_id = create_disaster_event(event_data)
        self.register_all_dependencies(event_id)
        logger.info(f"Created event {event_id}: {disaster_type} in {state}/{district}")
        return event_id

    def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Get a disaster event by ID."""
        return get_disaster_event(event_id)

    def list_events(self, filters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """List events with optional filters."""
        if not filters:
            return get_all_disaster_events()
        conditions = []
        params = []
        for key, value in filters.items():
            if value:
                conditions.append(f"{key} = ?")
                params.append(value)
        if conditions:
            query = f"SELECT * FROM disaster_events WHERE {' AND '.join(conditions)} ORDER BY created_at DESC"
            return execute_query(query, tuple(params))
        return get_all_disaster_events()

    def update_event(self, event_id: str, updates: Dict[str, Any]) -> bool:
        """Update a disaster event."""
        try:
            update_disaster_event(event_id, updates)
            logger.info(f"Updated event {event_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to update event {event_id}: {e}")
            return False

    def delete_event(self, event_id: str) -> bool:
        """Delete a disaster event and all associated data."""
        try:
            tables = [
                "disaster_reports", "nlp_predictions", "satellite_images",
                "satellite_analysis_results", "weather_observations",
                "government_alerts", "infrastructure_assets", "road_network",
                "hospitals", "shelters", "population_datasets",
                "population_exposure_results", "damage_assessment_results",
                "emergency_priorities", "ai_recommendations",
                "change_detection_results", "data_dependencies",
                "geographical_locations",
            ]
            for table in tables:
                execute_insert(f"DELETE FROM {table} WHERE event_id = ?", (event_id,))
            execute_insert("DELETE FROM disaster_events WHERE event_id = ?", (event_id,))
            logger.info(f"Deleted event {event_id} and all associated data")
            return True
        except Exception as e:
            logger.error(f"Failed to delete event {event_id}: {e}")
            return False

    def register_all_dependencies(self, event_id: str):
        """Register all module dependencies for an event."""
        for source, targets in MODULE_DEPENDENCIES.items():
            for target in targets:
                register_dependency(event_id, source, target)
        logger.info(f"Registered dependencies for {event_id}")

    def get_event_summary(self, event_id: str) -> Dict[str, Any]:
        """Get comprehensive summary combining all module outputs."""
        event = self.get_event(event_id)
        if not event:
            return {}

        summary = dict(event)
        summary["statistics"] = self.get_event_statistics(event_id)
        return summary

    def get_event_statistics(self, event_id: str) -> Dict[str, Any]:
        """Get counts and stats from all associated data."""
        stats = {}
        count_queries = {
            "total_reports": "SELECT COUNT(*) FROM disaster_reports WHERE event_id=?",
            "nlp_predictions": "SELECT COUNT(*) FROM nlp_predictions WHERE event_id=?",
            "satellite_images": "SELECT COUNT(*) FROM satellite_images WHERE event_id=?",
            "satellite_analyses": "SELECT COUNT(*) FROM satellite_analysis_results WHERE event_id=?",
            "weather_observations": "SELECT COUNT(*) FROM weather_observations WHERE event_id=?",
            "government_alerts": "SELECT COUNT(*) FROM government_alerts WHERE event_id=?",
            "infrastructure_assets": "SELECT COUNT(*) FROM infrastructure_assets WHERE event_id=?",
            "hospitals": "SELECT COUNT(*) FROM hospitals WHERE event_id=?",
            "shelters": "SELECT COUNT(*) FROM shelters WHERE event_id=?",
            "priorities": "SELECT COUNT(*) FROM emergency_priorities WHERE event_id=?",
            "recommendations": "SELECT COUNT(*) FROM ai_recommendations WHERE event_id=?",
            "damage_assessments": "SELECT COUNT(*) FROM damage_assessment_results WHERE event_id=?",
            "locations": "SELECT COUNT(*) FROM geographical_locations WHERE event_id=?",
            "population_datasets": "SELECT COUNT(*) FROM population_datasets WHERE event_id=?",
        }
        for key, query in count_queries.items():
            try:
                result = execute_query(query, (event_id,))
                stats[key] = list(result[0].values())[0] if result else 0
            except Exception:
                stats[key] = 0

        # Category-specific counts
        try:
            rescue = execute_query(
                "SELECT COUNT(*) FROM nlp_predictions WHERE event_id=? AND emergency_category='Rescue Required'",
                (event_id,)
            )
            stats["rescue_reports"] = list(rescue[0].values())[0] if rescue else 0

            medical = execute_query(
                "SELECT COUNT(*) FROM nlp_predictions WHERE event_id=? AND emergency_category='Medical Emergency'",
                (event_id,)
            )
            stats["medical_reports"] = list(medical[0].values())[0] if medical else 0

            blockage = execute_query(
                "SELECT COUNT(*) FROM nlp_predictions WHERE event_id=? AND emergency_category='Road Blockage'",
                (event_id,)
            )
            stats["road_blockage_reports"] = list(blockage[0].values())[0] if blockage else 0
        except Exception:
            stats["rescue_reports"] = 0
            stats["medical_reports"] = 0
            stats["road_blockage_reports"] = 0

        return stats

    def search_events(self, query: str) -> List[Dict[str, Any]]:
        """Search events by keyword in type, state, district, city, description."""
        sql = """
        SELECT * FROM disaster_events 
        WHERE disaster_type LIKE ? OR state LIKE ? OR district LIKE ? 
              OR city LIKE ? OR description LIKE ?
        ORDER BY created_at DESC
        """
        pattern = f"%{query}%"
        return execute_query(sql, (pattern, pattern, pattern, pattern, pattern))

    def get_data_completeness(self, event_id: str) -> Dict[str, Any]:
        """Check which data sources are available/missing for an event."""
        stats = self.get_event_statistics(event_id)
        completeness = {
            "satellite_data": "Available" if stats.get("satellite_images", 0) > 0 else "Missing",
            "disaster_reports": "Available" if stats.get("total_reports", 0) > 0 else "Missing",
            "weather_data": "Available" if stats.get("weather_observations", 0) > 0 else "Missing",
            "government_alerts": "Available" if stats.get("government_alerts", 0) > 0 else "Missing",
            "infrastructure_data": "Available" if stats.get("infrastructure_assets", 0) > 0 else "Missing",
            "hospital_data": "Available" if stats.get("hospitals", 0) > 0 else "Missing",
            "shelter_data": "Available" if stats.get("shelters", 0) > 0 else "Missing",
            "population_data": "Available" if stats.get("population_datasets", 0) > 0 else "Missing",
            "nlp_analysis": "Complete" if stats.get("nlp_predictions", 0) > 0 else "Pending",
            "satellite_analysis": "Complete" if stats.get("satellite_analyses", 0) > 0 else "Pending",
            "priority_assessment": "Complete" if stats.get("priorities", 0) > 0 else "Pending",
            "recommendations": "Complete" if stats.get("recommendations", 0) > 0 else "Pending",
        }
        available = sum(1 for v in completeness.values() if v in ("Available", "Complete"))
        completeness["overall_percentage"] = round(available / len(completeness) * 100, 1)
        return completeness
