"""Dashboard Page 16: Data Sources Management"""
import streamlit as st
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, disclaimer


# Default data sources to register
DEFAULT_SOURCES = [
    {
        "source_name": "Copernicus Data Space (Sentinel-1/2)",
        "source_type": "Satellite Imagery",
        "access_method": "API (OAuth2 required)",
        "base_url": "https://dataspace.copernicus.eu/",
        "requires_credentials": 1,
        "notes": "Free registration required. Sentinel-1 SAR for flood mapping, Sentinel-2 optical for land cover.",
    },
    {
        "source_name": "NASA Earthdata (Landsat)",
        "source_type": "Satellite Imagery",
        "access_method": "API (Bearer token required)",
        "base_url": "https://www.earthdata.nasa.gov/",
        "requires_credentials": 1,
        "notes": "Free NASA Earthdata account required. Landsat 8/9 imagery at 30m resolution.",
    },
    {
        "source_name": "ISRO Bhuvan",
        "source_type": "Satellite Imagery / GIS",
        "access_method": "Web portal / WMS (registration may be required)",
        "base_url": "https://bhuvan.nrsc.gov.in/",
        "requires_credentials": 1,
        "notes": "Indian satellite imagery. Not all products have open API access.",
    },
    {
        "source_name": "MOSDAC (ISRO)",
        "source_type": "Weather / Satellite",
        "access_method": "Web portal",
        "base_url": "https://www.mosdac.gov.in/",
        "requires_credentials": 0,
        "notes": "Meteorological and satellite data from ISRO. Bulk downloads may require registration.",
    },
    {
        "source_name": "India Meteorological Department (IMD)",
        "source_type": "Weather / Alerts",
        "access_method": "Web portal / Manual import",
        "base_url": "https://mausam.imd.gov.in/",
        "requires_credentials": 0,
        "notes": "Rainfall, cyclone, and weather warnings. No public API; data imported from website.",
    },
    {
        "source_name": "Central Water Commission (CWC)",
        "source_type": "Flood Alerts",
        "access_method": "Web portal / Manual import",
        "base_url": "https://ffs.india-water.gov.in/",
        "requires_credentials": 0,
        "notes": "Flood forecasting and water level data. Data manually checked and imported.",
    },
    {
        "source_name": "NDMA SACHET",
        "source_type": "Disaster Alerts",
        "access_method": "Web portal / SMS alerts",
        "base_url": "https://sachet.ndma.gov.in/",
        "requires_credentials": 0,
        "notes": "Official NDMA disaster alerts and early warnings. No public bulk API.",
    },
    {
        "source_name": "Census of India 2011",
        "source_type": "Population",
        "access_method": "CSV / Manual download",
        "base_url": "https://censusindia.gov.in/",
        "requires_credentials": 0,
        "notes": "District/state population data. Data is from 2011 Census (most recent available).",
    },
    {
        "source_name": "WorldPop",
        "source_type": "Population Grid",
        "access_method": "GeoTIFF download",
        "base_url": "https://www.worldpop.org/",
        "requires_credentials": 0,
        "notes": "Gridded population estimates at ~100m resolution. Available for India.",
    },
    {
        "source_name": "OpenStreetMap (Geofabrik India)",
        "source_type": "Infrastructure / Road Network",
        "access_method": "OSMnx / Geofabrik bulk download",
        "base_url": "https://download.geofabrik.de/asia/india.html",
        "requires_credentials": 0,
        "notes": "Roads, buildings, hospitals, schools, etc. Open data under ODbL license.",
    },
    {
        "source_name": "OpenWeatherMap",
        "source_type": "Weather",
        "access_method": "REST API (API key required)",
        "base_url": "https://openweathermap.org/api",
        "requires_credentials": 1,
        "notes": "Free tier: 60 calls/min. Provides temperature, humidity, rainfall, wind data.",
    },
    {
        "source_name": "X/Twitter API",
        "source_type": "Social Media / Disaster Reports",
        "access_method": "API v2 (Bearer token, paid plans)",
        "base_url": "https://developer.twitter.com/",
        "requires_credentials": 1,
        "notes": "API access is NOT free. System supports CSV import as alternative.",
    },
]


