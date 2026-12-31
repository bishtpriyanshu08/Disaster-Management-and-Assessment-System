"""Dashboard Page: Disaster Verification — Multi-Source Cross-Validation"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, stat_card, stat_row, confidence_bar, disclaimer


def render_disaster_verification():
    page_header("Disaster Verification Engine",
                "Multi-source cross-validation to confirm disaster occurrence", "✅")

    event_id = st.session_state.get("selected_event_id")
    if not event_id:
        alert_banner("Select a disaster event from the sidebar to run verification.", "info")
        st.markdown("""
        ### How Verification Works
        
        The Disaster Verification Engine cross-references **6 independent data sources** to determine
        whether a disaster is actually occurring in the reported region:
        
        | Source | What It Checks | Weight |
        |--------|----------------|--------|
        | 📝 NLP Report Analysis | Volume, consistency, emergency keyword density | 20% |
        | 🌦️ Weather Conditions | Extreme weather matching disaster type | 20% |
        | 📢 Government Alerts | Official warnings from NDMA, IMD, CWC | 25% |
        | 🛰️ Satellite Analysis | Flood mask percentage, model confidence | 15% |
        | 🗺️ Geographic Risk | Region's historical disaster vulnerability | 10% |
        | ⏱️ Temporal Pattern | Report clustering / surge detection | 10% |
        
        **Verification Levels:**
        - 🟢 **CONFIRMED** — 4+ sources confirm, confidence ≥ 70%
        - 🟠 **LIKELY** — 3+ sources confirm, confidence ≥ 50%
        - 🟡 **POSSIBLE** — 2+ sources confirm, confidence ≥ 30%
        - ⚪ **UNVERIFIED** — Insufficient evidence
        """)
        return

    # Run verification
    from modules.disaster_verification.verification_engine import DisasterVerificationEngine
    engine = DisasterVerificationEngine()

    if st.button("🔍 Run Verification Analysis", use_container_width=True, type="primary"):
        with st.spinner("Cross-referencing 6 data sources..."):
            st.session_state["verification_result"] = engine.verify_disaster(event_id)

    result = st.session_state.get("verification_result")
    if not result:
        result = engine.verify_disaster(event_id)
        st.session_state["verification_result"] = result

    if result.get("status") == "error":
        st.error(result.get("message", "Verification failed"))
        return

    # ── Overall Result Banner ──
    vstatus = result.get("verification_status", "UNVERIFIED")
    vconf = result.get("overall_confidence", 0)
    colors = {"CONFIRMED": ("#D1FAE5", "#065F46", "#16A34A"),
              "LIKELY": ("#FEF3C7", "#92400E", "#EA580C"),
              "POSSIBLE": ("#FEF9C3", "#854D0E", "#D97706"),
              "UNVERIFIED": ("#F1F5F9", "#475569", "#94A3B8")}
    bg, text_col, badge_col = colors.get(vstatus, colors["UNVERIFIED"])

    st.markdown(f"""
    <div style="background:{bg};border-radius:12px;padding:1.5rem;margin-bottom:1.5rem;border:1px solid {badge_col}30;">
        <div style="display:flex;align-items:center;gap:1rem;">
            <div style="font-size:2.5rem;">{'✅' if vstatus == 'CONFIRMED' else '🟠' if vstatus == 'LIKELY' else '🟡' if vstatus == 'POSSIBLE' else '⬜'}</div>
            <div>
                <div style="font-size:1.6rem;font-weight:800;color:{badge_col};">{vstatus}</div>
                <div style="font-size:0.9rem;color:{text_col};margin-top:2px;">
                    {result.get('disaster_type', '')} in {result.get('location', '')}
                </div>
            </div>
            <div style="margin-left:auto;text-align:right;">
                <div style="font-size:2rem;font-weight:800;color:{badge_col};">{vconf:.0%}</div>
                <div style="font-size:0.75rem;color:{text_col};">Overall Confidence</div>
            </div>
        </div>
        <div style="font-size:0.85rem;color:{text_col};margin-top:0.8rem;line-height:1.5;">
            {result.get('summary', '')}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Summary Stats ──
    stat_row([
        stat_card("🔍", result.get("data_sources_checked", 0), "Sources Checked", "blue"),
        stat_card("✅", result.get("data_sources_confirming", 0), "Sources Confirming", "green"),
        stat_card("📊", result.get("confidence_level", ""), "Confidence Level", "purple"),
    ])

    # ── Detailed Evidence Breakdown ──
    st.markdown("")
    section_header("🔬", "Evidence Breakdown by Source")

    evidence = result.get("evidence", {})
    source_names = {
        "nlp_analysis": ("📝", "NLP Report Analysis"),
        "weather_analysis": ("🌦️", "Weather Conditions"),
        "government_alerts": ("📢", "Government Alerts"),
        "satellite_analysis": ("🛰️", "Satellite Analysis"),
        "geographic_risk": ("🗺️", "Geographic Risk Profile"),
        "temporal_consistency": ("⏱️", "Temporal Pattern"),
    }

    for key, (icon, name) in source_names.items():
        source = evidence.get(key, {})
        if not source.get("checked", False):
            continue

        supports = source.get("supports_disaster", False)
        conf = source.get("confidence", 0)
        badge_color = "#16A34A" if supports else "#DC2626"
        badge_text = "SUPPORTS" if supports else "DOES NOT SUPPORT"

        with st.expander(f"{icon} **{name}** — {'✅' if supports else '❌'} {badge_text} (confidence: {conf:.0%})", expanded=supports):
            c1, c2 = st.columns([2, 1])
            with c1:
                st.markdown(f"**Detail:** {source.get('detail', 'N/A')}")
                # Show extra fields
                skip_keys = {"checked", "supports_disaster", "confidence", "detail"}
                extras = {k: v for k, v in source.items() if k not in skip_keys}
                if extras:
                    for k, v in extras.items():
                        st.markdown(f"- **{k.replace('_', ' ').title()}**: {v}")
            with c2:
                st.markdown(f"**Confidence:**")
                st.markdown(confidence_bar(conf), unsafe_allow_html=True)

    # ── Verification Methodology ──
    with st.expander("ℹ️ Verification Methodology"):
        st.markdown("""
        The verification engine uses **weighted multi-source fusion**:
        
        | Source | Weight | Rationale |
        |--------|--------|-----------|
        | Government Alerts | 25% | Official, highest reliability |
        | NLP Analysis | 20% | Volume and consistency of reports |
        | Weather Data | 20% | Physical conditions matching disaster type |
        | Satellite Analysis | 15% | Direct visual evidence |
        | Geographic Risk | 10% | Historical vulnerability of region |
        | Temporal Pattern | 10% | Report clustering indicates real event |
        
        **Thresholds:** CONFIRMED requires 4+ confirming sources and ≥70% confidence.
        LIKELY requires 3+ sources and ≥50%. POSSIBLE requires 2+ sources and ≥30%.
        
        ⚠️ This is a computational assessment, not a substitute for field verification
        by trained disaster management personnel.
        """)

    disclaimer()
