"""
Professional Theme & Styling for Disaster Intelligence Dashboard.
Provides CSS, reusable UI components, and consistent visual language.
"""

# ============================================================
# MASTER CSS — Injected once from app.py
# ============================================================
MASTER_CSS = """
<style>
/* ── FONTS ── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* ── ROOT VARIABLES ── */
:root {
    --primary:   #0F4C81;
    --primary-light: #1A6FB5;
    --accent:    #E74C3C;
    --success:   #27AE60;
    --warning:   #F39C12;
    --info:      #3498DB;
    --bg-dark:   #0D1B2A;
    --bg-card:   #FFFFFF;
    --text-main: #1B2838;
    --text-muted:#6B7B8D;
    --border:    #E2E8F0;
    --shadow:    0 2px 12px rgba(0,0,0,0.08);
    --radius:    12px;
}

/* ── GLOBAL ── */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}
.main .block-container { padding-top: 1rem; max-width: 1400px; }

/* ── SIDEBAR ── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0D1B2A 0%, #1B2838 60%, #152238 100%);
    border-right: 1px solid rgba(255,255,255,0.08);
}
section[data-testid="stSidebar"] * { color: #CBD5E1 !important; }
section[data-testid="stSidebar"] .stRadio label:hover { color: #FFFFFF !important; }
section[data-testid="stSidebar"] .stRadio [data-checked="true"] + label { 
    color: #38BDF8 !important; font-weight: 600; 
}
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.1); }

/* ── PAGE HEADER ── */
.page-header {
    background: linear-gradient(135deg, var(--primary) 0%, #1A6FB5 50%, #2D8BC9 100%);
    color: white; padding: 1.5rem 2rem; border-radius: var(--radius);
    margin-bottom: 1.5rem; position: relative; overflow: hidden;
}
.page-header::after {
    content: ''; position: absolute; top: 0; right: 0; width: 300px; height: 100%;
    background: linear-gradient(135deg, transparent 40%, rgba(255,255,255,0.05) 100%);
    border-radius: 0 var(--radius) var(--radius) 0;
}
.page-header h1 { margin: 0 0 0.3rem 0; font-size: 1.75rem; font-weight: 800; letter-spacing: -0.02em; }
.page-header p  { margin: 0; opacity: 0.85; font-size: 0.95rem; }

/* ── STAT CARDS ── */
.stat-card {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 1.1rem 1.3rem;
    box-shadow: var(--shadow); transition: transform 0.15s, box-shadow 0.15s;
    position: relative; overflow: hidden;
}
.stat-card:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(0,0,0,0.1); }
.stat-card .stat-icon { font-size: 1.8rem; margin-bottom: 0.2rem; }
.stat-card .stat-value { font-size: 1.9rem; font-weight: 800; color: var(--text-main); line-height: 1.2; }
.stat-card .stat-label { font-size: 0.8rem; color: var(--text-muted); font-weight: 500; text-transform: uppercase; letter-spacing: 0.03em; }
.stat-card .stat-delta { font-size: 0.75rem; margin-top: 0.3rem; }
.stat-card .stat-stripe {
    position: absolute; top: 0; left: 0; width: 4px; height: 100%;
}
.stripe-blue   { background: var(--info); }
.stripe-red    { background: var(--accent); }
.stripe-green  { background: var(--success); }
.stripe-orange { background: var(--warning); }
.stripe-purple { background: #9B59B6; }

/* ── ALERT BANNERS ── */
.alert-banner {
    padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1rem;
    display: flex; align-items: center; gap: 0.6rem; font-size: 0.9rem; font-weight: 500;
}
.alert-critical { background: #FDE8E8; color: #991B1B; border-left: 4px solid var(--accent); }
.alert-high     { background: #FEF3C7; color: #92400E; border-left: 4px solid var(--warning); }
.alert-info     { background: #DBEAFE; color: #1E40AF; border-left: 4px solid var(--info); }
.alert-success  { background: #D1FAE5; color: #065F46; border-left: 4px solid var(--success); }

/* ── SECTION HEADERS ── */
.section-header {
    display: flex; align-items: center; gap: 0.5rem;
    font-size: 1.15rem; font-weight: 700; color: var(--text-main);
    margin: 1.5rem 0 0.8rem 0; padding-bottom: 0.5rem;
    border-bottom: 2px solid var(--border);
}

/* ── DATA CARDS (for results) ── */
.data-card {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 1.2rem; margin-bottom: 1rem;
    box-shadow: var(--shadow);
}
.data-card-header {
    font-size: 1rem; font-weight: 700; color: var(--primary);
    display: flex; align-items: center; gap: 0.5rem;
    margin-bottom: 0.6rem; padding-bottom: 0.5rem; border-bottom: 1px solid var(--border);
}

/* ── PRIORITY BADGES ── */
.priority-badge {
    display: inline-block; padding: 3px 10px; border-radius: 20px;
    font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
}
.badge-critical { background: #DC2626; color: white; }
.badge-high     { background: #EA580C; color: white; }
.badge-medium   { background: #D97706; color: white; }
.badge-low      { background: #16A34A; color: white; }

/* ── STATUS INDICATORS ── */
.status-dot {
    display: inline-block; width: 8px; height: 8px; border-radius: 50%;
    margin-right: 6px; vertical-align: middle;
}
.dot-active     { background: #DC2626; box-shadow: 0 0 6px rgba(220,38,38,0.4); }
.dot-monitoring { background: #F59E0B; box-shadow: 0 0 6px rgba(245,158,11,0.4); }
.dot-recovery   { background: #22C55E; box-shadow: 0 0 6px rgba(34,197,94,0.4); }
.dot-closed     { background: #94A3B8; }

/* ── BUTTONS ── */
div.stButton > button {
    border-radius: 8px; font-weight: 600; border: none;
    transition: all 0.15s;
}
div.stButton > button:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
}

/* ── TABS ── */
.stTabs [data-baseweb="tab-list"] { gap: 0; border-bottom: 2px solid var(--border); }
.stTabs [data-baseweb="tab"] {
    padding: 10px 20px; border-radius: 8px 8px 0 0; font-weight: 600;
    color: var(--text-muted); border: none; background: transparent;
}
.stTabs [aria-selected="true"] {
    color: var(--primary) !important; border-bottom: 3px solid var(--primary) !important;
    background: rgba(15,76,129,0.05);
}

/* ── EXPANDERS ── */
.streamlit-expanderHeader {
    font-weight: 600; border-radius: 8px; background: #F8FAFC;
    border: 1px solid var(--border);
}

/* ── METRICS ── */
[data-testid="stMetric"] {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 0.8rem 1rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.04);
}
[data-testid="stMetricLabel"] { font-weight: 600; font-size: 0.8rem; text-transform: uppercase; }

/* ── DISCLAIMER FOOTER ── */
.disclaimer {
    background: #FEF3C7; border: 1px solid #FDE68A; border-radius: 8px;
    padding: 0.6rem 1rem; font-size: 0.8rem; color: #92400E;
    text-align: center; margin-top: 1.5rem;
}

/* ── BHUVAN SECTION ── */
.bhuvan-banner {
    background: linear-gradient(135deg, #FF6B35 0%, #FF8F1C 100%);
    color: white; padding: 1rem 1.5rem; border-radius: var(--radius);
    margin-bottom: 1rem;
}
.bhuvan-banner h3 { margin: 0 0 0.3rem 0; font-weight: 700; }
.bhuvan-banner p  { margin: 0; opacity: 0.9; font-size: 0.85rem; }

/* ── CONFIDENCE GAUGE ── */
.confidence-bar {
    height: 8px; border-radius: 4px; background: #E2E8F0; overflow: hidden;
    margin-top: 4px;
}
.confidence-fill { height: 100%; border-radius: 4px; transition: width 0.5s; }
.conf-high   { background: linear-gradient(90deg, #22C55E, #16A34A); }
.conf-medium { background: linear-gradient(90deg, #F59E0B, #D97706); }
.conf-low    { background: linear-gradient(90deg, #EF4444, #DC2626); }

/* ── RESPONSIVE ── */
@media (max-width: 768px) {
    .page-header h1 { font-size: 1.3rem; }
    .stat-card .stat-value { font-size: 1.4rem; }
}
</style>
"""


