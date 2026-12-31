"""
Disaster Verification Engine — Multi-Source Cross-Validation for Disaster Detection.

This module answers: "Is a disaster ACTUALLY occurring in this region?"
It cross-references multiple independent data sources and produces a
confidence-scored verification result, reducing false positives.

Verification Sources:
  1. NLP report analysis (volume, consistency, emergency keywords)
  2. Weather data (extreme conditions matching disaster type)
  3. Government alerts (official warnings for the region)
  4. Satellite imagery analysis (flood mask, change detection)
  5. Geographic plausibility (is the region disaster-prone?)
  6. Temporal consistency (are reports clustering in time?)
"""
import sys
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import Counter

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import get_logger
from database.db_manager import execute_query

logger = get_logger(__name__)

# ── Disaster-prone regions of India (known high-risk zones) ──
DISASTER_PRONE_ZONES = {
    "Flood": {
        "high_risk_states": [
            "Assam", "Bihar", "Uttar Pradesh", "West Bengal", "Odisha",
            "Uttarakhand", "Kerala", "Gujarat", "Rajasthan", "Andhra Pradesh",
            "Tamil Nadu", "Himachal Pradesh", "Jharkhand", "Madhya Pradesh",
        ],
        "high_risk_districts": [
            "Nainital", "Dehradun", "Chamoli", "Rudraprayag", "Kamrup Metropolitan",
            "Cachar", "Patna", "Darbhanga", "Muzaffarpur", "South 24 Parganas",
            "Puri", "Kozhikode", "Wayanad", "Idukki", "Ernakulam",
        ],
        "weather_thresholds": {
            "rainfall_mm_24h": 100,     # Heavy rainfall threshold
            "rainfall_mm_extreme": 200,  # Extremely heavy rainfall
        },
    },
    "Earthquake": {
        "high_risk_states": [
            "Uttarakhand", "Himachal Pradesh", "Jammu and Kashmir", "Gujarat",
            "Bihar", "Assam", "Manipur", "Nagaland", "Meghalaya", "Sikkim",
            "Arunachal Pradesh", "Delhi", "Maharashtra",
        ],
        "seismic_zones": {
            "Zone V (Very High)": ["Uttarakhand", "Himachal Pradesh", "J&K",
                                     "Assam", "Manipur", "Nagaland", "Meghalaya"],
            "Zone IV (High)": ["Delhi", "Bihar (North)", "Gujarat (Kutch)"],
        },
    },
    "Cyclone": {
        "high_risk_states": [
            "Odisha", "Andhra Pradesh", "Tamil Nadu", "West Bengal",
            "Gujarat", "Maharashtra", "Kerala", "Karnataka", "Goa",
        ],
        "coastal_vulnerability": True,
    },
    "Landslide": {
        "high_risk_states": [
            "Uttarakhand", "Himachal Pradesh", "Kerala", "Sikkim",
            "Arunachal Pradesh", "Meghalaya", "Nagaland", "Manipur",
            "Mizoram", "Jammu and Kashmir", "West Bengal",
        ],
    },
    "Forest Fire": {
        "high_risk_states": [
            "Uttarakhand", "Himachal Pradesh", "Odisha", "Madhya Pradesh",
            "Chhattisgarh", "Maharashtra", "Jharkhand", "Mizoram",
        ],
    },
}


