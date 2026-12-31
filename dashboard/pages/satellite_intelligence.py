"""Dashboard Page 3: Satellite Intelligence — with Bhuvan Integration"""
import streamlit as st
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, alert_banner, stat_card, stat_row, disclaimer

BHOONIDHI_URL = "https://bhoonidhi.nrsc.gov.in/"


def render_satellite_intelligence():
    page_header("Satellite Intelligence",
                "Multi-source satellite imagery — ISRO Bhuvan, Copernicus, NASA Earthdata", "🛰️")

    event_id = st.session_state.get("selected_event_id")

    tab1, tab2, tab3, tab4 = st.tabs([
        "🇮🇳 ISRO Bhuvan", "📤 Upload & Import", "🔍 Search Sources", "📚 Image Library"
    ])

    # ── TAB 1: BHUVAN INTEGRATION ──
    with tab1:
        st.markdown("""
        <div class="bhuvan-banner">
            <h3>🇮🇳 ISRO Bhuvan Satellite Data</h3>
            <p>Access Indian satellite imagery from Resourcesat, Cartosat, and RISAT via Bhuvan's WMS services</p>
        </div>
        """, unsafe_allow_html=True)

        from modules.data_collection.bhuvan_client import BhuvanSatelliteClient
        bhuvan = BhuvanSatelliteClient()

        sub_tab1, sub_tab2, sub_tab3 = st.tabs([
            "📡 Fetch Imagery", "📋 Available Layers", "📦 Bhoonidhi (Raw Data)"
        ])

        with sub_tab1:
            section_header("📡", "Fetch Bhuvan Satellite Image for Disaster Area")

            if not event_id:
                alert_banner("Select a disaster event to fetch Bhuvan imagery for its location.", "info")
            else:
                from database.db_manager import get_disaster_event
                event = get_disaster_event(event_id)
                lat = float(event.get("latitude") or 0)
                lon = float(event.get("longitude") or 0)

                safe_lat = lat if 6.0 <= lat <= 37.0 else 28.6139
                safe_lon = lon if 68.0 <= lon <= 98.0 else 77.2090
                c1, c2, c3 = st.columns(3)
                with c1:
                    lat_input = st.number_input("Latitude", value=safe_lat, format="%.4f",
                                                 min_value=6.0, max_value=37.0, key="bhuvan_lat")
                with c2:
                    lon_input = st.number_input("Longitude", value=safe_lon, format="%.4f",
                                                 min_value=68.0, max_value=98.0, key="bhuvan_lon")
                with c3:
                    radius = st.number_input("Radius (km)", value=15.0, min_value=1.0,
                                              max_value=100.0, step=5.0, key="bhuvan_radius")

                view_mode = st.radio(
                    "What to fetch",
                    ["Street-level: older photo and latest photo", "Regional Bhuvan overview"],
                    horizontal=True,
                    key="bhuvan_view_mode",
                )
                street_zoom = 17
                if view_mode.startswith("Street"):
                    street_zoom = st.slider(
                        "Street zoom (17–18 shows individual streets and building roofs)",
                        min_value=15, max_value=18, value=17, key="bhuvan_street_zoom",
                    )
                    st.caption(
                        "Bhuvan's own tiles stay at a regional scale, so street photos come from "
                        "the public satellite mosaic for these coordinates: one older archive and one latest image."
                    )

                if view_mode.startswith("Street") and st.button(
                    "Fetch older and latest street photos", use_container_width=True, type="primary"
                ):
                    with st.spinner("Downloading street-scale photos for this latitude and longitude..."):
                        pair = bhuvan.fetch_street_before_after(
                            lat_input, lon_input, zoom=int(street_zoom),
                            grid_size=3, event_id=event_id, save=True,
                        )
                    if pair.get("status") != "success":
                        st.error(pair.get("message", "Could not download street photos."))
                    else:
                        st.session_state["street_pair"] = {
                            "older_path": (pair.get("older_file") or {}).get("file_path"),
                            "latest_path": (pair.get("current_file") or {}).get("file_path"),
                            "older_id": (pair.get("older_file") or {}).get("image_id", 0),
                            "latest_id": (pair.get("current_file") or {}).get("image_id", 0),
                            "older_label": pair.get("older_label", "Archive"),
                            "note": pair.get("note", ""),
                        }
                        st.success("Street photos saved on this event.")

                saved_pair = st.session_state.get("street_pair") if view_mode.startswith("Street") else None
                if saved_pair:
                    import os
                    from PIL import Image
                    left, right = st.columns(2)
                    with left:
                        st.markdown(f"**Older photo** — {saved_pair.get('older_label', 'Archive')}")
                        older_path = saved_pair.get("older_path")
                        if older_path and os.path.exists(older_path):
                            st.image(Image.open(older_path), use_container_width=True)
                        else:
                            st.warning("No older archive tile was available at this zoom. Try zoom 15 or 16.")
                    with right:
                        st.markdown("**Latest photo** — current satellite view of the same streets")
                        latest_path = saved_pair.get("latest_path")
                        if latest_path and os.path.exists(latest_path):
                            st.image(Image.open(latest_path), use_container_width=True)
                    if saved_pair.get("older_path") and saved_pair.get("latest_path"):
                        if st.button("Use this pair in Change Detection", use_container_width=True):
                            st.session_state["cd_pre_path"] = saved_pair["older_path"]
                            st.session_state["cd_post_path"] = saved_pair["latest_path"]
                            st.session_state["cd_pre_id"] = saved_pair.get("older_id", 0)
                            st.session_state["cd_post_id"] = saved_pair.get("latest_id", 0)
                            st.session_state.cd_event = event_id
                            st.session_state.destination = "🔄 Change Detection"
                            st.rerun()
                    st.caption(saved_pair.get("note", ""))

                if view_mode.startswith("Regional") and st.button("🛰️ Fetch Bhuvan Satellite Image", use_container_width=True, type="primary"):
                    with st.spinner("Connecting to ISRO Bhuvan WMS..."):
                        result = bhuvan.fetch_disaster_area_image(
                            lat_input, lon_input, radius,
                            event_id=event_id, save=True)

                    if result.get("status") == "success":
                        st.success(f"✅ Image fetched and saved! Image ID: {result.get('image_id', 'N/A')}")

                        col1, col2 = st.columns([2, 1])
                        with col1:
                            from PIL import Image
                            img = Image.open(result["file_path"])
                            st.image(img, caption=f"Bhuvan Satellite — {lat_input:.4f}°N, {lon_input:.4f}°E (±{radius}km)",
                                     use_container_width=True)
                        with col2:
                            st.markdown("**Image Details:**")
                            st.markdown(f"- **Source:** ISRO Bhuvan (Resourcesat/Cartosat)")
                            st.markdown(f"- **Coverage:** {radius*2:.0f} × {radius*2:.0f} km approx")
                            st.markdown(f"- **Zoom Level:** {result.get('zoom', 'N/A')}")
                            st.markdown(f"- **Tile Grid:** {result.get('grid', 'N/A')}")
                            st.markdown(f"- **Tiles Fetched:** {result.get('tiles_fetched', 'N/A')}")
                            st.markdown(f"- **Size:** {result.get('width')} × {result.get('height')} px")
                            st.markdown(f"- **File:** `{result.get('file_name', '')}`")
                            if result.get("database_registered"):
                                st.success("Registered in database")

                        st.caption("⚠️ Bhuvan WMS provides rendered visualization tiles. "
                                   "For raw GeoTIFF imagery, use Bhoonidhi (see Raw Data tab).")
                    elif result.get("status") == "offline":
                        alert_banner(f"Cannot reach Bhuvan: {result.get('message', '')}. "
                                     "Check your internet connection.", "high")
                    else:
                        st.error(f"Fetch failed: {result.get('message', 'Unknown error')}")

        with sub_tab2:
            section_header("📋", "Available Bhuvan WMS Layers")
            layers = bhuvan.get_available_layers()
            import pandas as pd
            df = pd.DataFrame(layers)
            st.dataframe(df, use_container_width=True, hide_index=True)

            if st.button("🔄 Discover All Layers via GetCapabilities"):
                with st.spinner("Querying Bhuvan WMS..."):
                    caps = bhuvan.get_capabilities()
                if caps.get("status") == "success":
                    st.success(f"Found {caps['total_layers']} layers")
                    cap_df = pd.DataFrame(caps["layers"])
                    st.dataframe(cap_df, use_container_width=True, hide_index=True, height=400)
                else:
                    st.warning(f"Cannot fetch capabilities: {caps.get('message', '')}")

        with sub_tab3:
            section_header("📦", "ISRO Bhoonidhi — Raw Satellite Data Ordering")
            info = bhuvan.get_bhoonidhi_info()

            st.markdown(f"**{info['description']}**")
            st.markdown(f"🔗 Portal: [{BHOONIDHI_URL}]({BHOONIDHI_URL})")
            st.markdown(f"📝 Register: [{info['registration_url']}]({info['registration_url']})")

            st.markdown("**Available Satellites:**")
            for sat in info["available_satellites"]:
                st.markdown(f"- {sat}")

            section_header("🎯", "Recommended for Disasters")
            recs = info.get("recommended_for_disasters", {})
            for dtype, sat in recs.items():
                st.markdown(f"- **{dtype.replace('_', ' ').title()}**: {sat}")

            section_header("📝", "How to Order Data")
            for step in info.get("access_steps", []):
                st.markdown(step)

            # MOSDAC info
            st.markdown("---")
            section_header("🌤️", "MOSDAC — Weather Satellite Data")
            mosdac = bhuvan.get_mosdac_info()
            st.markdown(f"**{mosdac['description']}**")
            st.markdown(f"🔗 [{mosdac['url']}]({mosdac['url']})")
            for prod in mosdac["available_products"]:
                st.markdown(f"- {prod}")

    # ── TAB 2: UPLOAD & IMPORT ──
    with tab2:
        section_header("📤", "Upload Satellite Image")
        uploaded = st.file_uploader("Upload satellite image (GeoTIFF, PNG, JPG)",
                                     type=["tif", "tiff", "png", "jpg", "jpeg"])
        if uploaded and event_id:
            c1, c2 = st.columns(2)
            with c1:
                source = st.selectbox("Satellite Source", [
                    "ISRO Bhuvan (Resourcesat)", "ISRO RISAT-1A (SAR)", "Sentinel-1 SAR",
                    "Sentinel-2 Optical", "Landsat 8/9", "Cartosat-2S", "Other"])
                acq_date = st.date_input("Acquisition Date")
            with c2:
                img_type = st.selectbox("Image Type", ["Pre-Disaster", "Post-Disaster", "Other"])

            if st.button("📤 Import Image", use_container_width=True, type="primary"):
                from config.settings import SATELLITE_DATA_DIR
                save_dir = SATELLITE_DATA_DIR / event_id
                save_dir.mkdir(parents=True, exist_ok=True)
                save_path = save_dir / uploaded.name
                with open(save_path, "wb") as f:
                    f.write(uploaded.getbuffer())
                from modules.data_collection.data_collector import SatelliteDataCollector
                collector = SatelliteDataCollector()
                try:
                    img_id = collector.import_local_satellite(
                        str(save_path), event_id, source, acq_date.strftime("%Y-%m-%d"))
                    st.success(f"✅ Image imported! ID: {img_id}")
                except Exception as e:
                    st.error(f"Import failed: {e}")
        elif not event_id:
            alert_banner("Select a disaster event from the sidebar first.", "info")

    # ── TAB 3: SEARCH SOURCES ──
    with tab3:
        section_header("🔍", "Search External Satellite Sources")

        sources_info = [
            ("🇮🇳 ISRO Bhuvan", "https://bhuvan.nrsc.gov.in/", "Indian satellite imagery (Resourcesat, Cartosat, RISAT)", "Free for visualization, registration for raw data"),
            ("🇮🇳 ISRO Bhoonidhi", "https://bhoonidhi.nrsc.gov.in/", "Order raw Indian satellite data", "Free registration required"),
            ("🇪🇺 Copernicus Data Space", "https://dataspace.copernicus.eu/", "Sentinel-1 SAR, Sentinel-2 optical", "Free registration, API access"),
            ("🇺🇸 NASA Earthdata", "https://earthdata.nasa.gov/", "Landsat, MODIS, global datasets", "Free registration required"),
            ("🇺🇸 USGS EarthExplorer", "https://earthexplorer.usgs.gov/", "Landsat, aerial imagery", "Free registration required"),
            ("🌤️ MOSDAC", "https://www.mosdac.gov.in/", "INSAT-3D meteorological satellite data", "Free registration"),
        ]

        for name, url, desc, access in sources_info:
            with st.expander(f"{name}"):
                st.markdown(f"**Description:** {desc}")
                st.markdown(f"**Access:** {access}")
                st.markdown(f"🔗 **URL:** [{url}]({url})")

        st.markdown("---")
        st.info("💡 **Tip for Flood Analysis:** Use Sentinel-1 SAR imagery from Copernicus — "
                "radar works through clouds and darkness, ideal for flood mapping during monsoon.")

    # ── TAB 4: IMAGE LIBRARY ──
    with tab4:
        section_header("📚", "Satellite Image Library")
        if not event_id:
            st.info("Select a disaster event to view its images")
        else:
            _render_image_library(event_id)

    disclaimer()


