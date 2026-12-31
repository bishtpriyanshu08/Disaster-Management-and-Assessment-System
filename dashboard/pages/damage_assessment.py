"""Dashboard Page 8: AI Damage Assessment"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_damage_assessment():
    page_header("AI Building Damage Assessment",
                "CNN-based structural damage classification from satellite and aerial imagery", "🏚️")
    alert_banner("Low-resolution satellite imagery cannot reliably determine structural building damage. "
                 "These are AI predictions requiring field verification.", "critical")
    event_id = st.session_state.get("selected_event_id")

    pair, tab1, tab2, tab3 = st.tabs(["Building pair · xBD", "Single image demo", "Results", "Model Info"])
    with pair:
        from dashboard.pages.earth_review import building
        building()

    with tab1:
        uploaded = st.file_uploader("Upload building/structure image", type=["png","jpg","jpeg","tif"], key="damage_upload")
        if uploaded:
            from config.settings import SATELLITE_DATA_DIR
            tmp = SATELLITE_DATA_DIR / "temp"
            tmp.mkdir(parents=True, exist_ok=True)
            path = tmp / uploaded.name
            with open(path, "wb") as f: f.write(uploaded.getbuffer())

            st.image(uploaded, caption="Uploaded Image", width=300)

            if st.button("🔍 Assess Damage"):
                with st.spinner("Running damage classification..."):
                    from modules.damage_assessment.damage_assessor import DamageAssessor
                    assessor = DamageAssessor()
                    if not assessor.is_loaded:
                        st.info("Training model on demo data...")
                        assessor.train_on_demo_data(epochs=5)
                    result = assessor.predict_from_file(str(path))
                    if "error" in result:
                        st.error(result["error"])
                    else:
                        c1, c2 = st.columns(2)
                        c1.metric("Damage Category", result["damage_category"])
                        c2.metric("Confidence", f"{result['confidence_score']:.1%}")
                        st.markdown("**Probabilities:**")
                        import plotly.express as px
                        import pandas as pd
                        probs = result["all_probabilities"]
                        fig = px.bar(pd.DataFrame({"Category": probs.keys(), "Probability": probs.values()}),
                                    x="Category", y="Probability", color="Probability")
                        st.plotly_chart(fig, use_container_width=True)
                        st.caption(result.get("limitations", ""))
                        st.warning("Single-image demo only. Excluded from incident evidence.")

    with tab2:
        if event_id:
            from database.db_manager import execute_query
            results = execute_query("SELECT * FROM damage_assessment_results WHERE event_id=?", (event_id,))
            if results:
                import pandas as pd
                st.dataframe(pd.DataFrame(results), use_container_width=True)
            else:
                st.info("No damage assessments yet")

    with tab3:
        from modules.damage_assessment.damage_assessor import DamageAssessor
        assessor = DamageAssessor()
        st.json(assessor.get_training_record())
        if st.button("🔧 Train on Demo Data"):
            with st.spinner("Training..."): assessor.train_on_demo_data(epochs=10)
            st.success("Done!")

    disclaimer()
