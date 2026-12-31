"""Dashboard Page 13: Emergency Priority Engine"""
import streamlit as st
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_emergency_priority():
    page_header("Emergency Priority Engine",
                "AI-powered priority scoring using 9 weighted factors for resource allocation", "🚨")
    alert_banner("AI Generated Prediction — Requires Human Verification Before Any Action", "critical")

    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("👈 Select a disaster event from the sidebar.")
        return

    from database.db_manager import execute_query
    from modules.emergency_priority.priority_engine import PriorityEngine
    engine = PriorityEngine()

    # ── Action buttons ──
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔄 Calculate / Recalculate Priorities", use_container_width=True):
            with st.spinner("Calculating priorities from all available data..."):
                results = engine.calculate_all_priorities(event_id)
                st.success(f"Calculated priorities for {len(results)} location(s)")
                st.rerun()
    with col_b:
        if st.button("🗑️ Clear Previous Priorities", use_container_width=True):
            from database.db_manager import execute_insert
            execute_insert("DELETE FROM emergency_priorities WHERE event_id=?", (event_id,))
            st.info("Previous priority records cleared. Recalculate to generate new ones.")
            st.rerun()

    st.markdown("---")

    # ── Load priorities ──
    priorities = execute_query(
        "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
        (event_id,))

    if not priorities:
        st.warning("No priorities calculated yet. Click **Calculate Priorities** above.")
        _show_scoring_formula()
        return

    # ── Summary metrics ──
    total = len(priorities)
    critical = sum(1 for p in priorities if p["priority_level"] == "Critical")
    high = sum(1 for p in priorities if p["priority_level"] == "High")
    medium = sum(1 for p in priorities if p["priority_level"] == "Medium")
    low = sum(1 for p in priorities if p["priority_level"] == "Low")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Locations", total)
    c2.metric("🔴 Critical", critical)
    c3.metric("🟠 High", high)
    c4.metric("🟡 Medium", medium)
    c5.metric("🟢 Low", low)

    st.markdown("---")

    # ── Tabs ──
    tab_list, tab_detail, tab_formula = st.tabs(
        ["📋 Priority List", "🔍 Detailed Evidence", "📐 Scoring Formula"])

    # ── TAB 1: Priority list ──
    with tab_list:
        for p in priorities:
            level = p["priority_level"]
            emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}.get(level, "⚪")
            score = p.get("priority_score", 0)
            loc = p.get("location_name") or "Event-Level"
            with st.expander(f"{emoji} [{level}] {loc} — Score: {score}/100", expanded=(level == "Critical")):
                mc1, mc2, mc3 = st.columns(3)
                mc1.metric("Priority Score", f"{score}/100")
                mc2.metric("Priority Level", level)
                mc3.metric("Weather Severity", p.get("weather_severity", "Unknown"))

                st.markdown("**Contributing factors:**")
                fc1, fc2 = st.columns(2)
                with fc1:
                    st.markdown(f"- 🌊 Flood factor: `{p.get('flood_area_factor', 0):.4f}`")
                    st.markdown(f"- 👥 Population factor: `{p.get('population_factor', 0):.4f}`")
                    st.markdown(f"- 🆘 Rescue reports: `{p.get('rescue_reports_count', 0)}`")
                    st.markdown(f"- 🏥 Medical reports: `{p.get('medical_reports_count', 0)}`")
                with fc2:
                    st.markdown(f"- 🛣️ Road blockages: `{p.get('road_blockage_count', 0)}`")
                    st.markdown(f"- 🏨 Nearby hospitals: `{p.get('nearby_hospitals_count', 0)}`")
                    st.markdown(f"- 🏠 Shelter availability: `{p.get('shelter_availability', 'Unknown')}`")
                    st.markdown(f"- 🏚️ Infrastructure damage: `{p.get('infrastructure_damage_level', 'Unknown')}`")

                # Coordinates
                lat = p.get("latitude")
                lon = p.get("longitude")
                if lat and lon:
                    st.markdown(f"📍 Coordinates: `{lat:.4f}°N, {lon:.4f}°E`")

    # ── TAB 2: Detailed evidence ──
    with tab_detail:
        st.markdown("### Evidence Breakdown per Location")
        for p in priorities:
            loc = p.get("location_name") or "Event-Level"
            level = p["priority_level"]
            emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}.get(level, "⚪")
            st.markdown(f"#### {emoji} {loc}")
            try:
                evidence = json.loads(p.get("contributing_evidence", "{}"))
            except (json.JSONDecodeError, TypeError):
                evidence = {}
            if evidence:
                for key, val in evidence.items():
                    st.markdown(f"- **{key.replace('_', ' ').title()}**: {val}")
            else:
                st.info("No detailed evidence recorded.")

            # Data sources
            try:
                sources = json.loads(p.get("data_sources", "[]"))
            except (json.JSONDecodeError, TypeError):
                sources = []
            if sources:
                st.caption(f"Data sources: {', '.join(str(s) for s in sources)}")

            # Confidence
            sat_c = p.get("satellite_confidence")
            nlp_c = p.get("nlp_confidence")
            if sat_c is not None or nlp_c is not None:
                conf_parts = []
                if sat_c is not None:
                    conf_parts.append(f"Satellite: {sat_c:.2%}")
                if nlp_c is not None:
                    conf_parts.append(f"NLP: {nlp_c:.2%}")
                st.caption(f"Model confidence — {', '.join(conf_parts)}")
            st.markdown("---")

        st.info("ℹ️ Scoring method: " + (priorities[0].get("scoring_method", "Rule-Based") if priorities else "Rule-Based"))

    # ── TAB 3: Scoring formula ──
    with tab_formula:
        _show_scoring_formula()

    # ── Plotly bar chart ──
    st.markdown("---")
    st.markdown("### 📊 Priority Score Distribution")
    try:
        import plotly.express as px
        import pandas as pd
        df = pd.DataFrame([{
            "Location": p.get("location_name") or "Event-Level",
            "Score": p.get("priority_score", 0),
            "Level": p.get("priority_level", "Low"),
        } for p in priorities])
        color_map = {"Critical": "#E74C3C", "High": "#E67E22", "Medium": "#F1C40F", "Low": "#27AE60"}
        fig = px.bar(df, x="Location", y="Score", color="Level",
                     color_discrete_map=color_map, text="Score",
                     title="Emergency Priority Scores by Location")
        fig.update_layout(yaxis_range=[0, 105], yaxis_title="Priority Score (max 100)")
        st.plotly_chart(fig, use_container_width=True)
    except ImportError:
        st.info("Install plotly for the priority chart.")

    disclaimer()


