"""
NLP Disaster Intelligence Module - TF-IDF + Logistic Regression classifier.
Classifies disaster reports into categories and identifies emergencies.
"""
import sys
import re
import os
import json
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import (
    NLP_MODEL_PATH, NLP_TFIDF_PATH, NLP_CLASSIFIER_PATH,
    NLP_LABEL_ENCODER_PATH, NLP_MAX_FEATURES, NLP_TEST_SIZE, get_logger
)
from database.db_manager import (
    insert_disaster_report, insert_nlp_prediction, execute_query,
    insert_model_training_record
)

logger = get_logger(__name__)


class DisasterNLPProcessor:
    """NLP processor for disaster report classification."""

    def __init__(self):
        self.vectorizer = None
        self.classifier = None
        self.label_encoder = None
        self.is_trained = False
        self.model_version = "1.0"
        self._try_load_model()

    def _try_load_model(self):
        """Try loading a saved model."""
        try:
            if NLP_TFIDF_PATH.exists() and NLP_CLASSIFIER_PATH.exists():
                self.load_model()
        except Exception as e:
            logger.warning(f"Could not load saved NLP model: {e}")

    # ============================================================
    # TEXT PREPROCESSING
    # ============================================================
    def clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        text = text.lower()
        text = re.sub(r'http\S+|www\.\S+', '', text)  # URLs
        text = re.sub(r'@\w+', '', text)  # mentions
        text = re.sub(r'#(\w+)', r'\1', text)  # hashtags (keep word)
        text = re.sub(r'[^\w\s]', ' ', text)  # special chars
        text = re.sub(r'\d+', ' ', text)  # numbers
        text = re.sub(r'\s+', ' ', text).strip()  # whitespace
        return text

    def preprocess_texts(self, texts: List[str]) -> List[str]:
        """Clean a batch of texts."""
        return [self.clean_text(t) for t in texts]

    # ============================================================
    # TRAINING DATA
    # ============================================================
    def _get_demo_training_data(self) -> Tuple[List[str], List[str]]:
        """Generate realistic labeled disaster training data."""
        data = []
        # Flood reports (25)
        flood = [
            "Massive flooding reported in Haldwani city water level rising rapidly",
            "Several villages submerged due to heavy flooding in Nainital district",
            "Flood waters entered residential areas in Kathgodam town",
            "River Gaula overflowing causing severe flooding in surrounding areas",
            "Flash floods hit multiple villages in Uttarakhand after cloudburst",
            "Water level in Yamuna river crossed danger mark at Delhi",
            "Thousands displaced as flood waters inundate low lying areas of Patna",
            "Brahmaputra river in spate severe flooding in Assam districts",
            "Flood situation worsens in Kerala heavy damage to property",
            "Bihar floods affect millions crops destroyed cattle lost",
            "Gujarat floods residential areas waterlogged in Ahmedabad",
            "Severe flooding in Kolkata streets waterlogged after heavy rains",
            "Mumbai flooded trains cancelled due to waterlogging on tracks",
            "Flood waters receding slowly in affected districts of Odisha",
            "Dam water released causing flooding downstream in Krishna river basin",
            "Water entering houses in low lying areas of Varanasi",
            "Flood alert issued for districts along Godavari river in Andhra",
            "Agricultural lands submerged due to flooding in Punjab",
            "Riverside settlements flooded as water crosses embankments Kosi river",
            "Severe urban flooding reported in Chennai after record rainfall",
            "Warning issued as Ganga water level rises above danger mark Allahabad",
            "Flood situation critical in Silchar Assam thousands stranded",
            "Rural areas flooded in Madhya Pradesh villages cut off",
            "Major flooding in Rajasthan desert areas unusual rainfall patterns",
            "Floodwaters breach embankment in West Bengal affecting several villages",
        ]
        # Earthquake reports (20)
        earthquake = [
            "Strong earthquake felt in Delhi NCR region buildings shaking",
            "Earthquake of magnitude 5.8 hits Uttarakhand epicenter near Chamoli",
            "Tremors felt across north India earthquake centered in Nepal border",
            "Buildings cracked after strong earthquake in Manipur",
            "Earthquake causes panic in Jaipur residents rush outdoors",
            "Moderate earthquake recorded in Andaman and Nicobar Islands",
            "Aftershocks continue following major earthquake in Sikkim",
            "Earthquake damages several structures in Leh Ladakh region",
            "Strong seismic activity detected in northeast India region",
            "Earthquake felt in Mumbai no immediate damage reported",
            "Tremors felt in Lucknow after earthquake centered in UP",
            "Earthquake causes cracks in buildings in Shimla Himachal Pradesh",
            "Seismic alert issued after series of tremors in Gujarat Kutch",
            "Major earthquake damages ancient temple in Uttarakhand hills",
            "Earthquake reported near Bhuj Gujarat residents evacuated",
            "Strong tremor shakes buildings in Guwahati people panicked",
            "Mild earthquake felt in Bangalore no casualties reported",
            "Series of earthquakes hit Jammu Kashmir region in last 24 hours",
            "Earthquake measuring 4.5 on Richter scale hits Arunachal Pradesh",
            "Ground shaking reported in Dehradun earthquake felt widely",
        ]
        # Landslide reports (20)
        landslide = [
            "Major landslide blocks national highway in Uttarakhand near Chamoli",
            "Landslide buries several houses in Wayanad Kerala rescue underway",
            "Road to Badrinath blocked after massive landslide heavy rainfall",
            "Landslide in Himachal Pradesh buries vehicles on Shimla Manali highway",
            "Multiple landslides reported in Sikkim after continuous rainfall",
            "Landslide debris blocks river creating artificial lake danger downstream",
            "Hillside collapses in Munnar Kerala tea plantation area affected",
            "Landslide warning issued for Darjeeling hills West Bengal",
            "Massive landslide in Arunachal Pradesh cuts off remote villages",
            "Landslide on Jammu Srinagar highway traffic disrupted for hours",
            "Rock slide near Manali injures tourists on highway",
            "Landslide in Idukki district Kerala houses damaged families displaced",
            "Road cave in due to landslide near Rishikesh Uttarakhand",
            "Major landslide blocks Teesta river in Sikkim flood risk downstream",
            "Continuous rain triggers multiple landslides in Western Ghats",
            "Landslide damage in Mizoram villages evacuated as precaution",
            "Debris flow from landslide reaches village in Kinnaur Himachal",
            "Landslide blocks drainage channel flooding threat increases",
            "Mountain road collapses after landslide in Meghalaya",
            "Geological survey warns of landslide risk in Nilgiri hills",
        ]
        # Fire reports (15)
        fire = [
            "Massive forest fire raging in Uttarakhand Jim Corbett area",
            "Fire breaks out in residential building Mumbai fire brigade called",
            "Forest fire spreading rapidly in Simlipal national park Odisha",
            "Industrial fire at chemical plant Pune area evacuation ordered",
            "Wildfire threatens villages near Shimla forest department deployed",
            "Fire in market complex Lucknow several shops gutted",
            "Forest fire in Bandipur national park Karnataka smoke visible",
            "Major fire at oil depot Jaipur explosions reported",
            "Fire breaks out in hospital Kolkata patients being evacuated",
            "Stubble burning causing severe air pollution in Delhi NCR region",
            "Warehouse fire in Surat industrial area firefighters battling blaze",
            "Forest fire reaches residential area Nainital evacuation started",
            "Fire in slum area Dharavi Mumbai hundreds of shanties destroyed",
            "Electrical fire causes building collapse in Ahmedabad old city",
            "Fire in temple complex Madurai firefighters on scene controlling blaze",
        ]
        # Cyclone reports (15)
        cyclone = [
            "Cyclone Biparjoy approaching Gujarat coast high alert issued",
            "Severe cyclonic storm expected to make landfall Odisha coast",
            "Cyclone warning for Tamil Nadu and Andhra Pradesh coastal districts",
            "Very severe cyclone Michaung batters Chennai heavy damage reported",
            "Cyclone Tauktae causes massive destruction along Maharashtra coast",
            "Cyclone shelter preparations underway in coastal Odisha districts",
            "Storm surge warning issued as cyclone approaches West Bengal coast",
            "Cyclone Amphan devastates Sundarbans region massive flooding",
            "High winds and heavy rain as cyclone hits Andaman Islands",
            "Fishing boats advised to return to harbor cyclone alert Gujarat",
            "Cyclonic storm causes power outages across coastal Andhra Pradesh",
            "Cyclone season preparations disaster management teams on standby",
            "Severe weather warning cyclone expected to intensify Bay of Bengal",
            "Cyclone damage assessment teams deployed in affected coastal areas",
            "Storm surge floods coastal villages in Krishna district cyclone impact",
        ]
        # Rescue Required (20)
        rescue = [
            "People trapped on rooftop need immediate rescue Haldwani flooding",
            "Family stranded in flooded village near Nainital need help urgently",
            "Several people stuck on island in middle of river need rescue boats",
            "Children trapped in school building flood water rising fast help needed",
            "Elderly people stranded cannot evacuate on their own need assistance",
            "Rescue teams needed urgently people trapped under landslide debris",
            "Fishermen stranded at sea due to cyclone rescue operation needed",
            "People trapped in building after earthquake immediate rescue required",
            "Villagers stranded on hilltop after flooding cut off from all sides",
            "Truck with passengers stuck in flooded road need immediate help",
            "SOS people trapped in collapsed building earthquake Chamoli",
            "Urgent rescue needed family trapped in house surrounded by flood water",
            "Workers trapped in mine after landslide rescue teams dispatched",
            "People clinging to trees in flooded area need helicopter rescue",
            "Pregnant woman stranded needs immediate evacuation from flood area",
            "Group of tourists trapped after landslide blocks return route",
            "Cattle herders stranded in flooded field need boat rescue Assam",
            "School children trapped as bridge washes away need help now",
            "Residents on rooftops waving for help surrounded by flood waters",
            "Urgent SOS multiple families trapped in Wayanad landslide area",
        ]
        # Medical Emergency (15)
        medical = [
            "Injured people need medical help after building collapse earthquake",
            "Need ambulance urgently several people hurt in landslide area",
            "Medical supplies running out in flood affected areas of Bihar",
            "Snake bites reported in flood water need anti venom medicine",
            "Pregnant woman in labor needs hospital access roads flooded",
            "Outbreak of waterborne diseases in flood relief camps need doctors",
            "Injured people at landslide site need medical evacuation helicopter",
            "Medical emergency old man having heart attack roads blocked flood",
            "Need medical team for injured survivors earthquake site",
            "Diarrhea outbreak in flood relief camp urgent medical attention needed",
            "Burn victims from fire need immediate hospital treatment",
            "Several people injured in cyclone need medical supplies and doctors",
            "Child drowning rescued but needs urgent medical care CPR performed",
            "Contaminated water causing illness in displaced population camp",
            "Medical camp needed in village cut off by floods sick children",
        ]
        # Road Blockage (15)
        road_block = [
            "NH9 completely blocked near Haldwani due to flooding",
            "Major highway blocked landslide debris on Shimla Manali road",
            "Bridge collapsed on river Gaula traffic diverted Haldwani",
            "Road to Kedarnath blocked after landslide heavy equipment needed",
            "Multiple roads flooded in Patna city traffic at standstill",
            "Road cave in near Rishikesh vehicles cannot pass dangerous",
            "Highway blocked due to fallen trees after cyclone coastal road",
            "Flood water on railway tracks train services suspended",
            "Bridge damaged by flood water road closure announced",
            "Road blocked by debris from earthquake damaged building",
            "All routes to village cut off by flooding need boat access only",
            "Road washout near Chamoli alternate route via Joshimath available",
            "Highway submerged vehicles stranded for hours need rescue",
            "Bridge structurally damaged after earthquake road closed indefinitely",
            "Landslide blocks both lanes of mountain road alternative route long",
        ]
        # Infrastructure Damage (15)
        infra = [
            "Several buildings collapsed after strong earthquake in town",
            "Power lines down across district electricity supply disrupted",
            "Dam breach warning issued for downstream areas evacuate immediately",
            "School building damaged by earthquake cannot be used unsafe structure",
            "Hospital building cracked after earthquake patients being shifted",
            "Water supply pipeline damaged flooding in surrounding areas",
            "Communication towers destroyed by cyclone no mobile network",
            "Railway bridge damaged flood water has weakened the structure",
            "Government buildings damaged in earthquake area office collapsed",
            "Electric substation flooded power supply cut to entire district",
            "Sewage system overflowed contaminating drinking water supply",
            "Retaining wall collapsed due to heavy rain threatening buildings",
            "Airport runway flooded flight operations suspended",
            "Market complex roof collapsed after heavy snowfall several injured",
            "Factory chimney collapsed due to earthquake workers injured",
        ]
        # Normal/Irrelevant (20)
        normal = [
            "Beautiful weather today enjoying the sunshine in Mumbai",
            "Good morning everyone have a wonderful day ahead",
            "Traffic is flowing smoothly on the highway today",
            "New restaurant opened in Connaught Place Delhi great food",
            "Cricket match between India and Australia at Wankhede Stadium",
            "Stock market showing positive trends today BSE up",
            "Weather is pleasant in Bangalore perfect for outdoor activities",
            "Annual school day celebrations held at DPS school Noida",
            "New metro line inaugurated connecting airport to city center",
            "Festival celebrations going on peacefully in the city",
            "Temperature is comfortable today in Pune around 25 degrees",
            "Local elections held peacefully high voter turnout reported",
            "New bridge construction project inaugurated by chief minister",
            "Tourism season begins in Rajasthan hotels fully booked",
            "Sports event concluded successfully medals distributed",
            "Light rain expected this weekend says weather forecast",
            "Republic Day parade rehearsal underway at Rajpath Delhi",
            "Market prices stable vegetable prices show slight decline",
            "University exam results declared students celebrate success",
            "Road repair work completed ahead of schedule in Hyderabad",
        ]

        all_texts = (flood + earthquake + landslide + fire + cyclone +
                     rescue + medical + road_block + infra + normal)
        all_labels = (
            ["Flood"] * len(flood) + ["Earthquake"] * len(earthquake) +
            ["Landslide"] * len(landslide) + ["Fire"] * len(fire) +
            ["Cyclone"] * len(cyclone) + ["Rescue Required"] * len(rescue) +
            ["Medical Emergency"] * len(medical) + ["Road Blockage"] * len(road_block) +
            ["Infrastructure Damage"] * len(infra) + ["Normal"] * len(normal)
        )
        return all_texts, all_labels

    # ============================================================
    # TRAINING
    # ============================================================
    def prepare_training_data(self, csv_path: str = None) -> Tuple:
        """Prepare training data from CSV or built-in demo data."""
        from sklearn.model_selection import train_test_split
        from sklearn.preprocessing import LabelEncoder

        if csv_path and os.path.exists(csv_path):
            import pandas as pd
            df = pd.read_csv(csv_path)
            text_col = next((c for c in ['text', 'tweet', 'message', 'content'] if c in df.columns), df.columns[0])
            label_col = next((c for c in ['label', 'category', 'class', 'type'] if c in df.columns), df.columns[1])
            texts = df[text_col].astype(str).tolist()
            labels = df[label_col].astype(str).tolist()
        else:
            texts, labels = self._get_demo_training_data()
            logger.info(f"Using built-in demo training data: {len(texts)} samples")

        cleaned = self.preprocess_texts(texts)
        self.label_encoder = LabelEncoder()
        encoded_labels = self.label_encoder.fit_transform(labels)

        X_train, X_test, y_train, y_test = train_test_split(
            cleaned, encoded_labels, test_size=NLP_TEST_SIZE, random_state=42, stratify=encoded_labels
        )
        return X_train, X_test, y_train, y_test

    def train_model(self, X_train: list, y_train: np.ndarray) -> dict:
        """Train TF-IDF + Logistic Regression pipeline."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        logger.info("Training NLP model...")
        self.vectorizer = TfidfVectorizer(max_features=NLP_MAX_FEATURES, ngram_range=(1, 2),
                                          min_df=1, max_df=0.95)
        X_tfidf = self.vectorizer.fit_transform(X_train)

        self.classifier = LogisticRegression(max_iter=1000, multi_class='multinomial',
                                             solver='lbfgs', C=1.0, random_state=42)
        self.classifier.fit(X_tfidf, y_train)
        self.is_trained = True

        train_acc = self.classifier.score(X_tfidf, y_train)
        logger.info(f"Training accuracy: {train_acc:.4f}")
        return {"training_accuracy": train_acc, "n_features": X_tfidf.shape[1],
                "n_samples": X_tfidf.shape[0]}

    def evaluate_model(self, X_test: list, y_test: np.ndarray) -> Dict[str, Any]:
        """Evaluate model on test data."""
        from sklearn.metrics import classification_report, confusion_matrix, accuracy_score

        if not self.is_trained:
            return {"error": "Model not trained"}

        X_tfidf = self.vectorizer.transform(X_test)
        y_pred = self.classifier.predict(X_tfidf)

        accuracy = accuracy_score(y_test, y_pred)
        report = classification_report(y_test, y_pred, target_names=self.label_encoder.classes_,
                                       output_dict=True, zero_division=0)
        cm = confusion_matrix(y_test, y_pred).tolist()

        results = {
            "accuracy": accuracy,
            "classification_report": report,
            "confusion_matrix": cm,
            "class_names": self.label_encoder.classes_.tolist(),
        }
        logger.info(f"Test accuracy: {accuracy:.4f}")
        return results

    def save_model(self):
        """Save trained model to disk."""
        import joblib
        NLP_MODEL_PATH.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.vectorizer, NLP_TFIDF_PATH)
        joblib.dump(self.classifier, NLP_CLASSIFIER_PATH)
        joblib.dump(self.label_encoder, NLP_LABEL_ENCODER_PATH)
        logger.info(f"NLP model saved to {NLP_MODEL_PATH}")

    def load_model(self):
        """Load model from disk."""
        import joblib
        self.vectorizer = joblib.load(NLP_TFIDF_PATH)
        self.classifier = joblib.load(NLP_CLASSIFIER_PATH)
        self.label_encoder = joblib.load(NLP_LABEL_ENCODER_PATH)
        self.is_trained = True
        logger.info("NLP model loaded successfully")

    def full_training_pipeline(self, csv_path: str = None) -> Dict[str, Any]:
        """Run complete training pipeline."""
        X_train, X_test, y_train, y_test = self.prepare_training_data(csv_path)
        train_results = self.train_model(X_train, y_train)
        eval_results = self.evaluate_model(X_test, y_test)
        self.save_model()

        # Save training record
        insert_model_training_record({
            "model_name": "disaster_nlp_classifier",
            "model_type": "TF-IDF + Logistic Regression",
            "training_dataset": csv_path or "Built-in Demo Data (180 samples)",
            "dataset_version": "1.0",
            "training_config": {"max_features": NLP_MAX_FEATURES, "ngram_range": [1, 2],
                                "classifier": "LogisticRegression", "test_size": NLP_TEST_SIZE},
            "evaluation_metrics": eval_results,
            "model_file_path": str(NLP_MODEL_PATH),
            "model_version": self.model_version,
            "preprocessing_requirements": "Text cleaning: lowercase, remove URLs/mentions/special chars",
        })
        return {**train_results, **eval_results}

    # ============================================================
    # INFERENCE
    # ============================================================
    def predict(self, text: str) -> Dict[str, Any]:
        """Predict disaster category for a single text."""
        if not self.is_trained:
            return {"error": "Model not trained. Call full_training_pipeline() first."}

        cleaned = self.clean_text(text)
        X = self.vectorizer.transform([cleaned])
        proba = self.classifier.predict_proba(X)[0]
        pred_idx = np.argmax(proba)
        predicted = self.label_encoder.classes_[pred_idx]
        confidence = float(proba[pred_idx])

        all_probs = {self.label_encoder.classes_[i]: float(proba[i]) for i in range(len(proba))}

        emergency = self.classify_emergency(text, predicted)

        return {
            "predicted_category": predicted,
            "confidence_score": round(confidence, 4),
            "emergency_category": emergency,
            "all_probabilities": all_probs,
            "cleaned_text": cleaned,
        }

    def predict_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        """Predict categories for multiple texts."""
        return [self.predict(t) for t in texts]

    def classify_emergency(self, text: str, predicted_category: str) -> str:
        """Classify emergency type based on prediction and keywords."""
        text_lower = text.lower()
        rescue_keywords = ["trapped", "stranded", "stuck", "rescue", "save", "sos",
                           "help needed", "help us", "marooned", "surrounded"]
        medical_keywords = ["injured", "medical", "hospital", "ambulance", "doctor",
                            "medicine", "hurt", "wound", "disease", "illness", "health"]
        road_keywords = ["road blocked", "highway blocked", "bridge collapse", "road closed",
                         "road washout", "route blocked", "traffic", "road damage"]

        if predicted_category == "Rescue Required" or any(k in text_lower for k in rescue_keywords):
            return "Rescue Required"
        if predicted_category == "Medical Emergency" or any(k in text_lower for k in medical_keywords):
            return "Medical Emergency"
        if predicted_category == "Road Blockage" or any(k in text_lower for k in road_keywords):
            return "Road Blockage"
        if predicted_category == "Infrastructure Damage":
            return "Infrastructure Damage"
        if predicted_category in ("Flood", "Earthquake", "Landslide", "Cyclone", "Fire"):
            if any(k in text_lower for k in rescue_keywords):
                return "Rescue Required"
            return "Shelter Needed"
        return "Normal"

    # ============================================================
    # DATABASE INTEGRATION
    # ============================================================
    def process_report(self, text: str, event_id: str,
                       source: str = "Manual Entry", author: str = "") -> Dict[str, Any]:
        """Process a report: save to DB, classify, return results."""
        # Insert report
        report_id = insert_disaster_report({
            "event_id": event_id,
            "source_type": source,
            "source_name": source,
            "original_text": text,
            "cleaned_text": self.clean_text(text),
            "report_timestamp": datetime.now().isoformat(),
            "author": author,
            "data_verification_status": "Unverified Public Report",
        })

        # Classify
        prediction = self.predict(text)
        if "error" not in prediction:
            insert_nlp_prediction({
                "report_id": report_id,
                "event_id": event_id,
                "predicted_category": prediction["predicted_category"],
                "emergency_category": prediction["emergency_category"],
                "confidence_score": prediction["confidence_score"],
                "model_name": "tfidf_logistic_regression",
                "model_version": self.model_version,
            })

        return {
            "report_id": report_id,
            "event_id": event_id,
            "original_text": text,
            **prediction,
        }

    def process_csv_reports(self, csv_path: str, event_id: str,
                            text_column: str = "text") -> Dict[str, Any]:
        """Process all reports from a CSV file."""
        import csv as csv_mod
        results = []
        with open(csv_path, 'r', encoding='utf-8', errors='replace') as f:
            reader = csv_mod.DictReader(f)
            for row in reader:
                text = row.get(text_column, "")
                if text.strip():
                    result = self.process_report(text, event_id, "CSV Import")
                    results.append(result)

        categories = {}
        emergencies = {}
        for r in results:
            cat = r.get("predicted_category", "Unknown")
            emg = r.get("emergency_category", "Unknown")
            categories[cat] = categories.get(cat, 0) + 1
            emergencies[emg] = emergencies.get(emg, 0) + 1

        return {
            "total_processed": len(results),
            "categories": categories,
            "emergencies": emergencies,
            "results": results,
        }

    def get_training_info(self) -> Dict[str, Any]:
        """Get model training information."""
        records = execute_query(
            "SELECT * FROM model_training_records WHERE model_name='disaster_nlp_classifier' ORDER BY training_date DESC LIMIT 1"
        )
        if records:
            record = records[0]
            return {
                "model_name": record["model_name"],
                "model_type": record["model_type"],
                "training_dataset": record["training_dataset"],
                "training_date": record["training_date"],
                "evaluation_metrics": json.loads(record["evaluation_metrics"]) if record["evaluation_metrics"] else {},
                "model_version": record["model_version"],
                "is_trained": self.is_trained,
            }
        return {"is_trained": self.is_trained, "model_name": "disaster_nlp_classifier"}
