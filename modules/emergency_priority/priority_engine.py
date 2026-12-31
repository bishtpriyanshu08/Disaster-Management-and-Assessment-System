"""
Emergency Priority Engine - Transparent, explainable priority scoring.
"""
import sys
import json
from pathlib import Path
from typing import Dict, Any, List

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import PRIORITY_LEVELS, get_logger
from database.db_manager import execute_query, insert_priority

logger = get_logger(__name__)


class PriorityEngine:
    """Calculates transparent, explainable emergency priorities."""

    def calculate_priority(self, event_id: str, location_name: str = None,
                           lat: float = None, lon: float = None) -> Dict[str, Any]:
        """Calculate priority using rule-based scoring with full evidence."""
        evidence = {}
        score = 0

        # 1. Flood area factor (0-25 points)
        flood_factor = 0
        sat = execute_query(
            "SELECT * FROM satellite_analysis_results WHERE event_id=? AND analysis_type <> 'Water screen' ORDER BY analysis_date DESC LIMIT 1",
            (event_id,))
        if sat:
            flood_pct = sat[0].get("flooded_percentage", 0) or 0
            flood_factor = min(flood_pct / 100.0, 1.0)
            score += flood_factor * 25
            evidence["flood_extent"] = f"{flood_pct:.1f}% area detected as flooded"

        # 2. Population factor (0-20 points)
        pop_factor = 0
        pop = execute_query(
            "SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY calculated_at DESC LIMIT 1",
            (event_id,))
        if pop:
            exposed = pop[0].get("estimated_exposed_population", 0) or 0
            # Normalize: >100k = 1.0, scale linearly
            pop_factor = min(exposed / 100000, 1.0)
            score += pop_factor * 20
            evidence["population"] = f"Estimated {exposed:,} people exposed"

        # 3. Rescue reports (0-15 points, 5 each, max 15)
        rescue = execute_query(
            "SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=? AND emergency_category='Rescue Required'",
            (event_id,))
        rescue_count = rescue[0]["c"] if rescue else 0
        rescue_score = min(rescue_count * 5, 15)
        score += rescue_score
        if rescue_count > 0:
            evidence["rescue_reports"] = f"{rescue_count} rescue request(s) identified"

        # 4. Medical reports (0-10 points, 3 each, max 10)
        medical = execute_query(
            "SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=? AND emergency_category='Medical Emergency'",
            (event_id,))
        medical_count = medical[0]["c"] if medical else 0
        medical_score = min(medical_count * 3, 10)
        score += medical_score
        if medical_count > 0:
            evidence["medical_reports"] = f"{medical_count} medical emergency(ies) reported"

        # 5. Road blockages (0-10 points, 3 each, max 10)
        blockage = execute_query(
            "SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=? AND emergency_category='Road Blockage'",
            (event_id,))
        road_count = blockage[0]["c"] if blockage else 0
        blocked_roads = execute_query(
            "SELECT COUNT(*) as c FROM road_network WHERE event_id=? AND is_blocked=1", (event_id,))
        road_count += blocked_roads[0]["c"] if blocked_roads else 0
        road_score = min(road_count * 3, 10)
        score += road_score
        if road_count > 0:
            evidence["road_blockages"] = f"{road_count} road blockage(s) reported"

        # 6. Weather severity (0-10 points)
        weather_severity = "Unknown"
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC LIMIT 1",
            (event_id,))
        weather_score = 0
        if weather:
            rainfall = weather[0].get("rainfall_mm") or 0
            wind = weather[0].get("wind_speed_kmh") or 0
            if rainfall > 200 or wind > 100:
                weather_severity = "Critical"
                weather_score = 10
            elif rainfall > 100 or wind > 60:
                weather_severity = "Severe"
                weather_score = 7
            elif rainfall > 50:
                weather_severity = "Moderate"
                weather_score = 4
            else:
                weather_severity = "Low"
                weather_score = 1
            evidence["weather"] = f"Rainfall: {rainfall}mm, Wind: {wind} km/h ({weather_severity})"
        # Official alerts add more
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=?", (event_id,))
        for a in alerts:
            sev = (a.get("severity") or "").lower()
            if "red" in sev:
                weather_score = max(weather_score, 10)
                evidence["official_alert"] = f"RED ALERT: {a.get('title', '')}"
        score += weather_score

        # 7. Hospital availability (0-5 points, fewer = higher risk)
        hospitals = execute_query("SELECT COUNT(*) as c FROM hospitals WHERE event_id=?", (event_id,))
        hospital_count = hospitals[0]["c"] if hospitals else 0
        hosp_score = max(5 - hospital_count, 0)
        score += hosp_score
        evidence["hospitals"] = f"{hospital_count} hospital(s) registered in area"

        # 8. Shelter availability (0-5 points)
        shelters = execute_query("SELECT COUNT(*) as c FROM shelters WHERE event_id=?", (event_id,))
        shelter_count = shelters[0]["c"] if shelters else 0
        shelter_avail = "Available" if shelter_count > 0 else "No verified shelters"
        if shelter_count == 0:
            score += 5
        evidence["shelters"] = f"{shelter_count} shelter(s): {shelter_avail}"

        # 9. Infrastructure damage (0-5 points)
        damage = execute_query(
            "SELECT * FROM damage_assessment_results WHERE event_id=? ORDER BY assessment_date DESC LIMIT 1",
            (event_id,))
        infra_damage = "Unknown"
        if damage:
            cat = damage[0].get("damage_category", "Unknown")
            if cat in ("Destroyed", "Major Damage"):
                score += 5
                infra_damage = cat
            elif cat == "Minor Damage":
                score += 2
                infra_damage = cat
            evidence["damage"] = f"AI damage prediction: {cat}"

        # Confidence scores
        sat_confidence = sat[0].get("confidence_score") if sat else None
        nlp_preds = execute_query(
            "SELECT AVG(confidence_score) as avg_conf FROM nlp_predictions WHERE event_id=?",
            (event_id,))
        nlp_confidence = nlp_preds[0]["avg_conf"] if nlp_preds and nlp_preds[0]["avg_conf"] else None

        # Determine priority level
        if score >= 70:
            level = "Critical"
        elif score >= 50:
            level = "High"
        elif score >= 30:
            level = "Medium"
        else:
            level = "Low"

        result = {
            "event_id": event_id,
            "location_name": location_name or "",
            "latitude": lat,
            "longitude": lon,
            "priority_level": level,
            "priority_score": round(score, 2),
            "flood_area_factor": round(flood_factor, 4),
            "population_factor": round(pop_factor, 4),
            "rescue_reports_count": rescue_count,
            "medical_reports_count": medical_count,
            "road_blockage_count": road_count,
            "weather_severity": weather_severity,
            "nearby_hospitals_count": hospital_count,
            "shelter_availability": shelter_avail,
            "infrastructure_damage_level": infra_damage,
            "satellite_confidence": sat_confidence,
            "nlp_confidence": nlp_confidence,
            "scoring_method": "Rule-Based Transparent Scoring (max 100)",
            "contributing_evidence": evidence,
            "data_sources": list(evidence.keys()),
            "verification_status": "AI Generated Prediction",
        }

        # Save to DB
        insert_priority(result)
        logger.info(f"Priority for {event_id}: {level} (score={score:.1f})")
        return result

    def calculate_all_priorities(self, event_id: str) -> List[Dict]:
        """Calculate priorities for all locations in an event."""
        # Get all unique locations
        locations = execute_query(
            """SELECT DISTINCT location_name, latitude, longitude 
               FROM geographical_locations WHERE event_id=? AND latitude IS NOT NULL""",
            (event_id,))

        results = []
        if locations:
            for loc in locations:
                result = self.calculate_priority(
                    event_id, loc["location_name"], loc["latitude"], loc["longitude"])
                results.append(result)
        else:
            # At minimum, calculate for the event itself
            event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
            if event:
                e = event[0]
                result = self.calculate_priority(
                    event_id, e.get("city", e.get("district", "")),
                    e.get("latitude"), e.get("longitude"))
                results.append(result)
        return results

    def get_priority_summary(self, event_id: str) -> Dict[str, Any]:
        """Get priority summary for event."""
        priorities = execute_query(
            "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
            (event_id,))
        by_level = {}
        for p in priorities:
            level = p.get("priority_level", "Unknown")
            by_level.setdefault(level, []).append(p)
        return {
            "total": len(priorities),
            "by_level": {k: len(v) for k, v in by_level.items()},
            "priorities": priorities,
            "critical_count": len(by_level.get("Critical", [])),
            "high_count": len(by_level.get("High", [])),
        }

    def get_priority_evidence(self, event_id: str) -> Dict:
        """Get detailed evidence for all priorities."""
        priorities = execute_query(
            "SELECT * FROM emergency_priorities WHERE event_id=?", (event_id,))
        evidence = {}
        for p in priorities:
            loc = p.get("location_name", "Unknown")
            try:
                contrib = json.loads(p.get("contributing_evidence", "{}"))
            except (json.JSONDecodeError, TypeError):
                contrib = {}
            evidence[loc] = {
                "priority_level": p.get("priority_level"),
                "score": p.get("priority_score"),
                "evidence": contrib,
            }
        return evidence
