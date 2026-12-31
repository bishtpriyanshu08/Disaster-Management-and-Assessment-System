"""Dashboard Page 11: Infrastructure Intelligence"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_infrastructure():
    page_header("Infrastructure Intelligence",
                "Hospitals, shelters, roads, and critical assets near the disaster zone", "🏗️")
    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("Select a disaster event")
        return

    from modules.infrastructure.infrastructure_manager import InfrastructureManager
    im = InfrastructureManager()
    summary = im.get_infrastructure_summary(event_id)

    # Metrics
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("🏥 Hospitals", summary.get("hospitals", 0))
    c2.metric("🏠 Shelters", summary.get("shelters", 0))
    c3.metric("🛣️ Roads", summary.get("roads", 0))
    c4.metric("⛔ Blocked Roads", summary.get("blocked_roads", 0))
    infra_total = sum(summary.get("infrastructure_by_type", {}).values())
    c5.metric("🏗️ Other Assets", infra_total)

    tab1, tab2, tab3, tab4 = st.tabs(["Hospitals", "Shelters", "Roads", "Other Infrastructure"])

    from database.db_manager import execute_query

    with tab1:
        hospitals = execute_query("SELECT * FROM hospitals WHERE event_id=?", (event_id,))
        if hospitals:
            import pandas as pd
            df = pd.DataFrame(hospitals)
            cols = [c for c in ["hospital_name","hospital_type","beds","district","distance_to_event_km","verification_status"] if c in df.columns]
            st.dataframe(df[cols], use_container_width=True)
        else:
            st.info("No hospitals registered")
            if st.button("🏥 Generate Demo Hospitals"):
                event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
                if event:
                    e = event[0]
                    im.create_demo_infrastructure(event_id, e.get("latitude",29.2), e.get("longitude",79.5), e["state"], e.get("district",""))
                    st.success("Demo infrastructure created!")
                    st.rerun()

    with tab2:
        shelters = execute_query("SELECT * FROM shelters WHERE event_id=?", (event_id,))
        if shelters:
            for s in shelters:
                status = s.get("verification_status", "Unverified")
                icon = "✅" if "Verified" in status and "Un" not in status else "⚠️"
                st.markdown(f"{icon} **{s.get('shelter_name', '')}** - Capacity: {s.get('capacity', 'N/A')} - Status: {status}")
        else:
            st.info("No shelters registered. Shelter information unavailable for this area.")
            if st.button("🏠 Generate Demo Shelters"):
                event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
                if event:
                    im.create_demo_shelters(event_id, event[0]["state"], event[0].get("district",""))
                    st.success("Demo shelters added (UNVERIFIED)")
                    st.rerun()

    with tab3:
        roads = execute_query("SELECT * FROM road_network WHERE event_id=?", (event_id,))
        if roads:
            for r in roads:
                blocked = r.get("is_blocked", 0)
                icon = "⛔" if blocked else "🛣️"
                status = "BLOCKED" if blocked else r.get("road_condition", "Unknown")
                st.markdown(f"{icon} **{r.get('road_name', '')}** ({r.get('road_type','')}) - {status} - {r.get('length_km','?')} km")
        else:
            st.info("No road data")

    with tab4:
        assets = execute_query("SELECT * FROM infrastructure_assets WHERE event_id=?", (event_id,))
        if assets:
            import pandas as pd
            df = pd.DataFrame(assets)
            cols = [c for c in ["asset_name","asset_type","district","operational_status","potentially_affected"] if c in df.columns]
            st.dataframe(df[cols], use_container_width=True)

    disclaimer()
