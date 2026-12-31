"""Dashboard Page 9: Population Exposure"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_population_exposure():
    page_header("Population Exposure Analysis",
                "Estimate affected populations using Census and WorldPop data", "👥")
    alert_banner("Exposed population ≠ casualties, missing, or trapped persons. Estimates are based on census data.", "high")
    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("Select a disaster event first")
        return

    from modules.population_analysis.population_analyzer import PopulationAnalyzer
    analyzer = PopulationAnalyzer()
    summary = analyzer.get_population_summary(event_id)

    tab1, tab2 = st.tabs(["Exposure Analysis", "Import Data"])

    with tab1:
        if summary["exposure_results"]:
            latest = summary["exposure_results"][-1]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Population", f"{latest.get('total_population', 0):,}")
            c2.metric("Estimated Exposed", f"{latest.get('estimated_exposed_population', 0):,}")
            c3.metric("Exposure %", f"{latest.get('exposure_percentage', 0):.1f}%")
            c4.metric("Data Year", latest.get("data_year", "N/A"))
            st.markdown(f"**Method:** {latest.get('calculation_method', 'N/A')}")
            st.markdown(f"**Source:** {latest.get('data_source', 'N/A')}")
            st.warning(f"**Limitations:** {latest.get('limitations', 'Standard estimation limitations apply')}")
            st.caption("⚠️ Exposed population ≠ casualties, missing, or trapped persons")
        else:
            st.info("No exposure analysis yet")
            if st.button("📊 Calculate Exposure"):
                with st.spinner("Calculating population exposure..."):
                    # Ensure population data exists
                    from database.db_manager import execute_query
                    pop = execute_query("SELECT COUNT(*) as c FROM population_datasets WHERE event_id=?", (event_id,))
                    if not pop or pop[0]["c"] == 0:
                        event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
                        if event:
                            analyzer.create_demo_population_data(event[0]["state"], event[0].get("district",""), event_id)
                    result = analyzer.calculate_exposure(event_id)
                    if "error" in result:
                        st.error(result["error"])
                    else:
                        st.success("Exposure calculated!")
                        st.rerun()

        # Population datasets
        if summary["datasets"]:
            st.markdown("---")
            st.subheader("Population Datasets")
            import pandas as pd
            df = pd.DataFrame(summary["datasets"])
            cols = [c for c in ["source_name", "data_type", "data_year", "state", "district",
                               "total_population", "area_sqkm", "population_density"] if c in df.columns]
            st.dataframe(df[cols], use_container_width=True)

    with tab2:
        st.subheader("Import Population Data")
        st.markdown("**Supported sources:** Census CSV, WorldPop GeoTIFF")
        csv_file = st.file_uploader("Upload Census CSV", type=["csv"], key="pop_csv")
        if csv_file and st.button("📤 Import"):
            from config.settings import POPULATION_DATA_DIR
            save_path = POPULATION_DATA_DIR / csv_file.name
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, "wb") as f: f.write(csv_file.getbuffer())
            analyzer.import_census_csv(str(save_path), event_id)
            st.success("Population data imported!")

        st.markdown("---")
        if st.button("📊 Generate Demo Population Data"):
            from database.db_manager import execute_query
            event = execute_query("SELECT * FROM disaster_events WHERE event_id=?", (event_id,))
            if event:
                analyzer.create_demo_population_data(event[0]["state"], event[0].get("district",""), event_id)
                st.success("Demo population data created!")
                st.rerun()

    disclaimer()
