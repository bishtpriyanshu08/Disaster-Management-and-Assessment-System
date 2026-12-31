"""Dashboard Page 17: Reports & Export"""
import streamlit as st
import sys
import json
import io
import csv
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, disclaimer


def render_reports_export():
    page_header("Reports & Export",
                "Generate PDF reports, export CSV data, and create text summaries", "📄")

    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("👈 Select a disaster event from the sidebar to generate reports.")
        return

    from database.db_manager import execute_query, get_disaster_event

    event = get_disaster_event(event_id)
    if not event:
        st.error("Event not found.")
        return

    st.markdown(f"### 📋 Report for: **{event_id}** — {event['disaster_type']} in {event.get('city', '')}, {event['state']}")

    reviews = execute_query("SELECT id,scene_a,scene_b,note,possible_ha FROM field_reviews WHERE event_id=? ORDER BY id DESC", (event_id,))
    if reviews:
        with st.expander(f"Saved satellite comparisons · {len(reviews)}", expanded=True):
            choice = st.selectbox("Comparison", reviews, format_func=lambda r:f"#{r['id']} · {r['scene_a']} / {r['scene_b']}")
            st.text(choice["note"])
            bundle = execute_query("SELECT bundle FROM field_reviews WHERE event_id=? AND id=?", (event_id,choice["id"]))[0]["bundle"]
            st.download_button("Download original evidence", bundle, f"{event_id}-{choice['id']}.zip", "application/zip")

    tab_pdf, tab_csv, tab_summary = st.tabs(
        ["📄 PDF Report", "📊 CSV Export", "📝 Text Summary"])

    # ═══ TAB 1: PDF Report ═══
    with tab_pdf:
        st.markdown("### Generate Disaster Assessment PDF Report")
        st.markdown("The report includes all available data: event details, satellite analysis, "
                    "NLP summary, population exposure, weather, infrastructure, priorities, and recommendations.")

        include_opts = st.multiselect(
            "Sections to include:",
            ["Event Details", "NLP Analysis", "Population Exposure",
             "Weather & Alerts", "Infrastructure", "Emergency Priorities",
             "AI Recommendations", "Response Tasks", "Satellite Reviews"],
            default=["Event Details", "NLP Analysis", "Population Exposure",
                     "Weather & Alerts", "Infrastructure", "Emergency Priorities",
                     "AI Recommendations", "Response Tasks", "Satellite Reviews"],
        )

        if not include_opts:
            st.info("Choose at least one section.")
        if st.button("📄 Generate PDF Report", use_container_width=True, disabled=not include_opts):
            with st.spinner("Generating PDF report..."):
                try:
                    pdf_bytes = _generate_pdf_report(event_id, event, include_opts)
                    st.session_state.pdf_scope = (event_id, tuple(include_opts))
                    st.session_state["pdf_report_bytes"] = pdf_bytes
                    st.session_state["pdf_report_name"] = (
                        f"disaster_report_{event_id}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
                    )
                    st.success("PDF report generated. Use the download button below.")
                except ImportError:
                    st.error("fpdf2 package required. Install with: `pip install fpdf2`")
                except Exception as e:
                    st.error(f"Error generating PDF: {e}")
        if st.session_state.get("pdf_report_bytes") and st.session_state.get("pdf_scope") == (event_id, tuple(include_opts)):
            st.download_button(
                "Download PDF",
                data=st.session_state["pdf_report_bytes"],
                file_name=st.session_state.get("pdf_report_name", "disaster_report.pdf"),
                mime="application/pdf",
                key="pdf_download",
            )

    # ═══ TAB 2: CSV Export ═══
    with tab_csv:
        st.markdown("### Export Data as CSV")
        export_tables = {
            "Response Tasks": "SELECT * FROM response_tasks WHERE event_id=?",
            "Satellite Reviews": "SELECT id,event_id,created,scene_a,scene_b,latitude,longitude,clear_pct,persistent_ha,possible_ha,note FROM field_reviews WHERE event_id=?",
            "Disaster Reports": "SELECT * FROM disaster_reports WHERE event_id=?",
            "NLP Predictions": "SELECT * FROM nlp_predictions WHERE event_id=?",
            "Geographical Locations": "SELECT * FROM geographical_locations WHERE event_id=?",
            "Weather Observations": "SELECT * FROM weather_observations WHERE event_id=?",
            "Government Alerts": "SELECT * FROM government_alerts WHERE event_id=?",
            "Hospitals": "SELECT * FROM hospitals WHERE event_id=?",
            "Shelters": "SELECT * FROM shelters WHERE event_id=?",
            "Infrastructure Assets": "SELECT * FROM infrastructure_assets WHERE event_id=?",
            "Road Network": "SELECT * FROM road_network WHERE event_id=?",
            "Population Datasets": "SELECT * FROM population_datasets WHERE event_id=?",
            "Population Exposure": "SELECT * FROM population_exposure_results WHERE event_id=?",
            "Emergency Priorities": "SELECT * FROM emergency_priorities WHERE event_id=?",
            "AI Recommendations": "SELECT * FROM ai_recommendations WHERE event_id=?",
            "Satellite Images": "SELECT * FROM satellite_images WHERE event_id=?",
            "Satellite Analysis": "SELECT * FROM satellite_analysis_results WHERE event_id=?",
            "Damage Assessments": "SELECT * FROM damage_assessment_results WHERE event_id=?",
        }

        selected_tables = st.multiselect("Select tables to export:", list(export_tables.keys()),
                                         default=list(export_tables.keys())[:5])

        for table_name in selected_tables:
            query = export_tables[table_name]
            data = execute_query(query, (event_id,))
            count = len(data)
            st.markdown(f"**{table_name}**: {count} records")
            if data:
                csv_data = _dict_list_to_csv(data)
                st.download_button(
                    f"💾 Download {table_name}",
                    data=csv_data,
                    file_name=f"{event_id}_{table_name.lower().replace(' ', '_')}.csv",
                    mime="text/csv",
                    key=f"csv_{table_name}",
                )

    # ═══ TAB 3: Text summary ═══
    with tab_summary:
        st.markdown("### 📝 Disaster Assessment Text Summary")
        if st.button("Generate Summary", use_container_width=True):
            st.session_state["text_summary"] = _generate_text_summary(event_id, event)
            st.session_state["text_summary_name"] = f"summary_{event_id}.txt"
        if st.session_state.get("text_summary"):
            st.text_area("Summary Report", value=st.session_state["text_summary"], height=500)
            st.download_button(
                "Download Summary (.txt)",
                data=st.session_state["text_summary"],
                file_name=st.session_state.get("text_summary_name", "summary.txt"),
                mime="text/plain",
                key="summary_download",
            )


