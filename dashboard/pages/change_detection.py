"""Dashboard Page 5: Image Change Detection & Disaster Impact Verification"""
import streamlit as st
import sys
import os
import numpy as np
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import SATELLITE_DATA_DIR
from dashboard.theme import (
    page_header, section_header, alert_banner, stat_card, stat_row,
    confidence_bar, disclaimer
)


def render_change_detection():
    page_header(
        "Pre/Post Disaster Change Detection & Verification",
        "Compare multi-temporal satellite imagery to verify, classify, and quantify disaster-induced surface alterations",
        "🔄"
    )

    event_id = st.session_state.get("selected_event_id")
    if st.session_state.get("cd_event") != event_id:
        st.session_state.pop("cd_pre_path", None)
        st.session_state.cd_event = event_id
    st.info("Use Earth Review for dated Sentinel imagery and building pairs. RGB changes alone cannot confirm a disaster.")

    from modules.change_detection.change_detector import ChangeDetector
    detector = ChangeDetector()

    # Input source options
    tab_upload, tab_library, tab_demo = st.tabs([
        "📤 Upload Image Pair", "📚 Event Satellite Library", "🎮 Instant Demo Scenario"
    ])

    pre_path = None
    post_path = None
    pre_label = "Pre-Disaster"
    post_label = "Post-Disaster"
    pre_img_id = 0
    post_img_id = 0

    tmp = SATELLITE_DATA_DIR / "temp"
    tmp.mkdir(parents=True, exist_ok=True)

    with tab_upload:
        st.markdown("Upload local pre-disaster and post-disaster satellite or aerial imagery.")
        c1, c2 = st.columns(2)
        with c1:
            pre_file = st.file_uploader("Upload PRE-disaster image", type=["tif", "tiff", "png", "jpg", "jpeg"], key="pre_cd")
        with c2:
            post_file = st.file_uploader("Upload POST-disaster image", type=["tif", "tiff", "png", "jpg", "jpeg"], key="post_cd")

        if pre_file and post_file:
            from hashlib import sha256
            p_pre = tmp / f"pre_{sha256(pre_file.getbuffer()).hexdigest()}{Path(pre_file.name).suffix}"
            p_post = tmp / f"post_{sha256(post_file.getbuffer()).hexdigest()}{Path(post_file.name).suffix}"
            with open(p_pre, "wb") as f:
                f.write(pre_file.getbuffer())
            with open(p_post, "wb") as f:
                f.write(post_file.getbuffer())
            pre_path = str(p_pre)
            post_path = str(p_post)
            pre_label = f"Pre: {pre_file.name}"
            post_label = f"Post: {post_file.name}"

    with tab_library:
        if not event_id:
            st.info("👈 Select an active disaster event in the sidebar to load images from its library.")
        else:
            from database.db_manager import execute_query
            sat_imgs = execute_query(
                "SELECT image_id, file_name, file_path, source_satellite, acquisition_date FROM satellite_images WHERE event_id=? ORDER BY image_id DESC",
                (event_id,)
            )
            # Filter only files that exist on disk
            valid_imgs = [img for img in sat_imgs if img.get("file_path") and os.path.exists(img["file_path"])]

            if len(valid_imgs) >= 2:
                st.markdown(f"Found **{len(valid_imgs)}** registered satellite images for event `{event_id}`.")
                img_options = {f"#{img['image_id']} - {img['file_name']} ({img['source_satellite'] or 'Satellite'})": img for img in valid_imgs}
                opt_keys = list(img_options.keys())

                c1, c2 = st.columns(2)
                with c1:
                    pre_sel = st.selectbox("Select Baseline / PRE-Disaster Image:", opt_keys, index=1 if len(opt_keys) > 1 else 0)
                with c2:
                    post_sel = st.selectbox("Select Target / POST-Disaster Image:", opt_keys, index=0)

                if st.button("📥 Load Selected Pair from Library", use_container_width=True):
                    if pre_sel == post_sel:
                        st.warning("Choose two different scenes.")
                        return
                    pre_item = img_options[pre_sel]
                    post_item = img_options[post_sel]
                    pre_path = pre_item["file_path"]
                    post_path = post_item["file_path"]
                    pre_img_id = pre_item["image_id"]
                    post_img_id = post_item["image_id"]
                    pre_label = f"Library #{pre_img_id}"
                    post_label = f"Library #{post_img_id}"
                    st.session_state["cd_pre_path"] = pre_path
                    st.session_state["cd_post_path"] = post_path
                    st.session_state["cd_pre_id"] = pre_img_id
                    st.session_state["cd_post_id"] = post_img_id
                    st.success("Loaded image pair from database!")
            else:
                st.info("Less than 2 satellite images registered for this event. Upload an image pair or generate a demo below.")

    with tab_demo:
        st.markdown(
            "Generate a synthetic high-resolution **pre/post disaster flood inundation scenario** "
            "(normal river valley vs riverbank breach with floodwaters) to test verification immediately."
        )
        if st.button("🚀 Generate & Load Demonstration Image Pair", type="primary", use_container_width=True):
            p_pre, p_post = detector.generate_demo_pair(event_id=event_id or "DEMO")
            st.session_state["cd_pre_path"] = p_pre
            st.session_state["cd_post_path"] = p_post
            st.session_state["cd_pre_id"] = 0
            st.session_state["cd_post_id"] = 0
            st.success("Demonstration scenario generated and loaded!")

    # Check session state for loaded paths
    if bool(pre_file) != bool(post_file):
        st.info("Add the other uploaded image to compare this pair.")
        return
    if not pre_path and st.session_state.get("cd_pre_path"):
        pre_path = st.session_state.get("cd_pre_path")
        post_path = st.session_state.get("cd_post_path")
        pre_img_id = st.session_state.get("cd_pre_id", 0)
        post_img_id = st.session_state.get("cd_post_id", 0)

    st.markdown("---")

    # If both images are ready for processing
    if pre_path and post_path and os.path.exists(pre_path) and os.path.exists(post_path):
        st.caption("Source · " + ("Uploaded pair" if pre_file else "Event library" if pre_img_id else "Synthetic demonstration"))
        section_header("⚙️", "Detection settings")

        col_cfg1, col_cfg2 = st.columns(2)
        with col_cfg1:
            threshold = st.slider(
                "Change Detection Sensitivity Threshold",
                min_value=0.05, max_value=0.80, value=0.25, step=0.05,
                help="Lower threshold captures subtle ground moisture/silt; higher threshold focuses on severe inundation/destruction."
            )
        with col_cfg2:
            method = st.selectbox(
                "Spectral Difference Method",
                ["absolute", "normalized", "signed"],
                format_func=lambda x: {
                    "absolute": "Absolute Difference (|Post - Pre|)",
                    "normalized": "Normalized Difference ((Post-Pre)/(Post+Pre))",
                    "signed": "Signed Difference (Directional shift)"
                }.get(x, x),
                help="Absolute is best for general surface disturbance; Normalized is less sensitive to illumination differences."
            )

        if st.button("🔍 Compare Images", type="primary", use_container_width=True):
            with st.spinner("Analyzing multi-temporal imagery and verifying disaster changes..."):
                result = detector.detect_changes(pre_path, post_path, threshold=threshold, method=method)

            if "error" in result:
                if result.get("rejected"):
                    alert_banner(
                        f"🚫 <b>Pair rejected — not a pre/post disaster comparison</b><br>{result['error']}",
                        "critical",
                    )
                    align = (result.get("details") or {}).get("alignment") or {}
                    if align:
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Scene similarity", f"{align.get('ssim', 0):.2f}")
                        c2.metric("Color match", f"{align.get('histogram_correlation', 0):.2f}")
                        c3.metric("Matched landmarks", align.get("feature_matches", 0))
                    st.error("Upload two photos of the same location: one from before the disaster and one from after it.")
                else:
                    st.error(f"❌ Verification failed: {result['error']}")
                    if "details" in result:
                        st.json(result["details"])
            else:
                # ── VERIFICATION BANNER ──
                verdict = result.get("verification_verdict", "VERIFIED")
                conf = result.get("verification_confidence", 0.0)
                sev = result.get("severity_level", "Moderate")

                if "EXTENSIVE" in verdict:
                    alert_banner(f"🔴 **{verdict}** — {result.get('explanation')}", "critical")
                elif "MODERATE" in verdict:
                    alert_banner(f"🟠 **{verdict}** — {result.get('explanation')}", "high")
                elif "POSSIBLE" in verdict:
                    alert_banner(f"🟡 **{verdict}** — {result.get('explanation')}", "info")
                else:
                    alert_banner(f"🟢 **{verdict}** — {result.get('explanation')}", "success")

                # ── STAT CARDS ──
                pct = result.get("changed_percentage", 0.0)
                px_count = result.get("changed_pixels", 0)
                area_sqkm = result.get("changed_area_sqkm", 0.0)
                coherence = result.get("spatial_coherence", 0.0)

                stat_row([
                    stat_card("🌊", f"{pct:.1f}%", "Altered Surface Area", "red" if pct > 10 else "orange"),
                    stat_card("🎯", f"{conf * 100:.0f}%", "Change heuristic", "blue"),
                    stat_card("⚠️", sev, "Change extent", "purple"),
                    stat_card("🧩", f"{coherence * 100:.0f}%", "Spatial Coherence", "green"),
                ])

                st.markdown("")

                # ── VISUAL ANALYSIS ──
                section_header("🛰️", "Multi-Temporal Visual Comparison & Change Mapping")

                from modules.satellite_analysis.satellite_processor import SatelliteProcessor
                proc = SatelliteProcessor()
                pre_raw = proc.load_image(pre_path)["image_array"]
                post_raw = proc.load_image(post_path)["image_array"]

                def to_display(arr):
                    if arr.ndim == 3 and arr.shape[0] >= 1:
                        d = arr[0] if arr.shape[0] == 1 else arr[:3].transpose(1, 2, 0)
                    elif arr.ndim == 2:
                        d = arr
                    else:
                        d = arr
                    d = d.astype(np.float32)
                    mn, mx = float(d.min()), float(d.max())
                    if mx - mn > 1e-6:
                        d = (d - mn) / (mx - mn)
                    return np.clip(np.nan_to_num(d), 0, 1)

                c1, c2 = st.columns(2)
                with c1:
                    st.markdown(f"**1. Pre-Disaster Image** (`{Path(pre_path).name}`)")
                    st.image(to_display(pre_raw), use_container_width=True)
                with c2:
                    st.markdown(f"**2. Post-Disaster Image** (`{Path(post_path).name}`)")
                    st.image(to_display(post_raw), use_container_width=True)

                overlay = detector.create_overlay(post_raw, result["change_mask"])

                c3, c4 = st.columns(2)
                with c3:
                    st.markdown("**3. Binary Change Mask (White = Visible Change)**")
                    st.image(result["change_mask"] * 255, use_container_width=True)
                with c4:
                    st.markdown("**4. Impact Overlay (Red = Visible Changes)**")
                    st.image(overlay, use_container_width=True)

                # ── EVIDENCE & DETAILS BREAKDOWN ──
                section_header("📋", "Disaster Verification Diagnostics")
                col_d1, col_d2 = st.columns(2)
                with col_d1:
                    st.markdown(f"**Primary Change Signature:** `{result.get('change_type', 'General')}`")
                    st.markdown(f"**Description:** {result.get('change_description', '')}")
                    st.markdown(f"**Spectral Reflectance Shift (Δ):** `{result.get('spectral_delta', 0.0):+.3f}`")
                    st.markdown(f"**Coherent Change Clusters:** `{result.get('cluster_count', 0)}` distinct zones")
                with col_d2:
                    st.markdown(f"**Changed Pixels:** `{px_count:,}` of `{result.get('total_pixels', 0):,}` total")
                    st.write(f"Estimated area: {area_sqkm:.4f} km²" if area_sqkm else "Area unavailable or zero")
                    st.markdown(f"**Alignment Status:** `{result.get('validation', {}).get('alignment_status', 'Matched')}`")
                    st.markdown(f"**Detection Method:** `{method.upper()}` (Threshold: `{threshold}`)")

                from dashboard.pages.earth_review import export
                bundle = export({"before": (to_display(pre_raw)*255).astype("uint8"),
                                 "after": (to_display(post_raw)*255).astype("uint8"),
                                 "overlay": overlay}, dict(method=method, threshold=threshold, change_pct=pct))
                st.download_button("Download comparison ZIP", bundle, "comparison.zip")
                # Keep synthetic and unlinked uploads out of incident evidence.
                if event_id and pre_img_id and post_img_id:
                    # Save overlay and mask to disk
                    res_dir = SATELLITE_DATA_DIR / event_id
                    res_dir.mkdir(parents=True, exist_ok=True)
                    overlay_file = res_dir / f"change_overlay_{event_id}_{int(threshold*100)}.png"
                    mask_file = res_dir / f"change_mask_{event_id}_{int(threshold*100)}.png"

                    Image.fromarray(overlay).save(overlay_file)
                    Image.fromarray((result["change_mask"] * 255).astype(np.uint8)).save(mask_file)

                    rec_id = detector.save_results(
                        event_id=event_id,
                        pre_image_id=pre_img_id,
                        post_image_id=post_img_id,
                        results=result,
                        diff_image_path=str(mask_file),
                        overlay_image_path=str(overlay_file),
                    )
                    st.success(f"✅ Change verification result recorded in database (Record #{rec_id})! "
                               "Disaster Verification Engine will now include this satellite evidence.")
    else:
        st.info("💡 Select or upload a pre-disaster and post-disaster image above to begin change verification.")

    disclaimer()

