"""Dashboard Page 12: Interactive GIS Map — with Bhuvan Satellite Layer"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_gis_map():
    page_header("Interactive GIS Map",
                "Multi-layer geospatial view with ISRO Bhuvan satellite overlay", "🗺️")

    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        alert_banner("Open Earth Review to explore without an event, or select an event here.", "info")
        return

    # Map layer toggles
    section_header("🎛️", "Map Layers")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        show_bhuvan = st.checkbox("🇮🇳 Bhuvan Satellite", value=True)
    with c2:
        show_hospitals = st.checkbox("🏥 Hospitals", value=True)
    with c3:
        show_shelters = st.checkbox("🏠 Shelters", value=True)
    with c4:
        show_reports = st.checkbox("📍 Report Locations", value=True)

    try:
        from modules.geospatial.geo_engine import GeoEngine
        from streamlit_folium import st_folium
        import folium

        engine = GeoEngine()
        disaster_map = engine.create_disaster_map(
            event_id, hospitals_on=show_hospitals, shelters_on=show_shelters,
            reports_on=show_reports, satellite_on=show_bhuvan)
        hit = st_folium(disaster_map, width=1200, height=650, returned_objects=["last_clicked"])
        if hit.get("last_clicked"):
            point = hit["last_clicked"]
            st.session_state.gis_pick = (point["lat"], point["lng"])
            st.success(f"Selected {point['lat']:.5f}, {point['lng']:.5f}. Open Earth Review for satellite history.")

        # Legend
        st.markdown("""
        <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:1rem;margin-top:1rem;">
            <strong style="font-size:0.9rem;">Map Legend</strong><br>
            <div style="display:flex;flex-wrap:wrap;gap:1rem;margin-top:0.5rem;font-size:0.8rem;">
                <span>🔴 Disaster Center</span>
                <span>🟢 Hospitals</span>
                <span>🏠 Shelters (Unverified)</span>
                <span>🟡 Emergency Reports</span>
                <span>🔵 Flood Reports</span>
                <span>🛣️ Roads</span>
                <span>⛔ Blocked Roads</span>
                <span>🇮🇳 Bhuvan Layer (toggle in layer control ↗️)</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    except ImportError:
        st.warning("Install `streamlit-folium` for interactive maps: `pip install streamlit-folium`")
        from database.db_manager import execute_query
        import pandas as pd
        event = execute_query("SELECT latitude, longitude FROM disaster_events WHERE event_id=?", (event_id,))
        if event and event[0].get("latitude"):
            st.map(pd.DataFrame([{"lat": event[0]["latitude"], "lon": event[0]["longitude"]}]))

    disclaimer()
