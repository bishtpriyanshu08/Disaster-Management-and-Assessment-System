"""
AI Building Damage Assessment - CNN-based damage classification.
"""
import sys
import json
import numpy as np
from pathlib import Path
from typing import Dict, Any, Tuple, List

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import (
    DAMAGE_MODEL_PATH, DAMAGE_MODEL_CHECKPOINT, DAMAGE_IMAGE_SIZE,
    DAMAGE_BATCH_SIZE, DAMAGE_EPOCHS, DAMAGE_CATEGORIES, get_logger
)
from database.db_manager import execute_insert, execute_query, insert_model_training_record

logger = get_logger(__name__)

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import Dataset, DataLoader
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logger.warning("PyTorch not installed. Damage assessment unavailable.")


if TORCH_AVAILABLE:
    class DamageClassifier(nn.Module):
        """CNN for building damage classification."""
        def __init__(self, num_classes=4):
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(3, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(32, 64, 3, padding=1), nn.BatchNorm2d(64), nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(64, 128, 3, padding=1), nn.BatchNorm2d(128), nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(128, 256, 3, padding=1), nn.BatchNorm2d(256), nn.ReLU(),
                nn.AdaptiveAvgPool2d(1),
            )
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(256, 128), nn.ReLU(), nn.Dropout(0.5),
                nn.Linear(128, num_classes),
            )
        def forward(self, x):
            return self.classifier(self.features(x))

    class DamageDataset(Dataset):
        def __init__(self, images, labels):
            self.images = images
            self.labels = labels
        def __len__(self):
            return len(self.images)
        def __getitem__(self, idx):
            return torch.FloatTensor(self.images[idx]), self.labels[idx]