def _generate_pdf_report(event_id: str, event: dict, sections: list) -> bytes:
    """Generate a comprehensive PDF report."""
    from fpdf import FPDF
    from database.db_manager import execute_query

    pdf = FPDF()
    font = Path(__file__).resolve().parents[1] / "fonts/NotoSansDevanagari.ttf"
    for style in ("", "B", "I"):
        pdf.add_font("Devanagari", style=style, fname=str(font))
    pdf.set_text_shaping(True)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # ── Title ──
    if "[DEMONSTRATION DATA]" in (event.get("description") or ""):
        _pdf_section(pdf, "TRAINING EXERCISE  /  SIMULATED INCIDENT")
    pdf.set_font("Devanagari", "B", 18)
    pdf.cell(0, 12, "AI Disaster Intelligence System - India", ln=True, align="C")
    pdf.set_font("Devanagari", "", 10)
    pdf.cell(0, 6, "DISASTER ASSESSMENT REPORT", ln=True, align="C")
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align="C")
    pdf.ln(4)

    # Disclaimer
    pdf.set_font("Devanagari", "B", 9)
    pdf.set_fill_color(255, 230, 230)
    pdf.multi_cell(0, 5,
        "DISCLAIMER: This is a decision support report generated by an academic AI system. "
        "All AI predictions require human verification. This is NOT an official emergency management document.",
        fill=True)
    pdf.ln(4)

    # ── Event Details ──
    if "Event Details" in sections:
        _pdf_section(pdf, "1. EVENT DETAILS")
        _pdf_kv(pdf, "Event ID", event_id)
        _pdf_kv(pdf, "Disaster Type", event.get("disaster_type", ""))
        _pdf_kv(pdf, "State", event.get("state", ""))
        _pdf_kv(pdf, "District", event.get("district", ""))
        _pdf_kv(pdf, "City/Region", event.get("city", ""))
        lat = event.get("latitude")
        lon = event.get("longitude")
        if lat and lon:
            _pdf_kv(pdf, "Coordinates", f"{lat}, {lon}")
        _pdf_kv(pdf, "Status", event.get("disaster_status", ""))
        _pdf_kv(pdf, "Reported Date", event.get("reported_date", ""))
        desc = event.get("description", "")
        if desc:
            _pdf_kv(pdf, "Description", desc)
        pdf.ln(4)

    # ── NLP Analysis ──
    if "NLP Analysis" in sections:
        _pdf_section(pdf, "2. NLP ANALYSIS SUMMARY")
        reports = execute_query("SELECT COUNT(*) as c FROM disaster_reports WHERE event_id=?", (event_id,))
        preds = execute_query(
            "SELECT emergency_category, COUNT(*) as c FROM nlp_predictions WHERE event_id=? GROUP BY emergency_category",
            (event_id,))
        _pdf_kv(pdf, "Total Reports Analyzed", str(reports[0]["c"] if reports else 0))
        if preds:
            for p in preds:
                _pdf_kv(pdf, f"  {p['emergency_category']}", str(p["c"]))
        else:
            pdf.set_font("Devanagari", "", 9)
            pdf.cell(0, 5, "No NLP predictions available.", ln=True)
        pdf.ln(4)

    # ── Population Exposure ──
    if "Population Exposure" in sections:
        _pdf_section(pdf, "3. POPULATION EXPOSURE")
        pop = execute_query(
            "SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY calculated_at DESC LIMIT 1",
            (event_id,))
        if pop:
            p = pop[0]
            _pdf_kv(pdf, "Total Population (dataset)", str(p.get("total_population", "N/A")))
            _pdf_kv(pdf, "Estimated Exposed", str(p.get("estimated_exposed_population", "N/A")))
            _pdf_kv(pdf, "Exposure %", f"{p.get('exposure_percentage', 0):.1f}%")
            _pdf_kv(pdf, "Data Source", p.get("data_source", "N/A"))
            _pdf_kv(pdf, "Data Year", str(p.get("data_year", "N/A")))
            _pdf_kv(pdf, "Limitations", p.get("limitations", "See documentation"))
        else:
            pdf.set_font("Devanagari", "", 9)
            pdf.cell(0, 5, "No population exposure data available.", ln=True)
        pdf.ln(4)

    # ── Weather & Alerts ──
    if "Weather & Alerts" in sections:
        _pdf_section(pdf, "4. WEATHER & GOVERNMENT ALERTS")
        weather = execute_query(
            "SELECT * FROM weather_observations WHERE event_id=? ORDER BY observation_timestamp DESC LIMIT 1",
            (event_id,))
        if weather:
            w = weather[0]
            _pdf_kv(pdf, "Temperature", f"{w.get('temperature_c', 'N/A')} C")
            _pdf_kv(pdf, "Humidity", f"{w.get('humidity_percent', 'N/A')}%")
            _pdf_kv(pdf, "Rainfall", f"{w.get('rainfall_mm', 'N/A')} mm")
            _pdf_kv(pdf, "Wind Speed", f"{w.get('wind_speed_kmh', 'N/A')} km/h")
        alerts = execute_query("SELECT * FROM government_alerts WHERE event_id=?", (event_id,))
        if alerts:
            pdf.set_font("Devanagari", "B", 10)
            pdf.cell(0, 5, f"Government Alerts ({len(alerts)}):", ln=True)
            for a in alerts:
                _pdf_kv(pdf, f"  [{a.get('severity', '')}]", a.get("title", ""))
        pdf.ln(4)

    # ── Infrastructure ──
    if "Infrastructure" in sections:
        _pdf_section(pdf, "5. INFRASTRUCTURE")
        hospitals = execute_query("SELECT COUNT(*) as c FROM hospitals WHERE event_id=?", (event_id,))
        shelters = execute_query("SELECT COUNT(*) as c FROM shelters WHERE event_id=?", (event_id,))
        roads = execute_query("SELECT COUNT(*) as c FROM road_network WHERE event_id=?", (event_id,))
        blocked = execute_query("SELECT COUNT(*) as c FROM road_network WHERE event_id=? AND is_blocked=1", (event_id,))
        _pdf_kv(pdf, "Hospitals", str(hospitals[0]["c"] if hospitals else 0))
        _pdf_kv(pdf, "Shelters", str(shelters[0]["c"] if shelters else 0))
        _pdf_kv(pdf, "Roads Mapped", str(roads[0]["c"] if roads else 0))
        _pdf_kv(pdf, "Roads Blocked", str(blocked[0]["c"] if blocked else 0))
        pdf.ln(4)

    # ── Emergency Priorities ──
    if "Emergency Priorities" in sections:
        _pdf_section(pdf, "6. EMERGENCY PRIORITIES")
        priorities = execute_query(
            "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
            (event_id,))
        if priorities:
            for p in priorities:
                loc = p.get("location_name") or "Event-Level"
                score = p.get("priority_score", 0)
                level = p.get("priority_level", "Unknown")
                pdf.set_font("Devanagari", "B", 9)
                pdf.cell(0, 5, f"[{level}] {loc} - Score: {score}/100", ln=True)
                pdf.set_font("Devanagari", "", 8)
                pdf.cell(0, 4, f"  Rescue: {p.get('rescue_reports_count', 0)} | "
                               f"Medical: {p.get('medical_reports_count', 0)} | "
                               f"Road blocked: {p.get('road_blockage_count', 0)} | "
                               f"Weather: {p.get('weather_severity', 'N/A')}", ln=True)
        else:
            pdf.set_font("Devanagari", "", 9)
            pdf.cell(0, 5, "No priorities calculated.", ln=True)
        pdf.ln(4)

    # ── AI Recommendations ──
    if "AI Recommendations" in sections:
        _pdf_section(pdf, "7. AI RECOMMENDATIONS")
        pdf.set_font("Devanagari", "I", 8)
        pdf.cell(0, 4, "DECISION SUPPORT ONLY - NOT OFFICIAL INSTRUCTIONS", ln=True)
        recs = execute_query(
            "SELECT * FROM ai_recommendations WHERE event_id=? ORDER BY generated_at DESC",
            (event_id,))
        if recs:
            for i, r in enumerate(recs, 1):
                pdf.set_font("Devanagari", "B", 9)
                pdf.cell(0, 5, f"#{i} [{r.get('priority_level', '')}] {r.get('recommendation_type', '')}",
                         ln=True)
                pdf.set_font("Devanagari", "", 8)
                text = r.get("recommendation_text", "")
                # Truncate long text for PDF
                if len(text) > 300:
                    text = text[:300] + "..."
                pdf.multi_cell(0, 4, text, new_x="LMARGIN")
                pdf.cell(0, 4, f"  Reason: {r.get('reason', '')}", ln=True)
                pdf.ln(2)
        else:
            pdf.set_font("Devanagari", "", 9)
            pdf.cell(0, 5, "No recommendations generated.", ln=True)

    if "Response Tasks" in sections:
        if pdf.get_y() > 244:
            pdf.add_page()
        _pdf_section(pdf, "RESPONSE TASKS")
        tasks = execute_query("SELECT * FROM response_tasks WHERE event_id=? ORDER BY due,id", (event_id,))
        _pdf_kv(pdf, "Completed", f"{sum(t['status']=='Done' for t in tasks)} / {len(tasks)}")
        for task in tasks:
            _pdf_kv(pdf, f"#{task['id']} {task['priority']}", f"{task['title']} | {task['owner']} | {task['status']} | {task['due']}")
    if "Satellite Reviews" in sections:
        import zipfile
        ids = execute_query("SELECT id FROM field_reviews WHERE event_id=? ORDER BY id", (event_id,))
        if not ids:
            _pdf_kv(pdf, "Satellite reviews", "No comparisons attached")
        for item in ids:
            row = execute_query("SELECT * FROM field_reviews WHERE event_id=? AND id=?", (event_id,item["id"]))[0]
            if pdf.get_y() > 122:
                pdf.add_page()
            _pdf_section(pdf, f"SATELLITE REVIEW  /  {event_id}  /  {row['id']}")
            _pdf_kv(pdf, "Centre", f"{row['latitude']:.5f}, {row['longitude']:.5f}")
            _pdf_kv(pdf, "Before", row["scene_a"])
            _pdf_kv(pdf, "After", row["scene_b"])
            with zipfile.ZipFile(io.BytesIO(row["bundle"])) as archive:
                y = pdf.get_y()+3
                for i, name in enumerate(("before", "after", "review")):
                    pdf.image(io.BytesIO(archive.read(name+".png")), x=10+64*i, y=y, w=61)
                pdf.set_y(y+64)
            _pdf_kv(pdf, "Left to right", "Before / after / water screen. Blue: both dates. Orange: possible new water.")
            _pdf_kv(pdf, "Usable overlap", f"{row['clear_pct']}%")
            _pdf_kv(pdf, "Water on both dates", f"{row['persistent_ha']} ha")
            _pdf_kv(pdf, "Possible new water", f"{row['possible_ha']} ha. Requires field review.")
            _pdf_kv(pdf, "Review note", row["note"])
            _pdf_kv(pdf, "Source", "Contains modified Copernicus Sentinel data via Element 84 Earth Search")

    # ── Footer ──
    pdf.ln(8)
    pdf.set_font("Devanagari", "I", 7)
    pdf.multi_cell(0, 3,
        "Screening report for academic review. Check dates, source coverage and field observations "
        "before interpreting results. No automatic dispatch or building safety certification.")

    return bytes(pdf.output())


