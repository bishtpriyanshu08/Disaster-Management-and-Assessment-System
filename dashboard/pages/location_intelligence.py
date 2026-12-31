"""Dashboard Page 7: Location Intelligence"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, disclaimer


def render_location_intelligence():
    page_header("Location Intelligence",
                "Extract and geocode disaster locations from text using NLP and Indian gazetteer", "📍")
    event_id = st.session_state.get("selected_event_id")

    tab1, tab2 = st.tabs(["Extract Locations", "Identified Locations"])

    with tab1:
        text = st.text_area("Enter text to extract locations:", height=100,
                            placeholder="e.g., People are trapped near Haldwani after heavy rainfall in Nainital district...")
        if st.button("📍 Extract Locations") and text:
            from modules.location_intelligence.location_extractor import LocationExtractor
            extractor = LocationExtractor()
            if event_id:
                results = extractor.process_text_locations(text, event_id)
            else:
                results = extractor.extract_locations(text)
                for r in results:
                    resolved = extractor.resolve_location(r["name"])
                    r.update(resolved)

            if results:
                for loc in results:
                    with st.expander(f"📍 {loc.get('name', 'Unknown')} - {loc.get('geocoding_status', '')}"):
                        c1, c2 = st.columns(2)
                        with c1:
                            st.write(f"**State:** {loc.get('state', 'N/A')}")
                            st.write(f"**District:** {loc.get('district', 'N/A')}")
                            st.write(f"**Type:** {loc.get('type', 'N/A')}")
                        with c2:
                            st.write(f"**Latitude:** {loc.get('latitude', 'Unresolved')}")
                            st.write(f"**Longitude:** {loc.get('longitude', 'Unresolved')}")
                            st.write(f"**Confidence:** {loc.get('confidence_score', 'N/A')}")
                            st.write(f"**Source:** {loc.get('geocoding_source', 'N/A')}")
            else:
                st.info("No locations found in the text")

    with tab2:
        if not event_id:
            st.info("Select an event")
        else:
            _render_saved_locations(event_id)

    disclaimer()


def _render_saved_locations(event_id: str):
    from database.db_manager import execute_query
    locations = execute_query(
        "SELECT * FROM geographical_locations WHERE event_id=? ORDER BY created_at DESC", (event_id,))
    if locations:
        import pandas as pd
        df = pd.DataFrame(locations)
        cols = [c for c in ["location_name", "state", "district", "latitude", "longitude",
                            "geocoding_status", "confidence_score"] if c in df.columns]
        st.dataframe(df[cols], use_container_width=True)

        resolved = [loc for loc in locations if loc.get("latitude") and loc.get("longitude")]
        if resolved:
            st.subheader("Locations Map")
            try:
                import folium
                from streamlit_folium import st_folium
                m = folium.Map(location=[resolved[0]["latitude"], resolved[0]["longitude"]], zoom_start=10)
                for loc in resolved:
                    folium.Marker(
                        [loc["latitude"], loc["longitude"]],
                        popup=loc.get("location_name", ""),
                        tooltip=loc.get("location_name", ""),
                    ).add_to(m)
                st_folium(m, width=800, height=400)
            except ImportError:
                map_df = pd.DataFrame(resolved)
                st.map(map_df[["latitude", "longitude"]])
    else:
        st.info("No locations extracted yet")
