"""
Central Orchestrator - Coordinates all modules and manages data flow.
"""
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import get_logger
from database.db_manager import (
    execute_query, get_disaster_event, get_modules_needing_refresh,
    mark_module_refreshed, register_dependency
)

logger = get_logger(__name__)

MODULE_DEPENDENCY_CHAIN = {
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


class DisasterOrchestrator:
    """Central orchestration module connecting all system components."""

    def __init__(self, event_id: str):
        self.event_id = event_id
        self.event = get_disaster_event(event_id)

    def register_dependencies(self):
        """Register all module dependencies for the event."""
        for source, targets in MODULE_DEPENDENCY_CHAIN.items():
            for target in targets:
                register_dependency(self.event_id, source, target)

    def check_refresh_needed(self) -> Dict[str, Any]:
        """Check which modules need refreshing."""
        needs_refresh = get_modules_needing_refresh(self.event_id)
        return {
            "modules_needing_refresh": [m["target_module"] for m in needs_refresh],
            "details": needs_refresh,
        }

    def get_data_completeness(self) -> Dict[str, Any]:
        """Check data availability for each module."""
        checks = {
            "disaster_reports": ("SELECT COUNT(*) as c FROM disaster_reports WHERE event_id=?", 0),
            "nlp_predictions": ("SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=?", 0),
            "satellite_images": ("SELECT COUNT(*) as c FROM satellite_images WHERE event_id=?", 0),
            "satellite_analysis": ("SELECT COUNT(*) as c FROM satellite_analysis_results WHERE event_id=?", 0),
            "weather_data": ("SELECT COUNT(*) as c FROM weather_observations WHERE event_id=?", 0),
            "government_alerts": ("SELECT COUNT(*) as c FROM government_alerts WHERE event_id=?", 0),
            "infrastructure": ("SELECT COUNT(*) as c FROM infrastructure_assets WHERE event_id=?", 0),
            "hospitals": ("SELECT COUNT(*) as c FROM hospitals WHERE event_id=?", 0),
            "shelters": ("SELECT COUNT(*) as c FROM shelters WHERE event_id=?", 0),
            "population": ("SELECT COUNT(*) as c FROM population_datasets WHERE event_id=?", 0),
            "population_exposure": ("SELECT COUNT(*) as c FROM population_exposure_results WHERE event_id=?", 0),
            "damage_assessment": ("SELECT COUNT(*) as c FROM damage_assessment_results WHERE event_id=?", 0),
            "priorities": ("SELECT COUNT(*) as c FROM emergency_priorities WHERE event_id=?", 0),
            "recommendations": ("SELECT COUNT(*) as c FROM ai_recommendations WHERE event_id=?", 0),
            "locations": ("SELECT COUNT(*) as c FROM geographical_locations WHERE event_id=?", 0),
        }
        result = {}
        for module, (query, _) in checks.items():
            try:
                r = execute_query(query, (self.event_id,))
                count = r[0]["c"] if r else 0
                result[module] = {"status": "Available" if count > 0 else "Missing", "count": count}
            except Exception:
                result[module] = {"status": "Error", "count": 0}

        available = sum(1 for v in result.values() if v["status"] == "Available")
        result["overall_completeness"] = round(available / len(result) * 100, 1)
        return result

    def run_nlp_analysis(self) -> Dict[str, Any]:
        """Run NLP classification on all unprocessed reports."""
        from modules.nlp.nlp_processor import DisasterNLPProcessor
        nlp = DisasterNLPProcessor()
        if not nlp.is_trained:
            logger.info("NLP model not trained. Training on demo data...")
            nlp.full_training_pipeline()

        # Get unprocessed reports
        reports = execute_query(
            """SELECT dr.report_id, dr.original_text FROM disaster_reports dr
               LEFT JOIN nlp_predictions np ON dr.report_id = np.report_id
               WHERE dr.event_id=? AND np.prediction_id IS NULL""",
            (self.event_id,))

        results = []
        for report in reports:
            pred = nlp.predict(report["original_text"])
            if "error" not in pred:
                from database.db_manager import insert_nlp_prediction
                insert_nlp_prediction({
                    "report_id": report["report_id"],
                    "event_id": self.event_id,
                    "predicted_category": pred["predicted_category"],
                    "emergency_category": pred["emergency_category"],
                    "confidence_score": pred["confidence_score"],
                })
                results.append(pred)

        mark_module_refreshed(self.event_id, "nlp_predictions")
        return {"processed": len(results), "results": results}

    def run_location_extraction(self) -> Dict[str, Any]:
        """Extract locations from all reports."""
        from modules.location_intelligence.location_extractor import LocationExtractor
        extractor = LocationExtractor()

        reports = execute_query(
            "SELECT report_id, original_text FROM disaster_reports WHERE event_id=?",
            (self.event_id,))

        all_locations = []
        for report in reports:
            locations = extractor.process_text_locations(
                report["original_text"], self.event_id)
            all_locations.extend(locations)

        mark_module_refreshed(self.event_id, "location_extraction")
        return {"extracted": len(all_locations), "locations": all_locations}

    def run_population_analysis(self) -> Dict[str, Any]:
        """Run population exposure analysis."""
        from modules.population_analysis.population_analyzer import PopulationAnalyzer
        analyzer = PopulationAnalyzer()

        # Ensure population data exists
        pop = execute_query("SELECT COUNT(*) as c FROM population_datasets WHERE event_id=?",
                           (self.event_id,))
        if not pop or pop[0]["c"] == 0:
            if not self.event or "[DEMONSTRATION DATA]" not in (self.event.get("description") or ""):
                return {"error": "Population dataset missing. Add a dataset before estimating exposure."}
            if self.event:
                analyzer.create_demo_population_data(
                    self.event["state"], self.event.get("district", ""), self.event_id)

        result = analyzer.calculate_exposure(self.event_id)
        mark_module_refreshed(self.event_id, "population_exposure")
        return result

    def run_priority_assessment(self) -> Dict[str, Any]:
        """Calculate emergency priorities."""
        from modules.emergency_priority.priority_engine import PriorityEngine
        engine = PriorityEngine()
        results = engine.calculate_all_priorities(self.event_id)
        mark_module_refreshed(self.event_id, "emergency_priority")
        return {"priorities": results}

    def run_recommendations(self) -> Dict[str, Any]:
        """Generate AI recommendations."""
        from modules.recommendation_engine.recommender import RecommendationEngine
        engine = RecommendationEngine()
        recs = engine.generate_recommendations(self.event_id)
        mark_module_refreshed(self.event_id, "recommendations")
        return {"recommendations": recs, "count": len(recs)}

    def run_full_assessment(self) -> Dict[str, Any]:
        """Run complete assessment pipeline."""
        logger.info(f"Running full assessment for {self.event_id}...")
        results = {}

        try:
            results["nlp"] = self.run_nlp_analysis()
        except Exception as e:
            results["nlp"] = {"error": str(e)}
            logger.error(f"NLP analysis failed: {e}")

        try:
            results["locations"] = self.run_location_extraction()
        except Exception as e:
            results["locations"] = {"error": str(e)}
            logger.error(f"Location extraction failed: {e}")

        try:
            results["population"] = self.run_population_analysis()
        except Exception as e:
            results["population"] = {"error": str(e)}
            logger.error(f"Population analysis failed: {e}")

        try:
            results["priorities"] = self.run_priority_assessment()
        except Exception as e:
            results["priorities"] = {"error": str(e)}
            logger.error(f"Priority assessment failed: {e}")

        try:
            results["recommendations"] = self.run_recommendations()
        except Exception as e:
            results["recommendations"] = {"error": str(e)}
            logger.error(f"Recommendations failed: {e}")

        # Update event status
        from database.db_manager import update_disaster_event
        incomplete = any(result.get("error") for result in results.values())
        update_disaster_event(self.event_id, {"data_collection_status": "Partial" if incomplete else "Complete"})

        logger.info(f"Full assessment complete for {self.event_id}")
        return results

    def get_integrated_summary(self) -> Dict[str, Any]:
        """Get comprehensive integrated summary combining all modules."""
        event = get_disaster_event(self.event_id)
        if not event:
            return {"error": "Event not found"}

        summary = dict(event)
        summary["completeness"] = self.get_data_completeness()

        # Reports summary
        reports = execute_query(
            "SELECT COUNT(*) as total FROM disaster_reports WHERE event_id=?", (self.event_id,))
        summary["total_reports"] = reports[0]["total"] if reports else 0

        # NLP summary
        nlp = execute_query(
            """SELECT predicted_category, COUNT(*) as c 
               FROM nlp_predictions WHERE event_id=? GROUP BY predicted_category""",
            (self.event_id,))
        summary["nlp_categories"] = {r["predicted_category"]: r["c"] for r in nlp}

        # Emergency categories
        emg = execute_query(
            """SELECT emergency_category, COUNT(*) as c
               FROM nlp_predictions WHERE event_id=? GROUP BY emergency_category""",
            (self.event_id,))
        summary["emergency_categories"] = {r["emergency_category"]: r["c"] for r in emg}

        # Satellite analysis
        sat = execute_query(
            "SELECT * FROM satellite_analysis_results WHERE event_id=? ORDER BY analysis_date DESC LIMIT 1",
            (self.event_id,))
        summary["satellite_analysis"] = sat[0] if sat else None

        # Population exposure
        pop = execute_query(
            "SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY calculated_at DESC LIMIT 1",
            (self.event_id,))
        summary["population_exposure"] = pop[0] if pop else None

        # Weather
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC LIMIT 1",
            (self.event_id,))
        summary["latest_weather"] = weather[0] if weather else None

        # Alerts
        alerts = execute_query("SELECT * FROM government_alerts WHERE event_id=?", (self.event_id,))
        summary["alerts"] = alerts

        # Infrastructure
        from modules.infrastructure.infrastructure_manager import InfrastructureManager
        infra = InfrastructureManager()
        summary["infrastructure"] = infra.get_infrastructure_summary(self.event_id)

        # Priority
        priorities = execute_query(
            "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
            (self.event_id,))
        summary["priorities"] = priorities

        # Recommendations
        recs = execute_query(
            "SELECT * FROM ai_recommendations WHERE event_id=? ORDER BY generated_at DESC",
            (self.event_id,))
        summary["recommendations"] = recs

        # Locations
        locs = execute_query(
            "SELECT * FROM geographical_locations WHERE event_id=? AND latitude IS NOT NULL",
            (self.event_id,))
        summary["identified_locations"] = locs

        return summary