def _show_scoring_formula():
    """Display the transparent scoring methodology."""
    st.markdown("### 📐 Transparent Priority Scoring Formula")
    st.markdown("""
    The emergency priority score is calculated using a **rule-based, transparent** algorithm 
    with a maximum score of **100 points**. Each factor's contribution is fully visible.
    
    | Factor | Max Points | Calculation |
    |--------|-----------|-------------|
    | 🌊 Flood Extent | 25 | `(flooded_percentage / 100) × 25` |
    | 👥 Population Exposure | 20 | `min(exposed_pop / 100,000, 1.0) × 20` |
    | 🆘 Rescue Reports | 15 | `min(rescue_count × 5, 15)` |
    | 🏥 Medical Reports | 10 | `min(medical_count × 3, 10)` |
    | 🛣️ Road Blockages | 10 | `min(blockage_count × 3, 10)` |
    | 🌦️ Weather Severity | 10 | Rainfall >200mm or Wind >100km/h → 10; >100mm → 7; >50mm → 4; else 1 |
    | 🏨 Hospital Availability | 5 | `max(5 − hospital_count, 0)` (fewer = higher risk) |
    | 🏠 Shelter Availability | 5 | No verified shelters → 5 points added |
    | 🏚️ Infrastructure Damage | 5 | Destroyed/Major → 5; Minor → 2 |
    
    **Priority Levels:**
    - 🔴 **Critical**: Score ≥ 70
    - 🟠 **High**: Score ≥ 50
    - 🟡 **Medium**: Score ≥ 30
    - 🟢 **Low**: Score < 30
    
    > ⚠️ All scores are **AI Generated Predictions** based on available data. 
    > They require human verification and must not replace professional emergency management judgement.
    """)
