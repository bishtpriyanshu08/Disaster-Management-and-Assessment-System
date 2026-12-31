"""Dashboard Page 14: AI Recommendations"""
import streamlit as st
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, disclaimer


def render_ai_recommendations():
    page_header("AI Emergency Recommendations",
                "Multi-source analysis engine generating prioritized response recommendations", "💡")
    alert_banner("DECISION SUPPORT ONLY — These are AI-generated suggestions, NOT official emergency instructions. "
                 "All recommendations require human verification before action.", "critical")

    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        st.info("👈 Select a disaster event from the sidebar.")
        return

    from database.db_manager import execute_query
    from modules.recommendation_engine.recommender import RecommendationEngine
    engine = RecommendationEngine()

    # ── Action buttons ──
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button("🔄 Generate / Regenerate Recommendations", use_container_width=True):
            with st.spinner("Analyzing all available data and generating recommendations..."):
                recs = engine.generate_recommendations(event_id)
                st.success(f"Generated {len(recs)} recommendation(s)")
                st.rerun()
    with col_b:
        if st.button("🗑️ Clear Recommendations", use_container_width=True):
            from database.db_manager import execute_insert
            execute_insert("DELETE FROM ai_recommendations WHERE event_id=?", (event_id,))
            st.info("Recommendations cleared. Regenerate to get updated suggestions.")
            st.rerun()
    with col_c:
        if st.button("📄 Download Recommendation Report", use_container_width=True):
            report_text = engine.format_recommendation_report(event_id)
            st.download_button("💾 Download .txt", data=report_text,
                               file_name=f"recommendations_{event_id}.txt",
                               mime="text/plain")

    st.markdown("---")

    # ── Load recommendations ──
    recs = engine.get_recommendations(event_id)
    if not recs:
        st.warning("No recommendations generated yet. Click **Generate Recommendations** above.")
        st.markdown("""
        The recommendation engine analyzes data from **all system modules**:
        - Satellite flood analysis → flood extent recommendations
        - NLP report classification → rescue/medical dispatch recommendations
        - Population exposure → evacuation planning
        - Weather observations → weather warnings
        - Infrastructure data → hospital & shelter recommendations
        - Road network → route clearance suggestions
        - Government alerts → official warning dissemination
        """)
        return

    # ── Summary ──
    summary = engine.get_recommendation_summary(event_id)
    total = summary.get("total", 0)
    by_priority = summary.get("by_priority", {})
    by_type = summary.get("by_type", {})

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total", total)
    c2.metric("🔴 Critical", by_priority.get("Critical", 0))
    c3.metric("🟠 High", by_priority.get("High", 0))
    c4.metric("🟡 Medium", by_priority.get("Medium", 0))
    c5.metric("🟢 Low", by_priority.get("Low", 0))

    st.markdown("---")

    # ── Tabs: by priority / by type ──
    tab_all, tab_type, tab_sources = st.tabs(
        ["📋 All Recommendations", "📂 By Category", "📊 Data Sources"])

    # ── TAB 1: All recommendations ──
    with tab_all:
        # Filter
        filter_level = st.multiselect("Filter by priority", ["Critical", "High", "Medium", "Low"],
                                      default=["Critical", "High", "Medium", "Low"])
        filtered = [r for r in recs if r.get("priority_level") in filter_level]
        st.caption(f"Showing {len(filtered)} of {total} recommendations")

        for i, r in enumerate(filtered, 1):
            level = r.get("priority_level", "Medium")
            emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}.get(level, "⚪")
            rec_type = r.get("recommendation_type", "General")
            with st.expander(f"{emoji} [{level}] {rec_type}: {r.get('recommendation_text', '')[:80]}...",
                             expanded=(level == "Critical")):
                st.markdown(f"**Recommendation #{i}**")
                st.markdown(f"**{r.get('recommendation_text', '')}**")
                st.markdown(f"📍 **Location:** {r.get('location_name', 'General')}")
                st.markdown(f"📌 **Category:** {rec_type}")
                st.markdown(f"**Reason:** {r.get('reason', 'N/A')}")

                # Evidence
                try:
                    evidence = json.loads(r.get("supporting_evidence", "{}"))
                except (json.JSONDecodeError, TypeError):
                    evidence = {}
                if evidence:
                    st.markdown("**Supporting Evidence:**")
                    for k, v in evidence.items():
                        st.markdown(f"  - {k}: `{v}`")

                # Sources
                try:
                    sources = json.loads(r.get("data_sources", "[]"))
                except (json.JSONDecodeError, TypeError):
                    sources = []
                if sources:
                    st.caption(f"Data sources: {', '.join(str(s) for s in sources)}")

                # Verification
                st.warning("✅ **Requires Human Verification:** Yes — Do not act without on-ground confirmation")
                st.caption(f"Generated: {r.get('generated_at', 'N/A')}")

    # ── TAB 2: By category ──
    with tab_type:
        if by_type:
            for cat, count in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
                st.markdown(f"### 📂 {cat} ({count} recommendation{'s' if count != 1 else ''})")
                cat_recs = [r for r in recs if r.get("recommendation_type") == cat]
                for r in cat_recs:
                    level = r.get("priority_level", "Medium")
                    emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}.get(level, "⚪")
                    st.markdown(f"{emoji} **[{level}]** {r.get('recommendation_text', '')}")
                    st.caption(f"Location: {r.get('location_name', 'General')} | "
                              f"Reason: {r.get('reason', 'N/A')}")
                st.markdown("---")
        else:
            st.info("No recommendations to categorize.")

    # ── TAB 3: Data sources visualization ──
    with tab_sources:
        st.markdown("### 📊 Recommendations by Data Source")
        source_counts = {}
        for r in recs:
            try:
                sources = json.loads(r.get("data_sources", "[]"))
            except (json.JSONDecodeError, TypeError):
                sources = []
            for s in sources:
                source_counts[s] = source_counts.get(s, 0) + 1

        if source_counts:
            try:
                import plotly.express as px
                import pandas as pd
                df = pd.DataFrame([
                    {"Source": k, "Recommendations": v}
                    for k, v in sorted(source_counts.items(), key=lambda x: x[1], reverse=True)
                ])
                fig = px.bar(df, x="Source", y="Recommendations",
                             title="Number of Recommendations by Data Source",
                             color="Recommendations",
                             color_continuous_scale="Reds")
                st.plotly_chart(fig, use_container_width=True)
            except ImportError:
                for src, cnt in sorted(source_counts.items(), key=lambda x: x[1], reverse=True):
                    st.markdown(f"- **{src}**: {cnt} recommendation(s)")
        else:
            st.info("No source data available.")

        st.markdown("---")
        st.markdown("### 📊 Recommendations by Priority Level")
        try:
            import plotly.express as px
            import pandas as pd
            df = pd.DataFrame([
                {"Level": k, "Count": v}
                for k, v in by_priority.items()
            ])
            color_map = {"Critical": "#E74C3C", "High": "#E67E22", "Medium": "#F1C40F", "Low": "#27AE60"}
            fig = px.pie(df, values="Count", names="Level",
                         title="Recommendations by Priority",
                         color="Level", color_discrete_map=color_map)
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            for lvl, cnt in by_priority.items():
                st.markdown(f"- **{lvl}**: {cnt}")

    disclaimer()
