"""Dashboard Page 2: Disaster Event Management"""
import streamlit as st
import sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import DISASTER_TYPES, INDIAN_STATES, DISASTER_STATUSES
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_event_management():
    page_header("Disaster Event Management",
                "Create, edit, and manage disaster events across India", "📋")

    tab1, tab2, tab3 = st.tabs(["Create Event", "Edit Event", "All Events"])

    with tab1:
        st.subheader("Create New Disaster Event")
        with st.form("create_event"):
            c1, c2 = st.columns(2)
            with c1:
                dtype = st.selectbox("Disaster Type", DISASTER_TYPES)
                state = st.selectbox("State", INDIAN_STATES)
                district = st.text_input("District")
                city = st.text_input("City / Affected Region")
            with c2:
                lat = st.number_input("Latitude", value=28.6139, format="%.4f", min_value=6.0, max_value=37.0)
                lon = st.number_input("Longitude", value=77.2090, format="%.4f", min_value=68.0, max_value=98.0)
                start_date = st.date_input("Disaster Start Date", datetime.now())
                status = st.selectbox("Status", DISASTER_STATUSES)
            description = st.text_area("Description")

            submitted = st.form_submit_button("🆕 Create Event", use_container_width=True)
            if submitted:
                if not state:
                    st.error("State is required")
                else:
                    from modules.disaster_events.event_manager import EventManager
                    em = EventManager()
                    eid = em.create_event(
                        disaster_type=dtype, state=state, district=district,
                        city=city, latitude=lat if lat != 0 else None,
                        longitude=lon if lon != 0 else None,
                        description=description,
                        start_date=start_date.strftime("%Y-%m-%d"),
                        status=status)
                    st.success(f"✅ Created event: **{eid}**")
                    st.rerun()

        # Quick demo
        st.markdown("---")
        if st.button("🎮 Generate Complete Demo Scenario", use_container_width=True):
            with st.spinner("Generating Uttarakhand flood demonstration..."):
                from modules.orchestration.demo_data import DemoDataGenerator
                gen = DemoDataGenerator()
                eid = gen.generate_complete_demo()
                st.success(f"Demo scenario created: **{eid}**")
                st.rerun()

    with tab2:
        event_id = st.session_state.get("selected_event_id")
        from modules.disaster_events.event_manager import EventManager
        em = EventManager()
        if not event_id:
            st.info("Select an event from the sidebar")
            event = None
        else:
            event = em.get_event(event_id)
            if not event:
                st.error("Event not found")
        if event:
            st.subheader(f"Edit: {event_id}")
            edit_lat = float(event.get("latitude") or 28.6139)
            edit_lon = float(event.get("longitude") or 77.2090)
            if not (6.0 <= edit_lat <= 37.0):
                edit_lat = 28.6139
            if not (68.0 <= edit_lon <= 98.0):
                edit_lon = 77.2090
            with st.form("edit_event"):
                c1, c2 = st.columns(2)
                with c1:
                    new_status = st.selectbox("Status", DISASTER_STATUSES,
                        index=DISASTER_STATUSES.index(event.get("disaster_status", "Active"))
                        if event.get("disaster_status") in DISASTER_STATUSES else 0)
                    new_desc = st.text_area("Description", value=event.get("description", ""))
                with c2:
                    new_lat = st.number_input("Latitude", value=edit_lat, format="%.4f", min_value=6.0, max_value=37.0)
                    new_lon = st.number_input("Longitude", value=edit_lon, format="%.4f", min_value=68.0, max_value=98.0)
                if st.form_submit_button("Update Event", use_container_width=True):
                    em.update_event(event_id, {
                        "disaster_status": new_status,
                        "description": new_desc,
                        "latitude": new_lat,
                        "longitude": new_lon,
                    })
                    st.success("Event updated!")
                    st.rerun()

    with tab3:
        from modules.disaster_events.event_manager import EventManager
        events = EventManager().list_events()
        if events:
            import pandas as pd
            df = pd.DataFrame(events)
            display_cols = [c for c in ["event_id", "disaster_type", "state", "district",
                           "city", "disaster_status", "reported_date"] if c in df.columns]
            st.dataframe(df[display_cols], use_container_width=True)
        else:
            st.info("No events yet. Create one above.")

    disclaimer()
