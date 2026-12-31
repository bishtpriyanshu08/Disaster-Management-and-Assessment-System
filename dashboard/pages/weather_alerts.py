"""Dashboard Page 10: Weather & Alerts"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, disclaimer


def render_weather_alerts():
    page_header("Weather & Disaster Alerts",
                "Weather observations, government alerts, and risk assessment from IMD, CWC, and NDMA", "🌦️")
    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("Select a disaster event")
        return

    from modules.weather_analysis.weather_analyzer import WeatherAnalyzer
    wa = WeatherAnalyzer()
    summary = wa.get_weather_summary(event_id)

    tab1, tab2, tab3 = st.tabs(["Weather Data", "Government Alerts", "Risk Assessment"])

    with tab1:
        if summary["weather_observations"]:
            latest = summary["weather_observations"][0]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("🌡️ Temperature", f"{latest.get('temperature_c', 'N/A')}°C")
            c2.metric("💧 Rainfall", f"{latest.get('rainfall_mm', 'N/A')} mm")
            c3.metric("💨 Wind", f"{latest.get('wind_speed_kmh', 'N/A')} km/h")
            c4.metric("💦 Humidity", f"{latest.get('humidity_percent', 'N/A')}%")
            st.markdown(f"**Condition:** {latest.get('weather_condition', 'N/A')}")
            st.markdown(f"**Location:** {latest.get('location_name', 'N/A')}")
            st.markdown(f"**Source:** {latest.get('data_source', 'N/A')}")
            st.markdown(f"**Status:** {latest.get('data_status', 'N/A')}")
        else:
            st.info("No weather data available")
        from database.db_manager import get_disaster_event
        event = get_disaster_event(event_id)
        if "[DEMONSTRATION DATA]" not in (event.get("description") or ""):
            st.caption("Current conditions at the incident point. Coordinates are sent to the weather provider. This is not historical weather.")
            if st.button("Refresh current weather"):
                if event["latitude"] is None or event["longitude"] is None:
                    st.warning("Set the incident location first.")
                else:
                    result = wa.fetch_weather(event["latitude"], event["longitude"])
                    if result.get("status") == "live":
                        result.update(location_name=event["city"] or event["district"],
                                      latitude=event["latitude"], longitude=event["longitude"])
                        wa.import_weather_data(result, event_id)
                        st.session_state.pop("verification_result", None)
                        st.rerun()
                    else:
                        st.warning(result["message"])

    with tab2:
        alerts = summary.get("government_alerts", [])
        if alerts:
            for a in alerts:
                sev = a.get("severity", "")
                if "Red" in sev:
                    st.error(f"🔴 **{a.get('title', 'Alert')}**")
                elif "Orange" in sev:
                    st.warning(f"🟠 **{a.get('title', 'Alert')}**")
                else:
                    st.info(f"🟡 **{a.get('title', 'Alert')}**")
                st.markdown(f"{a.get('description', '')}")
                st.caption(f"Source: {a.get('alert_source', '')} | Issued: {a.get('issued_date', '')}")
                st.markdown("---")
        else:
            st.info("No government alerts")
    with tab3:
        risk = summary.get("risk_assessment", {})
        if risk.get("risk_level") != "Unknown":
            level = risk["risk_level"]
            emoji = {"Critical":"🔴","High":"🟠","Medium":"🟡","Low":"🟢"}.get(level,"⚪")
            st.markdown(f"### {emoji} Weather Risk: **{level}** (Score: {risk.get('risk_score', 0)}/100)")
            st.markdown(f"**Method:** {risk.get('scoring_method', '')}")
            st.markdown("**Contributing Factors:**")
            for f in risk.get("factors", []):
                st.markdown(f"- {f}")
        else:
            st.info("Add weather data or alerts to calculate risk")

    disclaimer()