def _pdf_section(pdf, title: str):
    """Add a section header to PDF."""
    pdf.set_font("Devanagari", "B", 12)
    pdf.set_fill_color(30, 58, 95)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 7, f"  {title}", ln=True, fill=True)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)


def _pdf_kv(pdf, key: str, value: str):
    """Add a key-value line to PDF."""
    pdf.set_font("Devanagari", "B", 9)
    pdf.cell(55, 5, key + ":")
    pdf.set_font("Devanagari", "", 9)
    # Handle encoding for safe output
    pdf.multi_cell(0, 5, str(value or "N/A"), new_x="LMARGIN")


def _dict_list_to_csv(data: list) -> str:
    """Convert list of dicts to CSV string."""
    if not data:
        return ""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=data[0].keys())
    writer.writeheader()
    for row in data:
        writer.writerow({k: ("'" + v if isinstance(v,str) and v.lstrip().startswith(("=", "+", "-", "@")) else v)
                         for k, v in row.items()})
    return output.getvalue()


def _generate_text_summary(event_id: str, event: dict) -> str:
    """Generate a comprehensive text summary."""
    from database.db_manager import execute_query

    lines = [
        "=" * 70,
        "AI DISASTER INTELLIGENCE SYSTEM - ASSESSMENT SUMMARY",
        "=" * 70,
        f"Event ID: {event_id}",
        f"Disaster Type: {event.get('disaster_type', '')}",
        f"Location: {event.get('city', '')}, {event.get('district', '')}, {event.get('state', '')}",
        f"Status: {event.get('disaster_status', '')}",
        f"Report Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "WARNING: Decision Support Only - Not Official Emergency Instructions",
        "All AI predictions require human verification.",
        "=" * 70,
        "",
    ]

    if "[DEMONSTRATION DATA]" in (event.get("description") or ""):
        lines.insert(0, "TRAINING EXERCISE - SIMULATED INCIDENT")
    for task in execute_query("SELECT * FROM response_tasks WHERE event_id=? ORDER BY due", (event_id,)):
        lines.append(f"{task['status']} | {task['owner']} | {task['due']} | {task['title']}")
    for row in execute_query("SELECT scene_a,scene_b,note,possible_ha FROM field_reviews WHERE event_id=?", (event_id,)):
        lines.append(f"{row['scene_a']} / {row['scene_b']} | possible new water {row['possible_ha']} ha | {row['note']}")
    # Reports
    reports = execute_query("SELECT COUNT(*) as c FROM disaster_reports WHERE event_id=?", (event_id,))
    lines.append(f"DISASTER REPORTS: {reports[0]['c'] if reports else 0}")

    # NLP
    preds = execute_query(
        "SELECT emergency_category, COUNT(*) as c FROM nlp_predictions WHERE event_id=? GROUP BY emergency_category",
        (event_id,))
    if preds:
        lines.append("NLP ANALYSIS:")
        for p in preds:
            lines.append(f"  - {p['emergency_category']}: {p['c']}")
    lines.append("")

    # Population
    pop = execute_query(
        "SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY calculated_at DESC LIMIT 1",
        (event_id,))
    if pop:
        lines.append(f"POPULATION EXPOSURE:")
        lines.append(f"  Estimated exposed: {pop[0].get('estimated_exposed_population', 'N/A')}")
        lines.append(f"  Data year: {pop[0].get('data_year', 'N/A')}")
    lines.append("")

    # Priorities
    priorities = execute_query(
        "SELECT * FROM emergency_priorities WHERE event_id=? ORDER BY priority_score DESC",
        (event_id,))
    if priorities:
        lines.append("EMERGENCY PRIORITIES:")
        for p in priorities:
            lines.append(f"  [{p.get('priority_level', '')}] {p.get('location_name', 'Event')} "
                        f"- Score: {p.get('priority_score', 0)}/100")
    lines.append("")

    # Recommendations
    recs = execute_query(
        "SELECT * FROM ai_recommendations WHERE event_id=? ORDER BY generated_at DESC",
        (event_id,))
    if recs:
        lines.append("AI RECOMMENDATIONS (Decision Support Only):")
        for i, r in enumerate(recs, 1):
            lines.append(f"  #{i} [{r.get('priority_level', '')}] {r.get('recommendation_type', '')}")
            lines.append(f"     {r.get('recommendation_text', '')}")
    lines.append("")
    lines.append("=" * 70)
    lines.append("END OF REPORT")

    return "\n".join(lines)


def _disclaimer_for_report():
    """Add disclaimer at end of report page."""
    disclaimer()