class DisasterVerificationEngine:
    """
    Multi-source disaster verification engine.
    
    Produces a structured verification report with:
      - Overall confidence (0.0 to 1.0)
      - Verification status: CONFIRMED / LIKELY / POSSIBLE / UNVERIFIED
      - Per-source evidence breakdown
      - Region-specific risk context
    """

    def verify_disaster(self, event_id: str) -> Dict[str, Any]:
        """
        Run full multi-source verification for a disaster event.
        Returns comprehensive verification report.
        """
        event = self._get_event(event_id)
        if not event:
            return {"status": "error", "message": f"Event {event_id} not found"}

        disaster_type = event.get("disaster_type", "Unknown")
        state = event.get("state", "")
        district = event.get("district", "")

        # Collect evidence from all sources
        evidence = {
            "nlp_analysis": self._verify_from_reports(event_id, disaster_type),
            "weather_analysis": self._verify_from_weather(event_id, disaster_type),
            "government_alerts": self._verify_from_alerts(event_id),
            "satellite_analysis": self._verify_from_satellite(event_id),
            "geographic_risk": self._verify_geographic_risk(disaster_type, state, district),
            "temporal_consistency": self._verify_temporal_pattern(event_id),
        }

        # Calculate overall confidence
        confidence, status = self._calculate_overall_confidence(evidence)

        report = {
            "event_id": event_id,
            "disaster_type": disaster_type,
            "location": f"{event.get('city', '')}, {district}, {state}",
            "verification_status": status,
            "overall_confidence": round(confidence, 3),
            "confidence_level": self._confidence_label(confidence),
            "evidence": evidence,
            "summary": self._generate_summary(evidence, confidence, status, disaster_type),
            "verified_at": datetime.now().isoformat(),
            "data_sources_checked": sum(1 for e in evidence.values()
                                         if e.get("checked", False)),
            "data_sources_confirming": sum(1 for e in evidence.values()
                                            if e.get("supports_disaster", False)),
        }

        logger.info(f"Verification for {event_id}: {status} (confidence={confidence:.2f})")
        return report

    # ════════════════════════════════════════════════
    # SOURCE 1: NLP Report Analysis
    # ════════════════════════════════════════════════
    def _verify_from_reports(self, event_id: str, disaster_type: str) -> Dict:
        reports = execute_query(
            "SELECT * FROM disaster_reports WHERE event_id=?", (event_id,))
        predictions = execute_query(
            "SELECT * FROM nlp_predictions WHERE event_id=?", (event_id,))

        if not reports:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.0, "detail": "No reports available"}

        total = len(reports)
        # Count disaster-related predictions
        matching_predictions = [p for p in predictions
                                if p.get("predicted_category", "").lower() == disaster_type.lower()
                                or p.get("emergency_category", "") in
                                ("Rescue Required", "Medical Emergency", "Road Blockage")]
        match_ratio = len(matching_predictions) / max(total, 1)

        # Check for emergency keywords
        emergency_count = sum(1 for p in predictions
                              if p.get("emergency_category") in
                              ("Rescue Required", "Medical Emergency"))

        # Volume-based confidence (more reports = higher signal)
        volume_factor = min(total / 10, 1.0)  # 10+ reports = max volume signal

        # Average NLP confidence
        avg_confidence = 0.0
        if predictions:
            scores = [p.get("confidence_score", 0) for p in predictions if p.get("confidence_score")]
            avg_confidence = sum(scores) / max(len(scores), 1)

        confidence = (match_ratio * 0.4 + volume_factor * 0.3 + avg_confidence * 0.3)

        return {
            "checked": True,
            "supports_disaster": confidence > 0.4,
            "confidence": round(confidence, 3),
            "total_reports": total,
            "matching_predictions": len(matching_predictions),
            "match_ratio": round(match_ratio, 3),
            "emergency_reports": emergency_count,
            "avg_nlp_confidence": round(avg_confidence, 3),
            "detail": f"{len(matching_predictions)}/{total} reports match {disaster_type} "
                      f"({emergency_count} emergency reports)",
        }

    # ════════════════════════════════════════════════
    # SOURCE 2: Weather Verification
    # ════════════════════════════════════════════════
    def _verify_from_weather(self, event_id: str, disaster_type: str) -> Dict:
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=?", (event_id,))

        if not weather:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.0, "detail": "No weather data available"}

        # Analyze weather conditions relative to disaster type
        latest = weather[-1]
        rainfall = latest.get("rainfall_mm") or 0
        wind = latest.get("wind_speed_kmh") or 0
        humidity = latest.get("humidity_percent") or 0
        condition = (latest.get("weather_condition") or "").lower()

        supports = False
        confidence = 0.0
        reason = ""

        if disaster_type == "Flood":
            thresholds = DISASTER_PRONE_ZONES["Flood"]["weather_thresholds"]
            if rainfall >= thresholds["rainfall_mm_extreme"]:
                supports, confidence, reason = True, 0.95, f"Extreme rainfall: {rainfall}mm"
            elif rainfall >= thresholds["rainfall_mm_24h"]:
                supports, confidence, reason = True, 0.75, f"Heavy rainfall: {rainfall}mm"
            elif rainfall >= 50:
                supports, confidence, reason = True, 0.5, f"Moderate rainfall: {rainfall}mm"
            elif humidity > 90:
                supports, confidence = True, 0.3
                reason = f"Very high humidity ({humidity}%) with {condition}"
            else:
                reason = f"Rainfall {rainfall}mm below flood threshold"
        elif disaster_type == "Cyclone":
            if wind >= 90:
                supports, confidence, reason = True, 0.9, f"Cyclonic winds: {wind} km/h"
            elif wind >= 60:
                supports, confidence, reason = True, 0.7, f"Strong winds: {wind} km/h"
            elif wind >= 40:
                supports, confidence, reason = True, 0.4, f"Moderate winds: {wind} km/h"
            else:
                reason = f"Wind speed {wind} km/h below cyclonic threshold"
        elif disaster_type == "Forest Fire":
            temp = latest.get("temperature_c") or 0
            if humidity < 30 and temp > 35:
                supports, confidence = True, 0.8
                reason = f"Fire-prone conditions: {temp}°C, {humidity}% humidity"
            else:
                reason = f"Weather not typical for fire: {temp}°C, {humidity}% humidity"
        else:
            confidence = 0.3  # Weather may not directly indicate earthquakes/landslides
            reason = f"Weather assessment limited for {disaster_type}"

        return {
            "checked": True, "supports_disaster": supports,
            "confidence": round(confidence, 3),
            "rainfall_mm": rainfall, "wind_kmh": wind,
            "humidity_pct": humidity, "condition": condition,
            "detail": reason,
        }

    # ════════════════════════════════════════════════
    # SOURCE 3: Government Alerts
    # ════════════════════════════════════════════════
    def _verify_from_alerts(self, event_id: str) -> Dict:
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=?", (event_id,))

        if not alerts:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.0, "detail": "No government alerts found"}

        # Severity scoring
        severity_scores = {"Red Alert": 1.0, "Orange Alert": 0.8,
                           "Yellow Alert": 0.6, "Blue Alert": 0.4}
        max_severity = 0
        alert_sources = set()
        for a in alerts:
            sev = a.get("severity", "")
            for key, score in severity_scores.items():
                if key.lower() in sev.lower():
                    max_severity = max(max_severity, score)
            alert_sources.add(a.get("alert_source", "Unknown"))

        confidence = max_severity if max_severity > 0 else 0.5

        return {
            "checked": True,
            "supports_disaster": confidence > 0.3,
            "confidence": round(confidence, 3),
            "total_alerts": len(alerts),
            "alert_sources": list(alert_sources),
            "highest_severity": max_severity,
            "detail": f"{len(alerts)} government alert(s) from {', '.join(alert_sources)}",
        }

    # ════════════════════════════════════════════════
    # SOURCE 4: Satellite Analysis & Change Detection
    # ════════════════════════════════════════════════
    def _verify_from_satellite(self, event_id: str) -> Dict:
        analyses = execute_query(
            "SELECT * FROM satellite_analysis_results WHERE event_id=? AND analysis_type <> 'Water screen'", (event_id,))
        changes = execute_query(
            "SELECT * FROM change_detection_results WHERE event_id=?", (event_id,))

        if not analyses and not changes:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.0, "detail": "No satellite analysis or change detection results"}

        sat_confidence = 0.0
        change_confidence = 0.0
        details = []

        # 1. Evaluate Flood / Single Image Satellite Segmentation
        max_flooded_pct = 0.0
        if analyses:
            max_flooded_pct = max((a.get("flooded_percentage") or 0) for a in analyses)
            max_conf = max((a.get("confidence_score") or 0) for a in analyses)
            sat_confidence = min(max_flooded_pct / 40.0, 1.0) * 0.65 + max_conf * 0.35
            details.append(f"Satellite U-Net: {max_flooded_pct:.1f}% area inundated (conf: {max_conf:.2f})")

        # 2. Evaluate Pre/Post Disaster Change Detection
        max_change_pct = 0.0
        if changes:
            max_change_pct = max((c.get("changed_area_percentage") or 0) for c in changes)
            # Parse metadata if present
            cd_conf = 0.0
            cd_verdict = ""
            for c in changes:
                try:
                    meta = json.loads(c.get("metadata_json") or "{}")
                    cd_conf = max(cd_conf, float(meta.get("verification_confidence", 0.0)))
                    if not cd_verdict:
                        cd_verdict = meta.get("verification_verdict", "")
                except Exception:
                    pass

            if cd_conf <= 0:
                # Estimate confidence from percentage change
                cd_conf = min(max_change_pct / 30.0, 0.95) if max_change_pct >= 2.0 else 0.2

            change_confidence = cd_conf
            status_desc = f" [{cd_verdict}]" if cd_verdict else ""
            details.append(f"Change Detection: {max_change_pct:.1f}% pre/post shift{status_desc}")

        # Combine satellite evidence streams
        combined_confidence = max(sat_confidence, change_confidence)
        if sat_confidence > 0 and change_confidence > 0:
            # Multi-satellite corroboration bonus
            combined_confidence = min(combined_confidence + 0.10, 0.98)

        supports = (max_flooded_pct >= 4.0) or (max_change_pct >= 3.0) or (combined_confidence >= 0.45)

        return {
            "checked": True,
            "supports_disaster": supports,
            "confidence": round(combined_confidence, 3),
            "total_analyses": len(analyses),
            "total_change_detections": len(changes),
            "max_flooded_percentage": round(max_flooded_pct, 2),
            "max_change_percentage": round(max_change_pct, 2),
            "detail": " | ".join(details) if details else "Satellite data processed",
        }

    # ════════════════════════════════════════════════
    # SOURCE 5: Geographic Risk Assessment
    # ════════════════════════════════════════════════
    def _verify_geographic_risk(self, disaster_type: str, state: str, district: str) -> Dict:
        zone_info = DISASTER_PRONE_ZONES.get(disaster_type, {})
        high_risk_states = zone_info.get("high_risk_states", [])
        high_risk_districts = zone_info.get("high_risk_districts", [])

        state_risk = state in high_risk_states
        district_risk = district in high_risk_districts

        if district_risk:
            confidence = 0.9
            detail = f"{district}, {state} is a HIGH-RISK zone for {disaster_type}"
        elif state_risk:
            confidence = 0.7
            detail = f"{state} is a known {disaster_type}-prone state"
        else:
            confidence = 0.3
            detail = f"{state} is not in the high-risk list for {disaster_type} " \
                     f"(does not mean disaster cannot occur)"

        return {
            "checked": True, "supports_disaster": state_risk or district_risk,
            "confidence": round(confidence, 3),
            "state_in_high_risk": state_risk,
            "district_in_high_risk": district_risk,
            "detail": detail,
        }

    # ════════════════════════════════════════════════
    # SOURCE 6: Temporal Pattern Analysis
    # ════════════════════════════════════════════════
    def _verify_temporal_pattern(self, event_id: str) -> Dict:
        reports = execute_query(
            "SELECT report_timestamp FROM disaster_reports WHERE event_id=? "
            "AND report_timestamp IS NOT NULL AND report_timestamp != ''",
            (event_id,))

        if len(reports) < 3:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.3,
                    "detail": f"Only {len(reports)} timestamped reports — insufficient for pattern"}

        # Check if reports cluster within a short time window (surge = real event)
        timestamps = []
        for r in reports:
            ts = r.get("report_timestamp", "")
            if ts:
                try:
                    timestamps.append(datetime.fromisoformat(ts.replace("Z", "+00:00")))
                except (ValueError, TypeError):
                    pass

        if len(timestamps) < 3:
            return {"checked": True, "supports_disaster": False,
                    "confidence": 0.3, "detail": "Cannot parse enough timestamps"}

        timestamps.sort()
        # Calculate time span
        span = (timestamps[-1] - timestamps[0]).total_seconds() / 3600  # hours
        reports_per_hour = len(timestamps) / max(span, 0.1)

        # High report density in short time = real event
        if reports_per_hour > 5:
            confidence, supports = 0.9, True
            detail = f"Report surge: {reports_per_hour:.1f}/hr over {span:.1f} hours"
        elif reports_per_hour > 2:
            confidence, supports = 0.7, True
            detail = f"Elevated reports: {reports_per_hour:.1f}/hr over {span:.1f} hours"
        elif len(timestamps) >= 10:
            confidence, supports = 0.6, True
            detail = f"Sustained reports: {len(timestamps)} over {span:.1f} hours"
        else:
            confidence, supports = 0.4, False
            detail = f"Low density: {reports_per_hour:.1f}/hr — may be isolated reports"

        return {
            "checked": True, "supports_disaster": supports,
            "confidence": round(confidence, 3),
            "total_timestamped": len(timestamps),
            "time_span_hours": round(span, 1),
            "reports_per_hour": round(reports_per_hour, 2),
            "detail": detail,
        }

    # ════════════════════════════════════════════════
    # CONFIDENCE CALCULATION
    # ════════════════════════════════════════════════
    def _calculate_overall_confidence(self, evidence: Dict) -> tuple:
        """Calculate weighted overall confidence from all sources."""
        weights = {
            "nlp_analysis": 0.20,
            "weather_analysis": 0.20,
            "government_alerts": 0.25,  # Highest weight — official source
            "satellite_analysis": 0.15,
            "geographic_risk": 0.10,
            "temporal_consistency": 0.10,
        }

        total_weight = 0
        weighted_sum = 0
        confirming = 0

        for source, weight in weights.items():
            source_data = evidence.get(source, {})
            if source_data.get("checked", False):
                conf = source_data.get("confidence", 0)
                weighted_sum += conf * weight
                total_weight += weight
                if source_data.get("supports_disaster", False):
                    confirming += 1

        confidence = weighted_sum / max(total_weight, 0.01)

        # Determine status
        if confirming >= 4 and confidence >= 0.7:
            status = "CONFIRMED"
        elif confirming >= 3 and confidence >= 0.5:
            status = "LIKELY"
        elif confirming >= 2 and confidence >= 0.3:
            status = "POSSIBLE"
        else:
            status = "UNVERIFIED"

        return confidence, status

    @staticmethod
    def _confidence_label(c: float) -> str:
        if c >= 0.8: return "Very High"
        if c >= 0.6: return "High"
        if c >= 0.4: return "Moderate"
        if c >= 0.2: return "Low"
        return "Very Low"

    def _generate_summary(self, evidence, confidence, status, disaster_type) -> str:
        confirming = [k.replace("_", " ").title()
                      for k, v in evidence.items() if v.get("supports_disaster")]
        summary = (f"Disaster verification status: {status} "
                   f"(confidence: {confidence:.0%}). ")
        if confirming:
            summary += f"Supported by: {', '.join(confirming)}. "
        else:
            summary += "No data sources currently confirm an active disaster. "

        # Add specific recommendations
        if status == "CONFIRMED":
            summary += "Multiple independent sources confirm the disaster. Emergency response recommended."
        elif status == "LIKELY":
            summary += "Strong indications of disaster. Field verification recommended."
        elif status == "POSSIBLE":
            summary += "Some indicators present. More data collection needed."
        else:
            summary += "Insufficient evidence. Continue monitoring and data collection."

        return summary

    def _get_event(self, event_id: str) -> Optional[Dict]:
        from database.db_manager import get_disaster_event
        return get_disaster_event(event_id)