def render_data_sources():
    page_header("Data Sources Management",
                "Registry of all satellite, weather, population, and social media data sources", "📊")

    from database.db_manager import execute_query, execute_insert

    # ── Register defaults on first load ──
    existing = execute_query("SELECT source_name FROM data_sources")
    existing_names = {e["source_name"] for e in existing}

    if len(existing_names) < len(DEFAULT_SOURCES):
        new_count = 0
        for src in DEFAULT_SOURCES:
            if src["source_name"] not in existing_names:
                execute_insert(
                    """INSERT INTO data_sources 
                        (source_name, source_type, access_method, base_url, 
                         requires_credentials, notes, data_status, verification_status)
                    VALUES (?, ?, ?, ?, ?, ?, 'Registered', 'Documented')""",
                    (src["source_name"], src["source_type"], src["access_method"],
                     src["base_url"], src["requires_credentials"], src["notes"]))
                new_count += 1
        if new_count > 0:
            st.toast(f"Registered {new_count} default data sources")

    # ── Load all sources ──
    sources = execute_query("SELECT * FROM data_sources ORDER BY source_type, source_name")

    # ── Summary ──
    total = len(sources)
    types = set(s["source_type"] for s in sources)
    cred_required = sum(1 for s in sources if s.get("requires_credentials"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Sources", total)
    c2.metric("Source Types", len(types))
    c3.metric("Needs Credentials", cred_required)
    c4.metric("Open Access", total - cred_required)

    st.markdown("---")

    # ── Tabs ──
    tab_list, tab_add, tab_status = st.tabs(
        ["📋 All Sources", "➕ Add Source", "🔍 Credential Status"])

    # ── TAB 1: List ──
    with tab_list:
        for src in sources:
            cred_icon = "🔑" if src.get("requires_credentials") else "🌐"
            with st.expander(f"{cred_icon} {src['source_name']} — {src['source_type']}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Type:** {src.get('source_type', 'N/A')}")
                    st.markdown(f"**Access Method:** {src.get('access_method', 'N/A')}")
                    url = src.get("base_url", "")
                    if url:
                        st.markdown(f"**URL:** [{url}]({url})")
                with col2:
                    st.markdown(f"**Credentials Required:** {'Yes 🔑' if src.get('requires_credentials') else 'No 🌐'}")
                    st.markdown(f"**Status:** {src.get('data_status', 'Unknown')}")
                    st.markdown(f"**Last Update:** {src.get('last_successful_update', 'Never')}")
                    st.markdown(f"**Verification:** {src.get('verification_status', 'Unknown')}")
                notes = src.get("notes", "")
                if notes:
                    st.info(f"ℹ️ {notes}")

    # ── TAB 2: Add custom source ──
    with tab_add:
        st.markdown("### ➕ Register a New Data Source")
        with st.form("add_source"):
            name = st.text_input("Source Name*")
            stype = st.selectbox("Source Type", [
                "Satellite Imagery", "Weather", "Flood Alerts",
                "Disaster Alerts", "Population", "Population Grid",
                "Infrastructure / Road Network", "Social Media / Disaster Reports",
                "Other"
            ])
            access = st.text_input("Access Method", value="Manual Import")
            url = st.text_input("Base URL")
            cred = st.checkbox("Requires Credentials")
            notes = st.text_area("Notes")

            submitted = st.form_submit_button("Register Source")
            if submitted and name:
                execute_insert(
                    """INSERT INTO data_sources 
                        (source_name, source_type, access_method, base_url,
                         requires_credentials, notes, data_status, verification_status)
                    VALUES (?, ?, ?, ?, ?, ?, 'Registered', 'User Added')""",
                    (name, stype, access, url, int(cred), notes))
                st.success(f"Registered: {name}")
                st.rerun()

    # ── TAB 3: Credential status ──
    with tab_status:
        st.markdown("### 🔐 External Service Credential Status")
        from config.settings import (
            COPERNICUS_CLIENT_ID, NASA_EARTHDATA_TOKEN,
            OPENWEATHERMAP_API_KEY, TWITTER_BEARER_TOKEN,
        )
        creds = [
            ("Copernicus Data Space", COPERNICUS_CLIENT_ID, "COPERNICUS_CLIENT_ID, COPERNICUS_CLIENT_SECRET"),
            ("NASA Earthdata", NASA_EARTHDATA_TOKEN, "NASA_EARTHDATA_TOKEN"),
            ("OpenWeatherMap", OPENWEATHERMAP_API_KEY, "OPENWEATHERMAP_API_KEY"),
            ("X/Twitter API", TWITTER_BEARER_TOKEN, "TWITTER_BEARER_TOKEN"),
        ]
        for name, val, env_var in creds:
            if val:
                st.success(f"✅ **{name}**: Credential configured (`{env_var}`)")
            else:
                st.warning(f"⚠️ **{name}**: Not configured. Set `{env_var}` in `.env` file")

        st.markdown("---")
        st.info("""
        **How to configure credentials:**
        1. Copy `.env.example` to `.env`
        2. Fill in your API keys
        3. Restart the application
        
        Services without credentials will use demo/simulated data or manual import mode.
        """)

    disclaimer()
