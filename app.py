"""
AI-Powered Integrated Disaster Intelligence System for India
Main Streamlit Application Entry Point — Professional Dashboard
"""
import streamlit as st
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.resolve()
sys.path.insert(0, str(PROJECT_ROOT))

from database.db_manager import initialize_database

# Initialize database on first run
initialize_database()

# ============================================================
# PAGE CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="AI Disaster Intelligence — India",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# PROFESSIONAL THEME — Inject master CSS
# ============================================================
from dashboard.theme import MASTER_CSS
st.markdown(MASTER_CSS, unsafe_allow_html=True)

# ============================================================
# SIDEBAR — Professional Navigation
# ============================================================
from dashboard.access import gate, observer, manage
role = gate()
if role == "Observer":
    observer()
    st.stop()

with st.sidebar:
    st.markdown("""
    <div style="text-align:center; padding: 1rem 0 0.5rem 0;">
        <div style="font-size:2.2rem;">🛡️</div>
        <div style="font-size:1.1rem; font-weight:800; letter-spacing:-0.02em; color:#38BDF8;">
            Disaster Intelligence
        </div>
        <div style="font-size:0.75rem; color:#94A3B8; margin-top:2px;">
            India Emergency Response Platform
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("---")

    # Navigation groups
    st.markdown('<div style="font-size:0.7rem;color:#64748B;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;">Command Center</div>', unsafe_allow_html=True)
    if "destination" in st.session_state:
        st.session_state.navigation = st.session_state.pop("destination")
    page = st.radio(
        "Navigation",
        [
            "🏠 Disaster Overview",
            "📋 Event Management",
            "🌏 Earth Review",
            "🔬 Image Lab",
            "🚑 Response Planner",
            "🛰️ Satellite Intelligence",
            "🌊 AI Flood Detection",
            "🔄 Change Detection",
            "📝 NLP Intelligence",
            "📍 Location Intelligence",
            "🏚️ AI Damage Assessment",
            "👥 Population Exposure",
            "🌦️ Weather & Alerts",
            "🏗️ Infrastructure",
            "🗺️ Interactive GIS Map",
            "🚨 Emergency Priority",
            "✅ Disaster Verification",
            "💡 AI Recommendations",
            "🤖 AI Model Center",
            "📊 Data Sources",
            "📄 Reports & Export",
        ] + (["🔐 Team Access"] if role == "Administrator" else []),
        index=0, key="navigation",
        label_visibility="collapsed",
    )
    st.markdown("---")

    if page != "📋 Event Management":
        st.session_state.task_focus = False
    if page != "📄 Reports & Export":
        st.session_state.pop("pdf_report_bytes", None)
        st.session_state.pop("text_summary", None)

    # Event selector
    from database.db_manager import get_all_disaster_events
    events = get_all_disaster_events()
    event_options = {e["event_id"]: f"{e['event_id']} — {e['disaster_type']} ({e['state']})" for e in events}

    if event_options:
        st.markdown('<div style="font-size:0.7rem;color:#64748B;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:4px;">Active Event</div>', unsafe_allow_html=True)
        preferred = st.session_state.pop("new_event", st.session_state.get("selected_event_id"))
        selected_event_id = st.selectbox(
            "Event",
            options=list(event_options.keys()),
            index=list(event_options).index(preferred) if preferred in event_options else 0,
            key="event_picker",
            format_func=lambda x: event_options[x],
            label_visibility="collapsed",
        )
        if selected_event_id != st.session_state.get("selected_event_id"):
            for key in ("street_pair", "verification_result", "pdf_report_bytes", "text_summary",
                        "cd_pre_path", "gis_pick", "review_point", "origin", "assessment_result"):
                st.session_state.pop(key, None)
        st.session_state["selected_event_id"] = selected_event_id

        # Show event status indicator
        sel_event = next((e for e in events if e["event_id"] == selected_event_id), None)
        if sel_event:
            status = sel_event.get("disaster_status", "Active")
            dots = {"Active": "🔴", "Monitoring": "🟡", "Recovery": "🟢", "Closed": "⚪"}
            st.markdown(f"""
            <div style="background:rgba(255,255,255,0.05);border-radius:8px;padding:8px 10px;margin-top:6px;">
                <div style="font-size:0.8rem;">{dots.get(status, '⚪')} <strong>{status}</strong></div>
                <div style="font-size:0.7rem;color:#94A3B8;margin-top:2px;">
                    {sel_event.get('disaster_type', '')} · {sel_event.get('district', '')}, {sel_event.get('state', '')}
                </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No events yet — create one in Event Management")
        st.session_state["selected_event_id"] = None

    st.markdown("---")
    st.markdown("""
    <div style="text-align:center; padding: 0.3rem 0;">
        <div style="font-size:0.65rem; color:#64748B;">
            ⚠️ Decision Support Only<br>
            Not for official dispatch<br>
            <span style="color:#475569;">v2.0 · Academic Project</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# PAGE ROUTING
# ============================================================
from dashboard.guide import show
show()
if events and "[DEMONSTRATION DATA]" in (sel_event.get("description") or ""):
    st.warning("Training exercise · Synthetic incident records. Do not use for dispatch.")
if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))
# Skip separator entries
if page.startswith("──"):
    page = "🏠 Disaster Overview"

page_name = page.split(" ", 1)[1] if " " in page else page

if page_name == "Disaster Overview":
    from dashboard.pages.overview import render_overview
    render_overview()
elif page_name == "Event Management":
    from dashboard.pages.event_management import render_event_management
    render_event_management()
elif page_name == "Earth Review":
    from dashboard.pages.earth_review import render
    render()
elif page_name == "Satellite Intelligence":
    from dashboard.pages.satellite_intelligence import render_satellite_intelligence
    render_satellite_intelligence()
elif page_name == "AI Flood Detection":
    from dashboard.pages.flood_detection import render_flood_detection
    render_flood_detection()
elif page_name == "Change Detection":
    from dashboard.pages.change_detection import render_change_detection
    render_change_detection()
elif page_name == "NLP Intelligence":
    from dashboard.pages.nlp_intelligence import render_nlp_intelligence
    render_nlp_intelligence()
elif page_name == "Location Intelligence":
    from dashboard.pages.location_intelligence import render_location_intelligence
    render_location_intelligence()
elif page_name == "AI Damage Assessment":
    from dashboard.pages.damage_assessment import render_damage_assessment
    render_damage_assessment()
elif page_name == "Population Exposure":
    from dashboard.pages.population_exposure import render_population_exposure
    render_population_exposure()
elif page_name == "Weather & Alerts":
    from dashboard.pages.weather_alerts import render_weather_alerts
    render_weather_alerts()
elif page_name == "Infrastructure":
    from dashboard.pages.infrastructure import render_infrastructure
    render_infrastructure()
elif page_name == "Interactive GIS Map":
    from dashboard.pages.gis_map import render_gis_map
    render_gis_map()
elif page_name == "Emergency Priority":
    from dashboard.pages.emergency_priority import render_emergency_priority
    render_emergency_priority()
elif page_name == "Disaster Verification":
    from dashboard.pages.disaster_verification import render_disaster_verification
    render_disaster_verification()
elif page_name == "AI Recommendations":
    from dashboard.pages.ai_recommendations import render_ai_recommendations
    render_ai_recommendations()
elif page_name == "AI Model Center":
    from dashboard.pages.model_center import render_model_center
    render_model_center()
elif page_name == "Data Sources":
    from dashboard.pages.data_sources import render_data_sources
    render_data_sources()
elif page_name == "Reports & Export":
    from dashboard.pages.reports_export import render_reports_export
    render_reports_export()

elif page_name == "Team Access" and role == "Administrator":
    manage()
elif page_name == "Image Lab":
    from dashboard.pages.image_lab import render
    render()
elif page_name == "Response Planner":
    from dashboard.pages.planner import render
    render()