# ============================================================
# REUSABLE COMPONENT FUNCTIONS
# ============================================================

def page_header(title: str, subtitle: str = "", icon: str = ""):
    """Render a professional gradient page header."""
    import streamlit as st
    st.markdown(f"""
    <div class="page-header">
        <h1>{icon} {title}</h1>
        {'<p>' + subtitle + '</p>' if subtitle else ''}
    </div>
    """, unsafe_allow_html=True)


def stat_card(icon: str, value, label: str, stripe: str = "blue", delta: str = ""):
    """Render a single stat card. Returns HTML string — use in st.markdown."""
    delta_html = f'<div class="stat-delta">{delta}</div>' if delta else ""
    return f"""
    <div class="stat-card">
        <div class="stat-stripe stripe-{stripe}"></div>
        <div class="stat-icon">{icon}</div>
        <div class="stat-value">{value}</div>
        <div class="stat-label">{label}</div>
        {delta_html}
    </div>
    """


def stat_row(cards_html: list):
    """Render a row of stat cards."""
    import streamlit as st
    cols = st.columns(len(cards_html))
    for col, html in zip(cols, cards_html):
        with col:
            st.markdown(html, unsafe_allow_html=True)


def section_header(icon: str, title: str):
    """Render a section header."""
    import streamlit as st
    st.markdown(f'<div class="section-header">{icon} {title}</div>', unsafe_allow_html=True)


