"""Dashboard Page 6: NLP Disaster Intelligence"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_nlp_intelligence():
    page_header("NLP Disaster Intelligence",
                "AI-powered text classification of disaster reports using TF-IDF + Logistic Regression", "📝")
    alert_banner("AI Generated Predictions — All classifications require human verification", "high")
    event_id = st.session_state.get("selected_event_id")

    tab1, tab2, tab3 = st.tabs(["Classify Reports", "Report Analysis", "Batch Import"])

    with tab1:
        st.subheader("Submit a Disaster Report")
        if not event_id:
            st.warning("Select a disaster event in the sidebar. The report is saved on that event.")
        with st.form("submit_disaster_report"):
            reporter = st.text_input("Reporter name")
            place = st.text_input("Place (village, ward, or street)")
            report_text = st.text_area(
                "What happened",
                height=140,
                placeholder="e.g., Flood water has entered Ward 4. People are on rooftops near the bus stand.",
            )
            submitted = st.form_submit_button("Submit Disaster Report", type="primary", use_container_width=True)
        if submitted:
            if not event_id:
                st.error("Select an event in the sidebar, then submit the report again.")
            elif not report_text.strip():
                st.error("Write what happened before submitting.")
            else:
                full_text = report_text.strip()
                if place.strip():
                    full_text = f"Location: {place.strip()}. {full_text}"
                from modules.nlp.nlp_processor import DisasterNLPProcessor
                nlp = DisasterNLPProcessor()
                if not nlp.is_trained:
                    with st.spinner("Preparing the report classifier..."):
                        nlp.full_training_pipeline()
                result = nlp.process_report(
                    full_text, event_id, source="Field Report", author=reporter.strip()
                )
                if "error" in result and "predicted_category" not in result:
                    st.error(result["error"])
                else:
                    st.success(f"Report submitted. Record #{result.get('report_id')}.")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Category", result.get("predicted_category", "—"))
                    c2.metric("Emergency", result.get("emergency_category", "—"))
                    c3.metric("Confidence", f"{result.get('confidence_score', 0):.1%}")

        st.markdown("---")
        st.subheader("Classify text without saving")
        text_input = st.text_area("Enter disaster report text:", height=100,
                                   placeholder="e.g., People trapped on rooftop in Haldwani due to flooding...",
                                   key="nlp_preview_text")
        if st.button("Classify Report") and text_input:
            from modules.nlp.nlp_processor import DisasterNLPProcessor
            nlp = DisasterNLPProcessor()
            if not nlp.is_trained:
                with st.spinner("Training NLP model..."):
                    nlp.full_training_pipeline()
            result = nlp.predict(text_input)
            if "error" in result:
                st.error(result["error"])
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Category", result["predicted_category"])
                c2.metric("Emergency", result["emergency_category"])
                c3.metric("Confidence", f"{result['confidence_score']:.1%}")
                if "all_probabilities" in result:
                    st.markdown("**All Probabilities:**")
                    import plotly.express as px
                    import pandas as pd
                    probs = result["all_probabilities"]
                    df = pd.DataFrame({"Category": probs.keys(), "Probability": probs.values()})
                    fig = px.bar(df, x="Category", y="Probability", color="Probability",
                                color_continuous_scale="RdYlGn_r")
                    fig.update_layout(height=300)
                    st.plotly_chart(fig, use_container_width=True)

    with tab2:
        if not event_id:
            st.info("Select an event to view report analysis")
        else:
            from database.db_manager import execute_query
            predictions = execute_query(
                """SELECT dr.original_text, np.predicted_category, np.emergency_category, np.confidence_score
                   FROM nlp_predictions np JOIN disaster_reports dr ON np.report_id = dr.report_id
                   WHERE np.event_id=? ORDER BY np.prediction_date DESC""", (event_id,))
            if predictions:
                st.metric("Total Classified Reports", len(predictions))
                import pandas as pd
                import plotly.express as px
                df = pd.DataFrame(predictions)
                fig = px.pie(df, names="predicted_category", title="Category Distribution")
                st.plotly_chart(fig, use_container_width=True)
                fig2 = px.histogram(df, x="emergency_category", color="emergency_category",
                                   title="Emergency Categories")
                st.plotly_chart(fig2, use_container_width=True)
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No NLP predictions yet. Submit a report above or run full assessment.")

    with tab3:
        st.subheader("Batch Import from CSV")
        csv_file = st.file_uploader("Upload CSV with 'text' column", type=["csv"], key="nlp_csv")
        text_col = st.text_input("Text column name", value="text")
        if csv_file and event_id and st.button("📤 Process CSV"):
            from config.settings import SOCIAL_MEDIA_DIR
            save_path = SOCIAL_MEDIA_DIR / csv_file.name
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, "wb") as f:
                f.write(csv_file.getbuffer())
            with st.spinner("Processing reports..."):
                from modules.nlp.nlp_processor import DisasterNLPProcessor
                nlp = DisasterNLPProcessor()
                if not nlp.is_trained:
                    nlp.full_training_pipeline()
                result = nlp.process_csv_reports(str(save_path), event_id, text_col)
                st.success(f"Processed {result['total_processed']} reports")
                st.json(result["categories"])

    disclaimer()
