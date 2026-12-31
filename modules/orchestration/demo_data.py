"""
Demo Data Generator - Creates a complete demonstration scenario.
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import get_logger
from database.db_manager import execute_insert, execute_query

logger = get_logger(__name__)


class DemoDataGenerator:
    """Generates complete demonstration scenario for the system."""

    def generate_complete_demo(self) -> str:
        """Generate full Uttarakhand flood demo scenario. Returns event_id."""
        logger.info("Generating complete demonstration scenario...")

        # 1. Create disaster event
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        event_id = em.create_event(
            disaster_type="Flood",
            state="Uttarakhand",
            district="Nainital",
            city="Haldwani",
            latitude=29.2183,
            longitude=79.5130,
            description="[DEMONSTRATION DATA] Severe flooding in Haldwani and surrounding areas "
                       "of Nainital District, Uttarakhand due to extremely heavy rainfall and "
                       "overflowing of Gaula River. Multiple settlements affected.",
            start_date=datetime.now().strftime("%Y-%m-%d"),
            status="Active",
        )
        logger.info(f"Created demo event: {event_id}")

        # 2. Add disaster reports
        self._add_demo_reports(event_id)

        # 3. Add weather data
        from modules.weather_analysis.weather_analyzer import WeatherAnalyzer
        wa = WeatherAnalyzer()
        wa.create_demo_weather_data(event_id, "Haldwani", "Flood", 29.2183, 79.5130)

        # 4. Add government alerts
        wa.create_demo_alerts(event_id, "Flood", "Uttarakhand", "Nainital")

        # 5. Add infrastructure
        from modules.infrastructure.infrastructure_manager import InfrastructureManager
        im = InfrastructureManager()
        im.create_demo_infrastructure(event_id, 29.2183, 79.5130, "Uttarakhand", "Nainital")

        # 6. Add shelters
        im.create_demo_shelters(event_id, "Uttarakhand", "Nainital", 29.2183, 79.5130)

        # Report a road blockage
        roads = execute_query("SELECT road_id FROM road_network WHERE event_id=? LIMIT 1", (event_id,))
        if roads:
            im.report_road_blockage(roads[0]["road_id"], "DEMONSTRATION DATA", event_id)

        # 7. Add population data
        from modules.population_analysis.population_analyzer import PopulationAnalyzer
        pa = PopulationAnalyzer()
        pa.create_demo_population_data("Uttarakhand", "Nainital", event_id)

        # 8. Run NLP analysis
        from modules.orchestration.orchestrator import DisasterOrchestrator
        orch = DisasterOrchestrator(event_id)
        try:
            orch.run_nlp_analysis()
        except Exception as e:
            logger.warning(f"NLP analysis during demo: {e}")

        # 9. Run location extraction
        try:
            orch.run_location_extraction()
        except Exception as e:
            logger.warning(f"Location extraction during demo: {e}")

        # 10. Run population exposure
        try:
            orch.run_population_analysis()
        except Exception as e:
            logger.warning(f"Population analysis during demo: {e}")

        # 11. Calculate priorities
        try:
            orch.run_priority_assessment()
        except Exception as e:
            logger.warning(f"Priority calculation during demo: {e}")

        # 12. Generate recommendations
        try:
            orch.run_recommendations()
        except Exception as e:
            logger.warning(f"Recommendations during demo: {e}")

        from database.db_manager import update_disaster_event
        update_disaster_event(event_id, {
            "data_collection_status": "Complete",
            "disaster_status": "Active",
        })

        logger.info(f"Complete demo scenario generated: {event_id}")
        return event_id

    def _add_demo_reports(self, event_id: str):
        """Add demonstration disaster reports."""
        from database.db_manager import insert_disaster_report

        reports = [
            # Flood reports
            "[DEMO] Massive flooding reported in Haldwani city, water level rising rapidly in residential areas near Gaula River",
            "[DEMO] Several villages submerged near Lalkuan due to continuous heavy rainfall, hundreds displaced",
            "[DEMO] Flood waters entered Kathgodam town, railway station area waterlogged, trains cancelled",
            "[DEMO] River Gaula overflowing at multiple points near Haldwani, embankments breached",
            "[DEMO] Flash floods hit settlements along Nainital-Haldwani road, vehicles stranded",
            "[DEMO] Water level continues to rise in low-lying areas of Haldwani, situation critical",
            "[DEMO] Agricultural fields completely submerged in areas around Ranibagh, crops destroyed",
            "[DEMO] Severe flooding reported in multiple wards of Haldwani Municipal Corporation area",
            # Rescue reports
            "[DEMO] URGENT: Family of 5 trapped on rooftop near Gaula bridge Haldwani, need rescue boat immediately",
            "[DEMO] SOS: People stranded on island in middle of Gaula river near Kathgodam, helicopter rescue needed",
            "[DEMO] Children trapped in school building near Haldwani bus stand, water rising fast, please send help",
            "[DEMO] Elderly residents stranded in flooded colony near Banbhoolpura Haldwani, cannot evacuate",
            "[DEMO] Urgent rescue needed: Multiple families surrounded by flood water in Mukhani area Haldwani",
            # Medical emergency reports
            "[DEMO] Injured people need medical help in Haldwani flood area, ambulance cannot reach due to waterlogging",
            "[DEMO] Medical emergency: Pregnant woman needs hospital, roads to Sushila Tiwari Hospital flooded",
            "[DEMO] Snake bites reported in flooded areas of Haldwani, need anti-venom and medical team",
            "[DEMO] Outbreak of waterborne diseases in temporary relief camp near Bhimtal, doctors needed urgently",
            # Road blockage reports
            "[DEMO] NH9 completely blocked near Haldwani due to landslide and flooding, all traffic diverted",
            "[DEMO] Bridge at Ranibagh partially damaged by flood water, vehicles cannot cross, road closed",
            "[DEMO] Road to Nainital blocked after landslide near Kathgodam, heavy equipment needed for clearing",
            "[DEMO] Multiple roads flooded in Haldwani city, traffic at complete standstill in several areas",
            # Infrastructure damage
            "[DEMO] Retaining wall collapsed near Haldwani bus station due to flooding, buildings at risk",
            "[DEMO] Power lines down in multiple areas of Haldwani, electricity supply disrupted for thousands",
            "[DEMO] Water supply pipeline damaged by flood waters in Kathgodam, drinking water shortage",
            # Landslide reports
            "[DEMO] Major landslide on road to Mukteshwar from Haldwani, debris blocking highway completely",
            "[DEMO] Hillside collapsed near Bhimtal after continuous rainfall, two houses buried under debris",
            "[DEMO] Continuous rain triggers multiple small landslides on Haldwani-Nainital road",
            # Normal/irrelevant
            "[DEMO] Weather forecast says rain will reduce by tomorrow in Uttarakhand region",
            "[DEMO] Relief materials being distributed at Community Hall Haldwani by NGO volunteers",
            "[DEMO] NDRF teams arrived in Haldwani for rescue operations, coordination underway",
        ]

        for text in reports:
            insert_disaster_report({
                "event_id": event_id,
                "source_type": "Demonstration Data",
                "source_name": "Demo Generator",
                "original_text": text,
                "cleaned_text": text.replace("[DEMO] ", ""),
                "report_timestamp": datetime.now().isoformat(),
                "data_verification_status": "Simulated Demonstration Data",
            })
        logger.info(f"Added {len(reports)} demo reports for {event_id}")

    def generate_mini_demo(self) -> str:
        """Generate a minimal demo for quick testing."""
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        event_id = em.create_event(
            disaster_type="Flood", state="Uttarakhand", district="Nainital",
            city="Haldwani", latitude=29.2183, longitude=79.5130,
            description="[DEMO] Mini test scenario", status="Active",
        )
        from database.db_manager import insert_disaster_report
        insert_disaster_report({
            "event_id": event_id, "source_type": "Demo",
            "original_text": "[DEMO] Flooding in Haldwani, people need rescue",
            "data_verification_status": "Simulated Demonstration Data",
        })
        return event_id

    def clear_demo_data(self, event_id: str):
        """Remove all data for a demo event."""
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        em.delete_event(event_id)
        logger.info(f"Cleared demo data for {event_id}")
