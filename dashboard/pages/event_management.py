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

    if st.session_state.get("task_focus") and st.session_state.get("selected_event_id"):
        if st.button("Back to event management"):
            st.session_state.task_focus = False
            st.rerun()
        _response_tasks()
        return

    tab1, tab2, tab3, tasks = st.tabs(["Create Event", "Edit Event", "All Events", "Response Tasks"])

    with tab1:
        st.subheader("Create New Disaster Event")
        point = st.session_state.get("gis_pick") or st.session_state.get("review_point")
        if point and 6 <= point[0] <= 37 and 68 <= point[1] <= 98:
            st.caption("Coordinates filled from your last map selection. Check the district and city.")
        else:
            point = (28.6139, 77.2090)
        with st.form("create_event"):
            c1, c2 = st.columns(2)
            with c1:
                dtype = st.selectbox("Disaster Type", DISASTER_TYPES)
                state = st.selectbox("State", INDIAN_STATES)
                district = st.text_input("District")
                city = st.text_input("City / Affected Region")
            with c2:
                lat = st.number_input("Latitude", value=float(point[0]), format="%.4f", min_value=6.0, max_value=37.0)
                lon = st.number_input("Longitude", value=float(point[1]), format="%.4f", min_value=68.0, max_value=98.0)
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
                    st.session_state.new_event = eid
                    st.session_state.notice = f"Created {eid}"
                    st.session_state.destination = "🏠 Disaster Overview"
                    st.rerun()

        # Quick demo
        st.markdown("---")
        if st.button("🎮 Generate Complete Demo Scenario", use_container_width=True):
            with st.spinner("Generating Uttarakhand flood demonstration..."):
                from modules.orchestration.demo_data import DemoDataGenerator
                gen = DemoDataGenerator()
                eid = gen.generate_complete_demo()
                st.session_state.new_event = eid
                st.session_state.destination = "🏠 Disaster Overview"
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
            with st.form(f"edit_event_{event_id}"):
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
                    updated = em.update_event(event_id, {
                        "disaster_status": new_status,
                        "description": new_desc,
                        "latitude": new_lat,
                        "longitude": new_lon,
                    })
                    if not updated:
                        st.error("Could not update this event.")
                        return
                    st.session_state.notice = "Event updated"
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

    with tasks:
        if events:
            _response_tasks()
        else:
            st.info("Create an event before assigning tasks.")

    disclaimer()


def _response_tasks():
    from database.db_manager import get_connection
    from datetime import timezone, timedelta

    db = get_connection()
    event = st.session_state.selected_event_id
    st.caption(f"Tasks for {event} · Switch incident in the sidebar")
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    states = ["Pending", "In progress", "Blocked", "Done"]
    with st.form(f"assign_{event}"):
        title = st.text_input("Task", max_chars=160).strip()
        left, middle, right = st.columns(3)
        owner = left.text_input("Assigned team", max_chars=80).strip()
        priority = middle.selectbox("Task priority", ["Critical", "High", "Normal"], index=2)
        due = right.date_input("Due date (IST)", value=today)
        if st.form_submit_button("Assign task"):
            if title and owner and due:
                with db:
                    db.execute("""INSERT INTO response_tasks
                        (event_id,title,owner,priority,due,status) VALUES (?,?,?,?,?,?)""",
                               (event, title, owner, priority, due.isoformat(), states[0]))
                st.success("Task saved.")
            else:
                st.error("Enter a task, team and due date.")

    rows = db.execute("""SELECT * FROM response_tasks WHERE event_id=?
        ORDER BY status='Done', priority, due, id""", (event,)).fetchall()
    if not rows:
        st.info("No tasks assigned for this event.")
        return

    active = [r for r in rows if r["status"] != "Done"]
    late = {r["id"] for r in active if r["due"] < today.isoformat()}
    a, b, c = st.columns(3)
    a.metric("Open", len(active))
    b.metric("Overdue", len(late))
    c.metric("Completed", len(rows) - len(active))
    view = st.selectbox("Show tasks", ["All", "Overdue"] + states)
    for row in rows:
        tid = row["id"]
        if view not in ("All", row["status"]) and not (view == "Overdue" and tid in late):
            continue
        with st.form(f"task_{event}_{tid}_{row['status']}"):
            st.text(f"#{tid} · {row['title']}")
            st.caption(f"{row['priority']} · Due {row['due']}" +
                       (" · Overdue" if tid in late else ""))
            st.text(row["owner"])
            status = st.selectbox("Task status", states, index=states.index(row["status"]),
                                  key=f"status_{event}_{tid}_{row['status']}")
            if st.form_submit_button("Save status"):
                with db:
                    db.execute("UPDATE response_tasks SET status=? WHERE id=? AND event_id=?",
                               (status, tid, event))
                st.rerun()