class DamageAssessor:
    """AI-based building damage assessment."""

    def __init__(self):
        self.model = None
        self.device = None
        self.is_loaded = False
        self.model_version = "1.0"
        self.categories = DAMAGE_CATEGORIES  # No Damage, Minor, Major, Destroyed

        if TORCH_AVAILABLE:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self._try_load()

    def _try_load(self):
        try:
            if DAMAGE_MODEL_CHECKPOINT.exists():
                self.load_model()
        except Exception as e:
            logger.warning(f"Could not load damage model: {e}")

    def build_model(self, num_classes: int = 4):
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch not installed")
        self.model = DamageClassifier(num_classes).to(self.device)
        return self.model

    def load_model(self, path: str = None):
        p = Path(path) if path else DAMAGE_MODEL_CHECKPOINT
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch not installed")
        self.model = DamageClassifier(4).to(self.device)
        ckpt = torch.load(str(p), map_location=self.device, weights_only=False)
        if isinstance(ckpt, dict) and "model_state_dict" in ckpt:
            self.model.load_state_dict(ckpt["model_state_dict"])
        else:
            self.model.load_state_dict(ckpt)
        self.model.eval()
        self.is_loaded = True

    def save_model(self, path: str = None):
        p = Path(path) if path else DAMAGE_MODEL_CHECKPOINT
        p.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"model_state_dict": self.model.state_dict(),
                     "version": self.model_version}, str(p))

    def prepare_demo_dataset(self, n_samples: int = 200) -> Tuple:
        """Create synthetic damage classification dataset."""
        np.random.seed(42)
        images, labels = [], []
        s = DAMAGE_IMAGE_SIZE
        per_class = n_samples // 4

        for cls_idx in range(4):
            for _ in range(per_class):
                img = np.random.randn(3, s, s).astype(np.float32) * 0.2
                # Different patterns per damage level
                if cls_idx == 0:  # No damage - smooth
                    img += 0.6
                elif cls_idx == 1:  # Minor - slight texture
                    img += 0.5
                    noise_region = np.random.randint(0, s, (2,))
                    img[:, noise_region[0]:min(noise_region[0]+20, s),
                        noise_region[1]:min(noise_region[1]+20, s)] -= 0.3
                elif cls_idx == 2:  # Major - more disruption
                    img += 0.4
                    for _ in range(3):
                        r = np.random.randint(0, s, 2)
                        sz = np.random.randint(10, 30)
                        img[:, r[0]:min(r[0]+sz, s), r[1]:min(r[1]+sz, s)] -= 0.5
                else:  # Destroyed - high disruption
                    img += 0.3
                    img += np.random.randn(3, s, s).astype(np.float32) * 0.3
                    for _ in range(5):
                        r = np.random.randint(0, s, 2)
                        sz = np.random.randint(15, 40)
                        img[:, r[0]:min(r[0]+sz, s), r[1]:min(r[1]+sz, s)] = np.random.randn(3, min(sz, s-r[0]), min(sz, s-r[1])) * 0.5

                img = np.clip(img, 0, 1)
                images.append(img)
                labels.append(cls_idx)

        split = int(0.8 * len(images))
        perm = np.random.permutation(len(images))
        images = [images[i] for i in perm]
        labels = [labels[i] for i in perm]

        train_ds = DamageDataset(images[:split], labels[:split])
        val_ds = DamageDataset(images[split:], labels[split:])
        return (DataLoader(train_ds, batch_size=DAMAGE_BATCH_SIZE, shuffle=True),
                DataLoader(val_ds, batch_size=DAMAGE_BATCH_SIZE))

    def train(self, train_loader, val_loader, epochs: int = None) -> List[Dict]:
        if self.model is None:
            self.build_model()
        epochs = epochs or DAMAGE_EPOCHS
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(self.model.parameters(), lr=1e-3)
        history = []
        for epoch in range(epochs):
            self.model.train()
            total_loss, correct, total = 0, 0, 0
            for imgs, lbls in train_loader:
                imgs = imgs.to(self.device)
                lbls = torch.LongTensor(lbls).to(self.device)
                optimizer.zero_grad()
                out = self.model(imgs)
                loss = criterion(out, lbls)
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
                correct += (out.argmax(1) == lbls).sum().item()
                total += lbls.size(0)
            # Val
            self.model.eval()
            val_correct, val_total = 0, 0
            with torch.no_grad():
                for imgs, lbls in val_loader:
                    imgs = imgs.to(self.device)
                    lbls = torch.LongTensor(lbls).to(self.device)
                    out = self.model(imgs)
                    val_correct += (out.argmax(1) == lbls).sum().item()
                    val_total += lbls.size(0)
            history.append({"epoch": epoch+1, "train_acc": round(correct/max(total,1), 4),
                           "val_acc": round(val_correct/max(val_total,1), 4),
                           "loss": round(total_loss/max(total,1), 4)})
            if (epoch+1) % 5 == 0:
                logger.info(f"Damage Epoch {epoch+1}: acc={correct/max(total,1):.3f} val={val_correct/max(val_total,1):.3f}")
        self.is_loaded = True
        return history

    def train_on_demo_data(self, epochs: int = 10) -> Dict[str, Any]:
        logger.info("Training damage model on demo data...")
        train_loader, val_loader = self.prepare_demo_dataset()
        history = self.train(train_loader, val_loader, epochs=epochs)
        self.save_model()
        insert_model_training_record({
            "model_name": "damage_classifier",
            "model_type": "CNN (PyTorch)",
            "training_dataset": "Synthetic Demo Data (200 samples)",
            "dataset_version": "demo_1.0",
            "training_config": {"epochs": epochs, "image_size": DAMAGE_IMAGE_SIZE, "classes": 4},
            "evaluation_metrics": history[-1] if history else {},
            "model_file_path": str(DAMAGE_MODEL_CHECKPOINT),
            "model_version": self.model_version,
            "notes": "Demo model. For production, train on xBD dataset.",
        })
        return {"history": history}

    def predict(self, image_array: np.ndarray) -> Dict[str, Any]:
        if not TORCH_AVAILABLE or self.model is None or not self.is_loaded:
            return {"error": "Model not loaded"}
        import cv2
        self.model.eval()
        if image_array.ndim == 2:
            image_array = np.stack([image_array]*3, axis=0)
        elif image_array.ndim == 3 and image_array.shape[2] == 3:
            image_array = image_array.transpose(2, 0, 1)
        if image_array.shape[0] > 3:
            image_array = image_array[:3]
        elif image_array.shape[0] < 3:
            image_array = np.concatenate([image_array]*3, axis=0)[:3]

        resized = np.zeros((3, DAMAGE_IMAGE_SIZE, DAMAGE_IMAGE_SIZE), dtype=np.float32)
        for i in range(3):
            resized[i] = cv2.resize(image_array[i].astype(np.float32), (DAMAGE_IMAGE_SIZE, DAMAGE_IMAGE_SIZE))
        vmin, vmax = resized.min(), resized.max()
        if vmax - vmin > 0:
            resized = (resized - vmin) / (vmax - vmin)

        tensor = torch.FloatTensor(resized).unsqueeze(0).to(self.device)
        with torch.no_grad():
            out = self.model(tensor)
            probs = torch.softmax(out, dim=1)[0].cpu().numpy()
            pred_idx = int(np.argmax(probs))

        return {
            "damage_category": self.categories[pred_idx],
            "confidence_score": round(float(probs[pred_idx]), 4),
            "all_probabilities": {self.categories[i]: round(float(probs[i]), 4) for i in range(len(self.categories))},
            "model_version": self.model_version,
            "verification_status": "AI Generated Prediction",
            "limitations": "This prediction requires field verification. Low-resolution satellite imagery cannot reliably determine structural damage.",
        }

    def predict_from_file(self, file_path: str) -> Dict[str, Any]:
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        try:
            data = processor.load_image(file_path)
            return self.predict(data["image_array"])
        except Exception as e:
            return {"error": str(e)}

    def save_assessment(self, event_id: str, result: Dict, location: str = "",
                        lat: float = None, lon: float = None) -> int:
        return execute_insert(
            """INSERT INTO damage_assessment_results 
               (event_id, location_name, latitude, longitude, damage_category,
                confidence_score, model_name, model_version, limitations, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, location, lat, lon, result.get("damage_category", "Unknown"),
             result.get("confidence_score", 0), "damage_classifier", self.model_version,
             result.get("limitations", ""), "AI Generated Prediction")
        )

    def get_assessment_summary(self, event_id: str) -> Dict[str, Any]:
        results = execute_query(
            "SELECT * FROM damage_assessment_results WHERE event_id=?", (event_id,))
        summary = {"total": len(results), "by_category": {}}
        for r in results:
            cat = r["damage_category"]
            summary["by_category"][cat] = summary["by_category"].get(cat, 0) + 1
        return summary

    def get_training_record(self) -> Dict:
        records = execute_query(
            "SELECT * FROM model_training_records WHERE model_name='damage_classifier' ORDER BY training_date DESC LIMIT 1")
        if records:
            r = records[0]
            return {"model_name": r["model_name"], "model_type": r["model_type"],
                    "training_dataset": r["training_dataset"], "training_date": r["training_date"],
                    "evaluation_metrics": json.loads(r["evaluation_metrics"]) if r["evaluation_metrics"] else {},
                    "is_loaded": self.is_loaded}
        return {"is_loaded": self.is_loaded}
