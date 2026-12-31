"""Incident workspace and guided classroom walkthrough."""
from html import escape

import streamlit as st

from database.db_manager import execute_query, get_disaster_event
from modules.disaster_events.event_manager import EventManager


def go(label, mode=None):
    st.session_state.navigation = label
    st.session_state.task_focus = mode == "tasks"
    if mode and mode != "tasks":
        st.session_state.review_mode = mode


def launch_demo():
    from modules.orchestration.demo_data import DemoDataGenerator
    st.session_state.new_event = DemoDataGenerator().generate_complete_demo()
    st.rerun()


def heading(title, sub, kicker):
    st.markdown(f"""
    <div style="background:linear-gradient(115deg,#09263c,#105952);padding:28px 30px;
                color:white;border-radius:16px;margin-bottom:20px">
        <div style="font-size:12px;letter-spacing:2px;color:#94ead2;font-weight:650">{escape(kicker)}</div>
        <div style="font-weight:700;font-size:clamp(24px,3vw,36px);margin:6px 0">{escape(title)}</div>
        <div style="color:#d3e6ec;font-size:15px">{escape(sub)}</div>
    </div>""", unsafe_allow_html=True)


def start():
    heading("Disaster assessment", "Compare satellite observations, investigate changes and assign field checks.",
            "INDIA   /   INCIDENT WORKSPACE")
    left, right = st.columns([1.35, 1])
    with left:
        with st.container(border=True):
            st.subheader("Rishikesh · River baseline")
            st.caption("SENTINEL-2   /   09–14 MAR 2024   /   4 × 4 KM")
            from modules.change_detection.scenes import example
            for col, scene, label in zip(st.columns(2), example(), ["09 Mar", "14 Mar"]):
                col.image(scene[0], caption=label, use_container_width=True)
            st.write("Can a model distinguish a river from new flooding? Inspect two dates and download the evidence.")
            st.button("Compare offline", type="primary", on_click=go,
                      args=("🌏 Earth Review", "Rishikesh offline"), use_container_width=True)
            st.caption("Contains modified Copernicus Sentinel data 2024.")
    with right:
        with st.container(border=True):
            st.subheader("Start an assessment")
            st.write("Select your area on the map or locate a geotagged image. Then create an incident using that point.")
            st.button("Choose location", on_click=go, args=("🌏 Earth Review", "Satellite history"), use_container_width=True)
            st.button("Create incident", on_click=go, args=("📋 Event Management",), use_container_width=True)
        with st.container(border=True):
            st.subheader("Haldwani · Response exercise")
            st.write("Explore a simulated flood with 30 reports, weather, shelters and road access.")
            if st.button("Generate training incident", use_container_width=True):
                with st.spinner("Preparing simulated incident…"):
                    launch_demo()


def render_overview():
    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        start()
        return
    event = get_disaster_event(event_id)
    if not event:
        st.warning("Incident unavailable. Select another incident.")
        return
    place = event.get("city") or event.get("district") or event["state"]
    heading(f"{place} · {event['disaster_type']}",
            f"{event['state']}   /   {event.get('disaster_start_date') or 'Date unknown'}   /   {event['disaster_status']}",
            f"INCIDENT   /   {event_id}")
    manager = EventManager()
    stats = manager.get_event_statistics(event_id)
    tasks = execute_query("""SELECT title, owner, priority, due, status FROM response_tasks
        WHERE event_id=? ORDER BY status='Done', due, priority""", (event_id,))
    reviews = execute_query("""SELECT created, possible_ha, clear_pct, note FROM field_reviews
        WHERE event_id=? ORDER BY id DESC""", (event_id,))
    for col, (label, count) in zip(st.columns(4), [
        ("Field reports", stats["total_reports"]), ("Satellite reviews", len(reviews)),
        ("Shelters", stats["shelters"]), ("Open tasks", sum(t["status"] != "Done" for t in tasks))]):
        with col.container(border=True):
            st.metric(label, count)

    for col, (name, target) in zip(st.columns(4), [
        ("01   Inspect map", "🗺️ Interactive GIS Map"), ("02   Compare dates", "🌏 Earth Review"),
        ("03   Verify evidence", "✅ Disaster Verification"), ("04   Export report", "📄 Reports & Export")]):
        col.button(name, on_click=go, args=(target,), use_container_width=True)
    left, right = st.columns([1.2,1])
    with left:
        with st.container(border=True):
            st.subheader("Response tasks")
            if tasks:
                completed = sum(t["status"] == "Done" for t in tasks)
                st.progress(completed/len(tasks), text=f"{completed} of {len(tasks)} completed")
                st.dataframe(tasks, hide_index=True, use_container_width=True)
            else:
                st.caption("No field checks assigned yet.")
            st.button("Manage tasks", on_click=go, args=("📋 Event Management","tasks"), use_container_width=True)
        with st.container(border=True):
            st.subheader("Satellite reviews")
            if reviews:
                st.dataframe(reviews, hide_index=True, use_container_width=True)
                st.caption("Possible new water in hectares. Review with local evidence.")
            else:
                st.caption("Save a dated comparison in Earth Review to attach evidence.")
        with st.expander("Alerts and priorities", expanded=True):
            for item in execute_query("SELECT severity, title FROM government_alerts WHERE event_id=? ORDER BY issued_date DESC LIMIT 3", (event_id,)):
                st.text(f"{item['severity']} · {item['title']}")
            priorities = execute_query("""SELECT location_name, priority_level, priority_score
                FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC LIMIT 5""", (event_id,))
            if priorities:
                st.dataframe(priorities, hide_index=True, use_container_width=True)
            elif not stats['government_alerts']:
                st.caption("No alerts or priorities recorded.")
    with right:
        with st.container(border=True):
            st.subheader("Assessment coverage")
            coverage = manager.get_data_completeness(event_id)
            pct = coverage.pop("overall_percentage")
            st.progress(pct/100, text=f"{pct}% of inputs and analyses present")
            st.caption("Availability only. This percentage does not measure prediction accuracy.")
            for key, value in coverage.items():
                col, status = st.columns([2,1])
                col.write(key.replace("_", " ").capitalize())
                status.write(value)
            if st.button("Run assessment", type="primary", use_container_width=True):
                from modules.orchestration.orchestrator import DisasterOrchestrator
                with st.spinner("Processing reports, locations, exposure, priorities and recommendations…"):
                    results = DisasterOrchestrator(event_id).run_full_assessment()
                    st.session_state.assessment_result = {k:v.get("error") for k,v in results.items()}
                    st.session_state.pop("verification_result", None)
                    st.rerun()
            for step, error in st.session_state.get("assessment_result", {}).items():
                if error:
                    st.warning(f"{step.title()} · {error}")
                else:
                    st.caption(f"✓ {step.title()} completed")
