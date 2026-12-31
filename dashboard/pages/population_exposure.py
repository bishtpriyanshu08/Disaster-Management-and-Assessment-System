"""Dashboard Page 9: Population Exposure"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_population_exposure():
    page_header("Population Exposure Analysis",
                "Estimate exposure from district population and a documented affected area", "👥")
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
        data = summary["datasets"]
        if data and data[-1]["area_sqkm"]:
            latest = data[-1]
            limit = float(latest["area_sqkm"])
            st.caption(f"{latest['district']} · {latest['data_year']} · {latest['verification_status']} · {limit:,.2f} km²")
            area = st.number_input("Affected area in this district (km²)", 0., limit, None,
                                   format="%.3f", key=f"area_{event_id}_{latest['dataset_id']}")
            if area is not None:
                estimate = int(latest["total_population"] * area / limit)
                st.metric("Scenario estimate · people", f"{estimate:,}")
                st.caption("Uniform population density assumption. Verify the footprint lies within the district.")
                if st.button("Save exposure estimate"):
                    result = analyzer.calculate_exposure(event_id, affected_area_sqkm=area)
                    if result.get("error"):
                        st.error(result["error"])
                    else:
                        st.rerun()
        else:
            st.info("Import a district dataset before estimating exposure.")
        if summary["exposure_results"]:
            st.subheader("Saved estimates")
            st.dataframe([{key: row[key] for key in ("calculated_at","estimated_exposed_population",
                          "calculation_method","data_year","data_source")}
                          for row in reversed(summary["exposure_results"])], hide_index=True, use_container_width=True)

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
        import tempfile
        st.subheader("Import district population")
        st.caption("One row must match the selected incident's state and district. Use population counts and area in km².")
        st.download_button("CSV template", "state,district,year,population,area_sqkm\n", "district.csv")
        uploaded = st.file_uploader("District census CSV", type=["csv"])
        if uploaded and st.button("Import district"):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "district.csv"
                path.write_bytes(uploaded.getvalue())
                try:
                    analyzer.import_census_csv(str(path), event_id)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.session_state.notice = "District population imported"
                    st.rerun()
    disclaimer()