def alert_banner(message: str, level: str = "info"):
    """Render a colored alert banner. level: critical|high|info|success"""
    import streamlit as st
    icons = {"critical": "🔴", "high": "🟠", "info": "ℹ️", "success": "✅"}
    st.markdown(f"""
    <div class="alert-banner alert-{level}">
        {icons.get(level, 'ℹ️')} {message}
    </div>
    """, unsafe_allow_html=True)


def priority_badge(level: str):
    """Return HTML for a priority badge."""
    css_class = f"badge-{level.lower()}"
    return f'<span class="priority-badge {css_class}">{level}</span>'


def status_dot(status: str):
    """Return HTML for a status dot."""
    css = {"Active": "dot-active", "Monitoring": "dot-monitoring",
           "Recovery": "dot-recovery", "Closed": "dot-closed"}.get(status, "dot-closed")
    return f'<span class="status-dot {css}"></span>{status}'


def confidence_bar(score: float):
    """Return HTML for a confidence bar (score 0-1)."""
    pct = round(score * 100, 1)
    css = "conf-high" if score >= 0.7 else "conf-medium" if score >= 0.4 else "conf-low"
    return f"""
    <div style="display:flex;align-items:center;gap:8px;">
        <span style="font-weight:600;min-width:45px;">{pct}%</span>
        <div class="confidence-bar" style="flex:1;">
            <div class="confidence-fill {css}" style="width:{pct}%;"></div>
        </div>
    </div>
    """


def data_card(title: str, icon: str = "📊"):
    """Context-manager-like helper. Use: data_card("Title"); with st.container(): ..."""
    import streamlit as st
    st.markdown(f"""
    <div class="data-card">
        <div class="data-card-header">{icon} {title}</div>
    </div>
    """, unsafe_allow_html=True)


def disclaimer():
    """Render the standard academic disclaimer footer."""
    import streamlit as st
    st.markdown("""
    <div class="disclaimer">
        ⚠️ <strong>Decision Support System Only</strong> — This is an academic project for demonstration purposes.
        All AI predictions require human verification. Not for official emergency dispatch.
    </div>
    """, unsafe_allow_html=True)
