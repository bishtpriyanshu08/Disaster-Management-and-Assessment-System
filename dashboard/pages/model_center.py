"""Dashboard Page 15: AI Model Center"""
import streamlit as st
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from dashboard.theme import page_header, section_header, disclaimer


def render_model_center():
    page_header("AI Model Center",
                "Manage, train, inspect, and evaluate all AI models powering this system", "🤖")

    from config.settings import (
        NLP_MODEL_PATH, NLP_CLASSIFIER_PATH, NLP_TFIDF_PATH,
        FLOOD_MODEL_PATH, FLOOD_MODEL_CHECKPOINT, FLOOD_IMAGE_SIZE, FLOOD_EPOCHS, FLOOD_LEARNING_RATE,
        DAMAGE_MODEL_PATH, DAMAGE_MODEL_CHECKPOINT, DAMAGE_IMAGE_SIZE, DAMAGE_EPOCHS,
    )
    from database.db_manager import execute_query

    with st.expander("Building pairs · xBD logistic regression · experimental", expanded=True):
        st.write("4,655 training crops · 3,029 test crops · major or destroyed vs minor or intact")
        st.caption("At 0.50 · Precision 51.3% · Recall 61.3% · F1 55.9%. At the app alert threshold of 0.75, precision rises to 71.3% and recall falls to 29.1%.")
        st.caption("xBD subset, Gupta et al. 2019 / Maxar Open Data. Academic use under CC BY-NC-SA 4.0. No local field validation.")
    # ── Model overview cards ──
    models_info = [
        {
            "name": "NLP Disaster Classifier",
            "type": "TF-IDF + Logistic Regression",
            "framework": "scikit-learn",
            "checkpoint_exists": NLP_CLASSIFIER_PATH.exists() and NLP_TFIDF_PATH.exists(),
            "checkpoint_path": str(NLP_CLASSIFIER_PATH),
            "purpose": "Classify disaster reports into 10 categories and identify emergency type",
            "dataset": "180+ built-in demo samples (production: CrisisNLP, HumAID)",
        },
        {
            "name": "Flood Detection U-Net",
            "type": "U-Net (Encoder-Decoder CNN)",
            "framework": "PyTorch",
            "checkpoint_exists": FLOOD_MODEL_CHECKPOINT.exists(),
            "checkpoint_path": str(FLOOD_MODEL_CHECKPOINT),
            "purpose": "Semantic segmentation of flooded areas from satellite/SAR imagery",
            "dataset": "Synthetic SAR dataset (production: Sen1Floods11)",
        },
        {
            "name": "Damage Assessment CNN",
            "type": "4-block CNN Classifier",
            "framework": "PyTorch",
            "checkpoint_exists": DAMAGE_MODEL_CHECKPOINT.exists(),
            "checkpoint_path": str(DAMAGE_MODEL_CHECKPOINT),
            "purpose": "Classify building damage into 4 levels: No Damage, Minor, Major, Destroyed",
            "dataset": "Synthetic dataset (production: xBD satellite dataset)",
        },
        {
            "name": "Emergency Priority Scorer",
            "type": "Rule-Based Transparent Scoring",
            "framework": "Python (no ML training needed)",
            "checkpoint_exists": True,
            "checkpoint_path": "N/A — rule-based, no model file",
            "purpose": "Calculate emergency priority using 9 weighted factors (max 100 points)",
            "dataset": "Uses live data from all modules (no training dataset)",
        },
    ]

    # Summary
    trained = sum(1 for m in models_info if m["checkpoint_exists"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Models", len(models_info))
    c2.metric("Ready / Trained", f"{trained}/{len(models_info)}")
    c3.metric("Framework Mix", "scikit-learn, PyTorch, Rule-based")

    st.markdown("---")

    # ── Tabs for each model ──
    tab_nlp, tab_flood, tab_damage, tab_priority, tab_records = st.tabs(
        ["📝 NLP Classifier", "🌊 Flood U-Net", "🏚️ Damage CNN",
         "🚨 Priority Scorer", "📊 Training Records"])

    # ═══ TAB 1: NLP Classifier ═══
    with tab_nlp:
        m = models_info[0]
        _render_model_header(m)
        st.markdown("**Architecture:** TF-IDF vectorizer (max 10,000 features) → Logistic Regression (multi-class)")

        col_t, col_m = st.columns(2)
        with col_t:
            if st.button("🎓 Train NLP Model", use_container_width=True):
                with st.spinner("Training NLP classifier on demo data..."):
                    try:
                        from modules.nlp.nlp_processor import DisasterNLPProcessor
                        nlp = DisasterNLPProcessor()
                        metrics = nlp.train_model()
                        st.success("NLP model trained successfully!")
                        if metrics:
                            st.json(metrics)
                    except Exception as e:
                        st.error(f"Training error: {e}")
        with col_m:
            if m["checkpoint_exists"]:
                st.success("✅ Model checkpoint available")
            else:
                st.warning("⚠️ No trained model found. Train the model first.")

        # Show training records
        _show_training_records("nlp_disaster_classifier")

        # Test prediction
        st.markdown("#### 🧪 Quick Test")
        test_text = st.text_input("Enter text to classify:", value="Heavy flooding in Haldwani, people trapped on rooftops",
                                  key="nlp_test")
        if st.button("Predict", key="nlp_predict"):
            try:
                from modules.nlp.nlp_processor import DisasterNLPProcessor
                nlp = DisasterNLPProcessor()
                nlp.load_model()
                result = nlp.predict(test_text)
                st.json(result)
            except Exception as e:
                st.error(f"Prediction error: {e}")

    # ═══ TAB 2: Flood U-Net ═══
    with tab_flood:
        m = models_info[1]
        _render_model_header(m)
        st.markdown(f"""
        **Architecture:** U-Net with skip connections
        - Encoder: 64 → 128 → 256 → 512 channels
        - Bottleneck: 1024 channels
        - Decoder: 512 → 256 → 128 → 64 channels
        - Input size: {FLOOD_IMAGE_SIZE}×{FLOOD_IMAGE_SIZE}
        - Output: Binary flood mask
        """)

        col_t, col_m = st.columns(2)
        with col_t:
            epochs = st.number_input("Training epochs", min_value=1, max_value=100,
                                     value=FLOOD_EPOCHS, key="flood_epochs")
            if st.button("🎓 Train Flood Model", use_container_width=True):
                with st.spinner(f"Training U-Net for {epochs} epochs on synthetic SAR data..."):
                    try:
                        from modules.flood_detection.flood_model import FloodDetector
                        detector = FloodDetector()
                        history = detector.train_model(epochs=int(epochs))
                        st.success("Flood model trained!")
                        if history and "train_loss" in history:
                            try:
                                import plotly.graph_objects as go
                                fig = go.Figure()
                                fig.add_trace(go.Scatter(y=history["train_loss"], name="Train Loss"))
                                if "val_loss" in history:
                                    fig.add_trace(go.Scatter(y=history["val_loss"], name="Val Loss"))
                                fig.update_layout(title="Training History", xaxis_title="Epoch", yaxis_title="Loss")
                                st.plotly_chart(fig, use_container_width=True)
                            except ImportError:
                                st.write("Loss history:", history)
                    except Exception as e:
                        st.error(f"Training error: {e}")
        with col_m:
            if m["checkpoint_exists"]:
                st.success("✅ Model checkpoint available")
                size_mb = FLOOD_MODEL_CHECKPOINT.stat().st_size / (1024 * 1024)
                st.caption(f"File size: {size_mb:.1f} MB")
            else:
                st.warning("⚠️ No trained model. Train first.")

        _show_training_records("unet_flood_segmentation")

    # ═══ TAB 3: Damage CNN ═══
    with tab_damage:
        m = models_info[2]
        _render_model_header(m)
        st.markdown(f"""
        **Architecture:** 4-block CNN classifier
        - 4 convolutional blocks (each: Conv2D → BatchNorm → ReLU → MaxPool → Dropout)
        - Channels: 32 → 64 → 128 → 256
        - FC layers: Flatten → 512 → 4 classes
        - Input size: {DAMAGE_IMAGE_SIZE}×{DAMAGE_IMAGE_SIZE}
        - Classes: No Damage, Minor Damage, Major Damage, Destroyed
        """)

        col_t, col_m = st.columns(2)
        with col_t:
            epochs = st.number_input("Training epochs", min_value=1, max_value=100,
                                     value=DAMAGE_EPOCHS, key="damage_epochs")
            if st.button("🎓 Train Damage Model", use_container_width=True):
                with st.spinner(f"Training damage CNN for {epochs} epochs..."):
                    try:
                        from modules.damage_assessment.damage_assessor import DamageAssessor
                        assessor = DamageAssessor()
                        history = assessor.train_model(epochs=int(epochs))
                        st.success("Damage model trained!")
                        if history:
                            st.json({k: (v[-1] if isinstance(v, list) else v) for k, v in history.items()})
                    except Exception as e:
                        st.error(f"Training error: {e}")
        with col_m:
            if m["checkpoint_exists"]:
                st.success("✅ Model checkpoint available")
                size_mb = DAMAGE_MODEL_CHECKPOINT.stat().st_size / (1024 * 1024)
                st.caption(f"File size: {size_mb:.1f} MB")
            else:
                st.warning("⚠️ No trained model. Train first.")

        _show_training_records("cnn_damage_classifier")

    # ═══ TAB 4: Priority Scorer ═══
    with tab_priority:
        m = models_info[3]
        _render_model_header(m)
        st.markdown("""
        This is a **rule-based** scoring engine — no machine learning training required.
        
        It aggregates 9 factors from all system modules and produces a transparent score (0–100):
        
        | Factor | Weight |
        |--------|--------|
        | Flood extent | 25 pts |
        | Population exposure | 20 pts |
        | Rescue reports | 15 pts |
        | Medical reports | 10 pts |
        | Road blockages | 10 pts |
        | Weather severity | 10 pts |
        | Hospital availability | 5 pts |
        | Shelter availability | 5 pts |
        | Infrastructure damage | 5 pts |
        
        Every factor contribution is recorded as evidence for full explainability.
        """)
        st.success("✅ Rule-based engine — always ready, no training needed")

    # ═══ TAB 5: Training records ═══
    with tab_records:
        st.markdown("### 📊 All Model Training Records")
        records = execute_query("SELECT * FROM model_training_records ORDER BY training_date DESC")
        if records:
            for r in records:
                with st.expander(f"🧠 {r.get('model_name', 'Model')} — {r.get('training_date', 'N/A')}"):
                    st.markdown(f"**Type:** {r.get('model_type', 'N/A')}")
                    st.markdown(f"**Dataset:** {r.get('training_dataset', 'N/A')}")
                    st.markdown(f"**Version:** {r.get('model_version', 'N/A')}")
                    st.markdown(f"**File:** `{r.get('model_file_path', 'N/A')}`")
                    try:
                        metrics = json.loads(r.get("evaluation_metrics", "{}"))
                        if metrics:
                            st.markdown("**Evaluation Metrics:**")
                            st.json(metrics)
                    except (json.JSONDecodeError, TypeError):
                        pass
                    try:
                        config = json.loads(r.get("training_config", "{}"))
                        if config:
                            st.markdown("**Training Config:**")
                            st.json(config)
                    except (json.JSONDecodeError, TypeError):
                        pass
                    notes = r.get("notes", "")
                    if notes:
                        st.caption(f"Notes: {notes}")
        else:
            st.info("No training records yet. Train a model to see records here.")


def _render_model_header(m: dict):
    """Display model info card."""
    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"### 🧠 {m['name']}")
        st.markdown(f"**Type:** {m['type']}")
        st.markdown(f"**Framework:** {m['framework']}")
        st.markdown(f"**Purpose:** {m['purpose']}")
        st.markdown(f"**Training Data:** {m['dataset']}")
    with col2:
        if m["checkpoint_exists"]:
            st.success("✅ Ready")
        else:
            st.error("❌ Not trained")
        st.caption(f"Path: `{m['checkpoint_path']}`")


def _show_training_records(model_name: str):
    """Show training records for a specific model."""
    from database.db_manager import execute_query
    records = execute_query(
        "SELECT * FROM model_training_records WHERE model_name=? ORDER BY training_date DESC LIMIT 3",
        (model_name,))
    if records:
        st.markdown("#### 📋 Recent Training Records")
        for r in records:
            try:
                metrics = json.loads(r.get("evaluation_metrics", "{}"))
            except (json.JSONDecodeError, TypeError):
                metrics = {}
            st.caption(f"Trained: {r.get('training_date', 'N/A')} | "
                      f"Version: {r.get('model_version', 'N/A')} | "
                      f"Dataset: {r.get('training_dataset', 'N/A')}")
            if metrics:
                st.json(metrics)

    disclaimer()
