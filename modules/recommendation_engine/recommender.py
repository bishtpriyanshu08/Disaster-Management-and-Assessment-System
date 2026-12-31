"""
AI Recommendation Engine - Context-aware recommendations from integrated data.
"""
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import get_logger
from database.db_manager import (
    execute_query, insert_recommendation
)

logger = get_logger(__name__)


class RecommendationEngine:
    """Generates contextual, evidence-based emergency recommendations."""

    def generate_recommendations(self, event_id: str) -> List[Dict[str, Any]]:
        """Generate all recommendations for a disaster event."""
        recommendations = []

        # Gather all available data
        event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
        if not event:
            return []
        event = event[0]

        sat_analysis = execute_query(
            "SELECT * FROM satellite_analysis_results WHERE event_id=? AND analysis_type <> 'Water screen' ORDER BY analysis_date DESC LIMIT 1",
            (event_id,))
        pop_exposure = execute_query(
            "SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY calculated_at DESC LIMIT 1",
            (event_id,))
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC LIMIT 1",
            (event_id,))
        alerts = execute_query("SELECT * FROM government_alerts WHERE event_id=?", (event_id,))
        hospitals = execute_query("SELECT * FROM hospitals WHERE event_id=?", (event_id,))
        shelters = execute_query("SELECT * FROM shelters WHERE event_id=?", (event_id,))
        blocked_roads = execute_query(
            "SELECT * FROM road_network WHERE event_id=? AND is_blocked=1", (event_id,))
        damage = execute_query(
            "SELECT * FROM damage_assessment_results WHERE event_id=?", (event_id,))
        priorities = execute_query(
            "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
            (event_id,))

        # NLP analysis summary
        rescue_reports = execute_query(
            "SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=? AND emergency_category='Rescue Required'",
            (event_id,))
        medical_reports = execute_query(
            "SELECT COUNT(*) as c FROM nlp_predictions WHERE event_id=? AND emergency_category='Medical Emergency'",
            (event_id,))
        rescue_count = rescue_reports[0]["c"] if rescue_reports else 0
        medical_count = medical_reports[0]["c"] if medical_reports else 0

        location = event.get("city") or event.get("district") or event.get("state", "")
        lat = event.get("latitude")
        lon = event.get("longitude")

        # === FLOOD EXTENT RECOMMENDATION ===
        if sat_analysis:
            flood_pct = sat_analysis[0].get("flooded_percentage", 0)
            if flood_pct > 30:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "Critical",
                    f"HIGH FLOOD EXTENT: AI analysis detects {flood_pct:.1f}% of analyzed area as potentially flooded. "
                    f"Prioritize field verification and aerial survey of {location}.",
                    "Satellite-based flood segmentation shows significant flood coverage",
                    {"flood_percentage": flood_pct, "model": "U-Net Flood Segmentation"},
                    ["Satellite Analysis"], "Flood Assessment",
                ))
            elif flood_pct > 10:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "High",
                    f"MODERATE FLOOD EXTENT: {flood_pct:.1f}% area potentially flooded in {location}. "
                    f"Monitor water levels and prepare for possible expansion.",
                    "Satellite analysis indicates moderate flood coverage",
                    {"flood_percentage": flood_pct}, ["Satellite Analysis"], "Flood Assessment",
                ))

        # === POPULATION EXPOSURE RECOMMENDATION ===
        if pop_exposure:
            exposed = pop_exposure[0].get("estimated_exposed_population", 0)
            if exposed > 50000:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "Critical",
                    f"LARGE POPULATION EXPOSURE: Approximately {exposed:,} people estimated in potentially affected area. "
                    f"Coordinate mass evacuation planning and relief camp setup.",
                    "Population density analysis shows significant exposure",
                    {"exposed_population": exposed, "method": pop_exposure[0].get("calculation_method", "")},
                    ["Population Data", "Flood Analysis"], "Population Safety",
                ))
            elif exposed > 10000:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "High",
                    f"SIGNIFICANT POPULATION EXPOSURE: Approximately {exposed:,} people in area. "
                    f"Ensure evacuation routes are clear and relief supplies positioned.",
                    "Population exposure estimate based on census data and affected area",
                    {"exposed_population": exposed}, ["Population Data"], "Population Safety",
                ))

        # === RESCUE REQUESTS ===
        if rescue_count > 0:
            recommendations.append(self._make_rec(
                event_id, location, lat, lon,
                "Critical" if rescue_count >= 3 else "High",
                f"RESCUE OPERATIONS: {rescue_count} rescue request(s) identified from reports in {location}. "
                f"Deploy search and rescue teams immediately. Verify each request.",
                "NLP analysis identified rescue keywords in disaster reports",
                {"rescue_reports": rescue_count}, ["NLP Analysis", "Disaster Reports"], "Rescue Operations",
            ))

        # === MEDICAL EMERGENCIES ===
        if medical_count > 0:
            nearest_hosp = hospitals[0] if hospitals else None
            hosp_info = (f"Nearest hospital: {nearest_hosp.get('hospital_name', 'Unknown')} "
                        f"({nearest_hosp.get('distance_km', 'N/A')} km)") if nearest_hosp else "No nearby hospital data available"
            recommendations.append(self._make_rec(
                event_id, location, lat, lon,
                "Critical" if medical_count >= 3 else "High",
                f"MEDICAL EMERGENCY: {medical_count} medical emergency report(s) from {location}. "
                f"{hosp_info}. Deploy medical teams and supplies.",
                "NLP analysis identified medical emergency reports",
                {"medical_reports": medical_count, "nearest_hospital": nearest_hosp.get("hospital_name", "") if nearest_hosp else ""},
                ["NLP Analysis", "Infrastructure Data"], "Medical Response",
            ))

        # === ROAD BLOCKAGES ===
        if blocked_roads:
            road_names = [r.get("road_name", "Unknown") for r in blocked_roads[:3]]
            recommendations.append(self._make_rec(
                event_id, location, lat, lon, "High",
                f"ROAD BLOCKAGES: {len(blocked_roads)} road(s) reported blocked: {', '.join(road_names)}. "
                f"Identify alternative routes. Deploy road-clearing equipment.",
                "Road blockage reports from NLP analysis and manual reports",
                {"blocked_roads": road_names}, ["Road Network", "Disaster Reports"], "Infrastructure",
            ))

        # === WEATHER WARNING ===
        if weather:
            rainfall = weather[0].get("rainfall_mm", 0) or 0
            if rainfall > 100:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "High",
                    f"ACTIVE HEAVY RAINFALL: {rainfall}mm recorded at {location}. "
                    f"Monitor for continued flooding and landslide risk. Avoid low-lying areas.",
                    "Weather data shows heavy/extreme rainfall",
                    {"rainfall_mm": rainfall}, ["Weather Data"], "Weather Monitoring",
                ))

        # === OFFICIAL ALERTS ===
        for alert in alerts[:2]:
            sev = (alert.get("severity") or "")
            if "Red" in sev or "Orange" in sev:
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon,
                    "Critical" if "Red" in sev else "High",
                    f"OFFICIAL ALERT: {alert.get('title', 'Government warning active')}. "
                    f"Source: {alert.get('alert_source', 'Unknown')}. Follow official instructions.",
                    f"Official government alert from {alert.get('alert_source', '')}",
                    {"alert_type": alert.get("alert_type", ""), "severity": sev},
                    [alert.get("alert_source", "Government")], "Official Warning",
                ))

        # === HOSPITAL AVAILABILITY ===
        if hospitals:
            for h in hospitals[:2]:
                dist = h.get("distance_km")
                if dist and dist < 20:
                    recommendations.append(self._make_rec(
                        event_id, location, lat, lon, "Medium",
                        f"NEARBY HOSPITAL: {h.get('hospital_name', 'Hospital')} ({h.get('hospital_type', '')}) "
                        f"is {dist} km from affected area. {h.get('beds', 'N/A')} beds. "
                        f"Verify operational status.",
                        "Hospital identified from infrastructure data",
                        {"hospital": h.get("hospital_name", ""), "distance_km": dist},
                        ["Infrastructure Data"], "Medical Facility",
                    ))
        elif event.get("latitude"):
            recommendations.append(self._make_rec(
                event_id, location, lat, lon, "High",
                "NO HOSPITAL DATA: No hospitals registered in the area database. "
                "Identify nearest medical facilities and deploy mobile medical units.",
                "No hospital data available for this area",
                {}, ["Infrastructure Data"], "Medical Facility",
            ))

        # === SHELTER AVAILABILITY ===
        if shelters:
            for s in shelters[:2]:
                status = s.get("verification_status", "Unverified")
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "Medium",
                    f"SHELTER: {s.get('shelter_name', 'Shelter')} "
                    f"(capacity: {s.get('capacity', 'Unknown')}). "
                    f"Status: {status}. Verify operational readiness before directing evacuees.",
                    "Shelter from database (verification required)",
                    {"shelter": s.get("shelter_name", ""), "status": status},
                    ["Shelter Data"], "Shelter",
                ))
        else:
            recommendations.append(self._make_rec(
                event_id, location, lat, lon, "High",
                "NO VERIFIED SHELTERS: No verified emergency shelters found in area. "
                "Identify suitable buildings (schools, community halls) for temporary shelter. "
                "Do NOT classify unverified buildings as operational shelters.",
                "No verified shelter data available",
                {}, ["Shelter Data"], "Shelter",
            ))

        # === DAMAGE ASSESSMENT ===
        if damage:
            for d in damage[:2]:
                cat = d.get("damage_category", "Unknown")
                conf = d.get("confidence_score", 0)
                recommendations.append(self._make_rec(
                    event_id, location, lat, lon, "Medium",
                    f"AI DAMAGE PREDICTION: {cat} (confidence: {conf:.0%}). "
                    f"This is an AI prediction requiring on-ground structural verification. "
                    f"Do not rely solely on this for safety decisions.",
                    "AI damage classification model prediction",
                    {"damage_category": cat, "confidence": conf},
                    ["Damage Assessment Model"], "Structural Assessment",
                ))

        # Save all recommendations
        for rec in recommendations:
            insert_recommendation(rec)

        logger.info(f"Generated {len(recommendations)} recommendations for {event_id}")
        return recommendations

    def _make_rec(self, event_id, location, lat, lon, priority, text, reason,
                  evidence, sources, rec_type) -> Dict:
        return {
            "event_id": event_id,
            "location_name": location,
            "latitude": lat,
            "longitude": lon,
            "priority_level": priority,
            "recommendation_text": text,
            "reason": reason,
            "supporting_evidence": evidence,
            "data_sources": sources,
            "confidence_level": priority,
            "requires_human_verification": 1,
            "recommendation_type": rec_type,
        }

    def get_recommendations(self, event_id: str) -> List[Dict]:
        return execute_query(
            "SELECT * FROM ai_recommendations WHERE event_id=? ORDER BY generated_at DESC",
            (event_id,))

    def get_recommendation_summary(self, event_id: str) -> Dict:
        recs = self.get_recommendations(event_id)
        by_type = {}
        by_priority = {}
        for r in recs:
            t = r.get("recommendation_type", "General")
            p = r.get("priority_level", "Medium")
            by_type[t] = by_type.get(t, 0) + 1
            by_priority[p] = by_priority.get(p, 0) + 1
        return {"total": len(recs), "by_type": by_type, "by_priority": by_priority}

    def format_recommendation_report(self, event_id: str) -> str:
        """Generate formatted text report of recommendations."""
        recs = self.get_recommendations(event_id)
        if not recs:
            return "No recommendations generated yet."
        lines = [
            "=" * 60,
            "AI DISASTER INTELLIGENCE - RECOMMENDATIONS REPORT",
            f"Event: {event_id}",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "⚠️ DECISION SUPPORT ONLY - NOT OFFICIAL INSTRUCTIONS",
            "=" * 60, "",
        ]
        for i, r in enumerate(recs, 1):
            lines.append(f"[{r.get('priority_level', 'Medium')}] RECOMMENDATION #{i}")
            lines.append(f"Type: {r.get('recommendation_type', '')}")
            lines.append(f"Location: {r.get('location_name', 'General')}")
            lines.append(f"Action: {r.get('recommendation_text', '')}")
            lines.append(f"Reason: {r.get('reason', '')}")
            lines.append(f"Sources: {r.get('data_sources', '')}")
            lines.append(f"Requires Verification: Yes")
            lines.append("-" * 40)
            lines.append("")
        return "\n".join(lines)
