"""Dashboard Page 1: Disaster Overview — Professional Command Center"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, stat_card, stat_row, section_header, alert_banner, disclaimer, status_dot, priority_badge


def render_overview():
    event_id = st.session_state.get("selected_event_id")

    if not event_id:
        page_header("AI Disaster Intelligence System",
                     "India's Integrated Emergency Response Platform", "🛡️")
        st.markdown("---")

        # Welcome cards
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(stat_card("🛰️", "Satellite", "Analysis & Flood Detection", "blue"), unsafe_allow_html=True)
        with c2:
            st.markdown(stat_card("🧠", "NLP", "Disaster Report Classification", "purple"), unsafe_allow_html=True)
        with c3:
            st.markdown(stat_card("📍", "GIS", "Geospatial Intelligence", "green"), unsafe_allow_html=True)
        with c4:
            st.markdown(stat_card("🚨", "Priority", "Emergency Response Engine", "red"), unsafe_allow_html=True)

        st.markdown("")
        alert_banner("Create a disaster event in <strong>Event Management</strong> to begin, "
                     "or click <strong>Generate Demo Scenario</strong> for a demonstration.", "info")

        col1, col2 = st.columns(2)
        with col1:
            section_header("🎯", "System Capabilities")
            st.markdown("""
            | Module | Technology | Purpose |
            |--------|-----------|---------|
            | Satellite Analysis | U-Net, OpenCV | Flood segmentation from SAR imagery |
            | NLP Intelligence | TF-IDF + Logistic Regression | Classify disaster reports (10 categories) |
            | Location Engine | spaCy NER + India Gazetteer | Extract & geocode locations from text |
            | Bhuvan Integration | ISRO WMS API | Indian satellite imagery overlay |
            | Population Analysis | Census 2011 | Estimate exposed population |
            | Weather Monitoring | IMD / OpenWeatherMap | Extreme weather risk scoring |
            | Infrastructure | OSM + Manual | Hospitals, shelters, roads |
            | Verification Engine | Multi-source | Cross-validate disaster with 6 sources |
            """)

        with col2:
            section_header("📡", "Data Sources")
            sources = [
                ("🛰️ ISRO Bhuvan / Bhoonidhi", "Indian satellite imagery"),
                ("🛰️ Copernicus / Sentinel", "SAR & optical imagery"),
                ("🌐 NASA Earthdata / USGS", "Landsat, global imagery"),
                ("📊 Census of India 2011", "Population data"),
                ("🗺️ OpenStreetMap", "Infrastructure, roads, facilities"),
                ("🌦️ IMD / OpenWeatherMap", "Weather & warnings"),
                ("📢 NDMA SACHET", "Government disaster alerts"),
                ("📱 Social Media / CSV", "Disaster reports import"),
            ]
            for icon_name, desc in sources:
                st.markdown(f"- **{icon_name}** — {desc}")

        disclaimer()
        return

    # ── Active Event Overview ──
    from modules.disaster_events.event_manager import EventManager
    em = EventManager()
    event = em.get_event(event_id)
    if not event:
        st.error("Event not found")
        return

    stats = em.get_event_statistics(event_id)
    completeness = em.get_data_completeness(event_id)

    # Page header with event info
    status = event.get("disaster_status", "Active")
    page_header(
        f"{event['disaster_type']} — {event.get('city', event.get('district', ''))}",
        f"Event {event_id} · {event.get('district', '')}, {event['state']} · Status: {status}",
        "🎯"
    )

    # Key metrics row
    stat_row([
        stat_card("📋", stats.get("total_reports", 0), "Total Reports", "blue"),
        stat_card("🆘", stats.get("rescue_reports", 0), "Rescue Alerts", "red"),
        stat_card("🏥", stats.get("medical_reports", 0), "Medical Cases", "orange"),
        stat_card("🛰️", stats.get("satellite_images", 0), "Sat. Images", "purple"),
        stat_card("🏥", stats.get("hospitals", 0), "Hospitals", "green"),
        stat_card("📊", f'{completeness.get("overall_percentage", 0)}%', "Data Complete", "blue"),
    ])

    st.markdown("")

    # Two-column layout: Data Status + Priority + Verification
    col_left, col_right = st.columns([1, 1])

    with col_left:
        section_header("📊", "Data Collection Status")
        for key, status_val in completeness.items():
            if key == "overall_percentage":
                continue
            icon = "✅" if status_val in ("Available", "Complete") else "⬜"
            st.markdown(f"{icon} **{key.replace('_', ' ').title()}**: {status_val}")

        # Verification status
        st.markdown("")
        section_header("✅", "Disaster Verification")
        try:
            from modules.disaster_verification.verification_engine import DisasterVerificationEngine
            engine = DisasterVerificationEngine()
            vr = engine.verify_disaster(event_id)
            vstatus = vr.get("verification_status", "UNVERIFIED")
            vconf = vr.get("overall_confidence", 0)
            colors = {"CONFIRMED": "#16A34A", "LIKELY": "#EA580C",
                      "POSSIBLE": "#D97706", "UNVERIFIED": "#94A3B8"}
            st.markdown(f"""
            <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:1rem;margin-top:0.5rem;">
                <div style="font-size:1.3rem;font-weight:800;color:{colors.get(vstatus, '#94A3B8')};">{vstatus}</div>
                <div style="font-size:0.85rem;color:#6B7B8D;margin-top:4px;">
                    Confidence: {vconf:.0%} · {vr.get('data_sources_confirming', 0)}/{vr.get('data_sources_checked', 0)} sources confirm
                </div>
                <div style="font-size:0.8rem;color:#475569;margin-top:6px;">{vr.get('summary', '')}</div>
            </div>
            """, unsafe_allow_html=True)
        except Exception as e:
            st.info(f"Verification unavailable: {e}")

    with col_right:
        section_header("🚨", "Emergency Priorities")
        from database.db_manager import execute_query
        priorities = execute_query(
            "SELECT priority_level, COUNT(*) as c FROM emergency_priorities WHERE event_id=? GROUP BY priority_level",
            (event_id,))
        if priorities:
            for p in priorities:
                level = p["priority_level"]
                st.markdown(f"{priority_badge(level)} **{p['c']}** location(s)",
                            unsafe_allow_html=True)
        else:
            st.info("Run assessment to calculate priorities")

        st.markdown("")
        section_header("📢", "Government Alerts")
        alerts = execute_query(
            "SELECT * FROM government_alerts WHERE event_id=? ORDER BY issued_date DESC LIMIT 3",
            (event_id,))
        if alerts:
            for a in alerts:
                sev = a.get("severity", "")
                if "Red" in sev:
                    alert_banner(f"<strong>{sev}</strong>: {a.get('title', 'Alert')}", "critical")
                elif "Orange" in sev:
                    alert_banner(f"<strong>{sev}</strong>: {a.get('title', 'Alert')}", "high")
                else:
                    alert_banner(f"<strong>{sev}</strong>: {a.get('title', 'Alert')}", "info")
        else:
            st.info("No government alerts")

    # Quick actions
    st.markdown("---")
    section_header("⚡", "Quick Actions")
    qa1, qa2, qa3, qa4 = st.columns(4)
    with qa1:
        if st.button("🔄 Run Full Assessment", use_container_width=True, type="primary"):
            with st.spinner("Running full assessment pipeline..."):
                from modules.orchestration.orchestrator import DisasterOrchestrator
                orch = DisasterOrchestrator(event_id)
                results = orch.run_full_assessment()
                st.success("Assessment complete!")
                st.rerun()
    with qa2:
        if st.button("📊 Generate Demo Data", use_container_width=True):
            with st.spinner("Generating demonstration scenario..."):
                from modules.orchestration.demo_data import DemoDataGenerator
                gen = DemoDataGenerator()
                new_id = gen.generate_complete_demo()
                st.success(f"Demo created: {new_id}")
                st.rerun()
    with qa3:
        if st.button("✅ Verify Disaster", use_container_width=True):
            st.info("Go to **Disaster Verification** page for full analysis")
    with qa4:
        if st.button("📄 Export Report", use_container_width=True):
            st.info("Go to **Reports & Export** page")

    disclaimer()
