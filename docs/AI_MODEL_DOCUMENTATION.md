# AI Model Documentation

Detailed documentation of all AI/ML models in the system.

---

## 1. NLP Disaster Report Classifier

### Architecture
- **Type**: TF-IDF + Logistic Regression (multi-class)
- **Framework**: scikit-learn
- **Vectorizer**: TF-IDF with max 10,000 features
- **Classifier**: Logistic Regression with multi-class support

### Dataset
- **Training Data**: 180+ built-in demonstration samples
- **Categories** (10 classes):
  1. Flood
  2. Earthquake
  3. Cyclone
  4. Landslide
  5. Fire
  6. Infrastructure Damage
  7. Rescue Request
  8. Medical Emergency
  9. Relief and Supplies
  10. General Information
- **Emergency Classification**: Maps predictions to emergency categories (Rescue Required, Medical Emergency, Road Blockage, etc.)

### Preprocessing
1. Convert to lowercase
2. Remove URLs, mentions, hashtags, emojis
3. Remove special characters and extra whitespace
4. Remove stopwords

### Training Procedure
1. Load built-in demo samples (or user-provided CSV)
2. Clean text with preprocessing pipeline
3. Split 80/20 train/test
4. Fit TF-IDF vectorizer on training text
5. Train Logistic Regression classifier
6. Evaluate on test set
7. Save model artifacts (vectorizer, classifier, label encoder) to `ai_models/nlp/`

### Evaluation Metrics
- Accuracy, Precision, Recall, F1-Score (per class)
- Classification report and confusion matrix
- Typical demo data accuracy: ~70-85% (varies with random split)

### Inference
- Input: Raw text string
- Output: `{predicted_category, emergency_category, confidence_score, all_probabilities}`
- Model loaded from saved checkpoint (not retrained each time)

### Limitations
- Trained on **synthetic demonstration data** — not representative of real disasters
- English language only
- No context understanding (bag-of-words approach)
- **Production improvement**: Train on CrisisNLP or HumAID datasets with 10,000+ real disaster tweets

### File Paths
- Vectorizer: `ai_models/nlp/tfidf_vectorizer.pkl`
- Classifier: `ai_models/nlp/classifier.pkl`
- Label Encoder: `ai_models/nlp/label_encoder.pkl`

---

## 2. Flood Detection U-Net

### Architecture
- **Type**: U-Net (Encoder-Decoder with skip connections)
- **Framework**: PyTorch
- **Structure**:
  - Encoder: 4 blocks (64 → 128 → 256 → 512 channels)
  - Bottleneck: 1024 channels
  - Decoder: 4 blocks (512 → 256 → 128 → 64 channels) with skip connections
  - Output: 1 channel (binary flood mask) with sigmoid activation
- **Input**: 1-channel grayscale image, 256×256 pixels
- **Output**: Binary flood probability mask, 256×256

### Dataset
- **Training Data**: Synthetically generated SAR-like data
- **Generation**: Random noise with circular/elliptical flood patterns
- **Size**: Generated dynamically during training (default: 200 samples)
- **Split**: 80/20 train/validation

### Training Procedure
1. Generate synthetic SAR dataset
2. Apply data augmentation (random flips)
3. Train with BCEWithLogitsLoss
4. Adam optimizer, learning rate 1e-4
5. Track IoU and Dice metrics per epoch
6. Save best model checkpoint

### Evaluation Metrics
- Binary Cross-Entropy Loss
- IoU (Intersection over Union)
- Dice Coefficient
- Training history chart available in Model Center

### Inference
1. Load image → resize to 256×256
2. Normalize to [0, 1]
3. Forward pass through U-Net
4. Apply sigmoid → threshold at 0.5
5. Generate flood mask and overlay visualization
6. Calculate flood statistics (percentage, area)

### Limitations
- Trained on **synthetic data** — not real SAR imagery
- Cannot distinguish flood water from other water bodies
- No multi-band support (single channel only)
- **Production improvement**: Train on Sen1Floods11 dataset with real Sentinel-1 SAR flood imagery

### File Path
- Checkpoint: `ai_models/flood_detection/unet_flood_model.pth`

---

## 3. Damage Assessment CNN

### Architecture
- **Type**: 4-block CNN Classifier
- **Framework**: PyTorch
- **Structure**:
  - 4 convolutional blocks (each: Conv2D → BatchNorm → ReLU → MaxPool → Dropout)
  - Channel progression: 32 → 64 → 128 → 256
  - FC layers: Flatten → 512 → 4 classes
- **Input**: 3-channel RGB image, 128×128 pixels
- **Output**: 4-class probability distribution

### Dataset
- **Training Data**: Synthetically generated images
- **Classes** (4 levels):
  1. No Damage
  2. Minor Damage
  3. Major Damage
  4. Destroyed
- **Generation**: Random colors/patterns with class-specific visual cues

### Training Procedure
1. Generate synthetic damage dataset
2. Apply data augmentation
3. Train with CrossEntropyLoss
4. Adam optimizer
5. Track accuracy and loss per epoch
6. Save model checkpoint

### Evaluation Metrics
- Cross-Entropy Loss
- Accuracy per class
- Overall accuracy

### Inference
1. Load image → resize to 128×128
2. Normalize
3. Forward pass through CNN
4. Softmax → get predicted class and confidence

### Limitations
- Trained on **synthetic data** — not real building damage imagery
- Cannot assess structural damage from single image reliably
- No geolocation awareness
- **Production improvement**: Train on xBD (xView Building Damage) dataset with real pre/post satellite imagery

### File Path
- Checkpoint: `ai_models/damage_assessment/damage_model.pth`

---

## 4. Emergency Priority Scorer

### Type
- **Rule-based** transparent scoring (no ML training)

### Scoring Formula (max 100 points)

| Factor | Max Points | Calculation |
|--------|-----------|-------------|
| Flood Extent | 25 | `(flooded_% / 100) × 25` |
| Population Exposure | 20 | `min(exposed / 100,000, 1.0) × 20` |
| Rescue Reports | 15 | `min(rescue_count × 5, 15)` |
| Medical Reports | 10 | `min(medical_count × 3, 10)` |
| Road Blockages | 10 | `min(blockage_count × 3, 10)` |
| Weather Severity | 10 | Based on rainfall/wind thresholds |
| Hospital Availability | 5 | `max(5 − hospital_count, 0)` |
| Shelter Availability | 5 | No shelters → +5 |
| Infrastructure Damage | 5 | Destroyed/Major → +5, Minor → +2 |

### Priority Levels
- **Critical**: Score ≥ 70
- **High**: Score ≥ 50
- **Medium**: Score ≥ 30
- **Low**: Score < 30

### Evidence Tracking
Every factor's contribution is recorded with:
- Factor value
- Evidence text
- Data source reference
- Full explainability of how the score was computed

### Advantages
- Fully transparent and explainable
- No training data needed
- Consistent and reproducible
- Easy to audit and modify weights