def _render_image_library(event_id: str):
    import os
    from database.db_manager import execute_query
    images = execute_query(
        "SELECT * FROM satellite_images WHERE event_id=? ORDER BY upload_date DESC", (event_id,))
    if images:
        stat_row([
            stat_card("🛰️", len(images), "Total Images", "blue"),
            stat_card("📡", len(set(i.get("source_satellite", "") for i in images)), "Sources", "purple"),
        ])
        st.markdown("")

        for img in images:
            with st.expander(f"📸 {img.get('file_name', 'Unknown')} — {img.get('source_satellite', 'Unknown')}"):
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown(f"**Source:** {img.get('source_satellite', 'Unknown')}")
                    st.markdown(f"**Date:** {img.get('acquisition_date', 'Unknown')}")
                    st.markdown(f"**Size:** {img.get('width', '?')} × {img.get('height', '?')} px")
                    st.markdown(f"**Bands:** {img.get('bands', 'Unknown')}")
                    st.markdown(f"**CRS:** {img.get('crs', 'N/A')}")
                with c2:
                    if img.get("file_path") and os.path.exists(img["file_path"]):
                        try:
                            from PIL import Image
                            pil_img = Image.open(img["file_path"])
                            st.image(pil_img, caption=img.get("file_name", ""),
                                     use_container_width=True)
                        except Exception:
                            st.info("Preview not available for this format")
    else:
        st.info("No satellite images. Use the ISRO Bhuvan or Upload tab to add imagery.")
