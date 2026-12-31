"""
U-Net Flood Detection Model - Deep learning segmentation for SAR satellite imagery.
Includes model architecture, training pipeline, and inference.
"""
import sys
import os
import json
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import (
    FLOOD_MODEL_PATH, FLOOD_MODEL_CHECKPOINT, FLOOD_IMAGE_SIZE,
    FLOOD_BATCH_SIZE, FLOOD_EPOCHS, FLOOD_LEARNING_RATE, get_logger
)

OPTICAL_FLOOD_CLASSIFIER = FLOOD_MODEL_PATH / "optical_flood_classifier.pkl"
from database.db_manager import (
    execute_query, execute_insert, insert_model_training_record
)

logger = get_logger(__name__)

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.utils.data import Dataset, DataLoader
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logger.warning("PyTorch not installed. Flood detection model unavailable.")


# ============================================================
# U-NET ARCHITECTURE
# ============================================================
if TORCH_AVAILABLE:
    class DoubleConv(nn.Module):
        """Double convolution block: Conv->BN->ReLU->Conv->BN->ReLU"""
        def __init__(self, in_channels, out_channels):
            super().__init__()
            self.conv = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, 3, padding=1, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_channels, out_channels, 3, padding=1, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(inplace=True),
            )
        def forward(self, x):
            return self.conv(x)

    class UNet(nn.Module):
        """U-Net for flood segmentation."""
        def __init__(self, in_channels=2, out_channels=2):
            super().__init__()
            # Encoder
            self.enc1 = DoubleConv(in_channels, 64)
            self.enc2 = DoubleConv(64, 128)
            self.enc3 = DoubleConv(128, 256)
            self.enc4 = DoubleConv(256, 512)
            # Bottleneck
            self.bottleneck = DoubleConv(512, 1024)
            # Decoder
            self.up4 = nn.ConvTranspose2d(1024, 512, 2, stride=2)
            self.dec4 = DoubleConv(1024, 512)
            self.up3 = nn.ConvTranspose2d(512, 256, 2, stride=2)
            self.dec3 = DoubleConv(512, 256)
            self.up2 = nn.ConvTranspose2d(256, 128, 2, stride=2)
            self.dec2 = DoubleConv(256, 128)
            self.up1 = nn.ConvTranspose2d(128, 64, 2, stride=2)
            self.dec1 = DoubleConv(128, 64)
            # Output
            self.final = nn.Conv2d(64, out_channels, 1)
            self.pool = nn.MaxPool2d(2)

        def forward(self, x):
            # Encoder
            e1 = self.enc1(x)
            e2 = self.enc2(self.pool(e1))
            e3 = self.enc3(self.pool(e2))
            e4 = self.enc4(self.pool(e3))
            # Bottleneck
            b = self.bottleneck(self.pool(e4))
            # Decoder with skip connections
            d4 = self.dec4(torch.cat([self.up4(b), e4], dim=1))
            d3 = self.dec3(torch.cat([self.up3(d4), e3], dim=1))
            d2 = self.dec2(torch.cat([self.up2(d3), e2], dim=1))
            d1 = self.dec1(torch.cat([self.up1(d2), e1], dim=1))
            return self.final(d1)

    class FloodDataset(Dataset):
        """Dataset for flood segmentation training."""
        def __init__(self, images, masks):
            self.images = images  # list of (C, H, W) arrays
            self.masks = masks    # list of (H, W) arrays

        def __len__(self):
            return len(self.images)

        def __getitem__(self, idx):
            image = torch.FloatTensor(self.images[idx])
            mask = torch.LongTensor(self.masks[idx])
            return image, mask


class FloodDetector:
    """Flood detection using U-Net on satellite imagery."""

    def __init__(self):
        self.model = None
        self.device = None
        self.is_loaded = False
        self.model_version = "1.0"
        self.training_history = []
        self.optical_classifier = None

        if TORCH_AVAILABLE:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self._try_load_model()

    def _try_load_model(self):
        """Try to load a saved model."""
        try:
            if FLOOD_MODEL_CHECKPOINT.exists():
                self.load_model()
        except Exception as e:
            logger.warning(f"Could not load flood model: {e}")

    def build_model(self, in_channels: int = 2, num_classes: int = 2) -> 'UNet':
        """Build U-Net model."""
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch not installed")
        self.model = UNet(in_channels=in_channels, out_channels=num_classes).to(self.device)
        logger.info(f"Built U-Net: {sum(p.numel() for p in self.model.parameters())} parameters")
        return self.model

    def load_model(self, checkpoint_path: str = None):
        """Load model from checkpoint."""
        path = Path(checkpoint_path) if checkpoint_path else FLOOD_MODEL_CHECKPOINT
        if not path.exists():
            raise FileNotFoundError(f"Checkpoint not found: {path}")
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch not installed")
        self.model = UNet(in_channels=2, out_channels=2).to(self.device)
        checkpoint = torch.load(str(path), map_location=self.device, weights_only=False)
        if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
            self.model.load_state_dict(checkpoint["model_state_dict"])
            self.model_version = checkpoint.get("version", "1.0")
        else:
            self.model.load_state_dict(checkpoint)
        self.model.eval()
        self.is_loaded = True
        logger.info(f"Flood model loaded from {path}")

    def save_model(self, checkpoint_path: str = None):
        """Save model checkpoint."""
        path = Path(checkpoint_path) if checkpoint_path else FLOOD_MODEL_CHECKPOINT
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save({
            "model_state_dict": self.model.state_dict(),
            "version": self.model_version,
            "training_history": self.training_history,
        }, str(path))
        logger.info(f"Flood model saved to {path}")

    # ============================================================
    # TRAINING DATA
    # ============================================================
    def prepare_demo_dataset(self, n_samples: int = 100, img_size: int = 256) -> Tuple:
        """Create synthetic flood training dataset simulating SAR imagery."""
        np.random.seed(42)
        images = []
        masks = []

        for i in range(n_samples):
            # Simulate 2-band SAR image (VV, VH)
            vv = np.random.randn(img_size, img_size).astype(np.float32) * 0.3 + 0.5
            vh = np.random.randn(img_size, img_size).astype(np.float32) * 0.3 + 0.4

            # Create flood mask (random shapes)
            mask = np.zeros((img_size, img_size), dtype=np.int64)
            if i < n_samples * 0.7:  # 70% have flood
                # Random rectangular/elliptical flood regions
                n_regions = np.random.randint(1, 4)
                for _ in range(n_regions):
                    cx, cy = np.random.randint(30, img_size - 30, 2)
                    rx, ry = np.random.randint(15, 60, 2)
                    y_grid, x_grid = np.ogrid[:img_size, :img_size]
                    region = ((x_grid - cx) ** 2 / (rx ** 2 + 1e-8) + (y_grid - cy) ** 2 / (ry ** 2 + 1e-8)) < 1
                    mask[region] = 1

                # Water appears dark in SAR (low backscatter)
                vv[mask == 1] = vv[mask == 1] * 0.2 - 0.3
                vh[mask == 1] = vh[mask == 1] * 0.15 - 0.35
            # Add noise
            vv += np.random.randn(img_size, img_size).astype(np.float32) * 0.05
            vh += np.random.randn(img_size, img_size).astype(np.float32) * 0.05

            image = np.stack([vv, vh], axis=0)
            images.append(image)
            masks.append(mask)

        # Train/val split
        split = int(0.8 * n_samples)
        train_images, val_images = images[:split], images[split:]
        train_masks, val_masks = masks[:split], masks[split:]

        train_ds = FloodDataset(train_images, train_masks)
        val_ds = FloodDataset(val_images, val_masks)

        train_loader = DataLoader(train_ds, batch_size=FLOOD_BATCH_SIZE, shuffle=True)
        val_loader = DataLoader(val_ds, batch_size=FLOOD_BATCH_SIZE, shuffle=False)

        logger.info(f"Created demo dataset: {len(train_ds)} train, {len(val_ds)} val")
        return train_loader, val_loader

    # ============================================================
    # TRAINING
    # ============================================================
    def train(self, train_loader, val_loader, epochs: int = None,
              lr: float = None) -> List[Dict]:
        """Train the U-Net model."""
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch not installed")
        if self.model is None:
            self.build_model()

        epochs = epochs or FLOOD_EPOCHS
        lr = lr or FLOOD_LEARNING_RATE

        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(self.model.parameters(), lr=lr)

        history = []
        self.model.train()

        for epoch in range(epochs):
            total_loss = 0
            total_iou = 0
            n_batches = 0

            for images, masks in train_loader:
                images = images.to(self.device)
                masks = masks.to(self.device)

                optimizer.zero_grad()
                outputs = self.model(images)
                loss = criterion(outputs, masks)
                loss.backward()
                optimizer.step()

                # Calculate IoU
                preds = torch.argmax(outputs, dim=1)
                iou = self.compute_iou(preds, masks)
                total_loss += loss.item()
                total_iou += iou
                n_batches += 1

            avg_loss = total_loss / max(n_batches, 1)
            avg_iou = total_iou / max(n_batches, 1)

            # Validation
            val_metrics = self.validate(val_loader)

            epoch_data = {
                "epoch": epoch + 1,
                "train_loss": round(avg_loss, 4),
                "train_iou": round(avg_iou, 4),
                "val_loss": round(val_metrics["loss"], 4),
                "val_iou": round(val_metrics["iou"], 4),
                "val_dice": round(val_metrics["dice"], 4),
            }
            history.append(epoch_data)

            if (epoch + 1) % 5 == 0 or epoch == 0:
                logger.info(f"Epoch {epoch+1}/{epochs} - Loss: {avg_loss:.4f} - "
                           f"IoU: {avg_iou:.4f} - Val IoU: {val_metrics['iou']:.4f}")

        self.training_history = history
        self.is_loaded = True
        return history

    def validate(self, val_loader) -> Dict[str, float]:
        """Validate the model."""
        if self.model is None:
            return {"loss": 0, "iou": 0, "dice": 0, "precision": 0, "recall": 0, "f1": 0}

        self.model.eval()
        criterion = nn.CrossEntropyLoss()
        total_loss = 0
        total_iou = 0
        total_dice = 0
        total_tp = 0
        total_fp = 0
        total_fn = 0
        n_batches = 0

        with torch.no_grad():
            for images, masks in val_loader:
                images = images.to(self.device)
                masks = masks.to(self.device)

                outputs = self.model(images)
                loss = criterion(outputs, masks)
                preds = torch.argmax(outputs, dim=1)

                total_loss += loss.item()
                total_iou += self.compute_iou(preds, masks)
                total_dice += self.compute_dice(preds, masks)

                tp = ((preds == 1) & (masks == 1)).sum().item()
                fp = ((preds == 1) & (masks == 0)).sum().item()
                fn = ((preds == 0) & (masks == 1)).sum().item()
                total_tp += tp
                total_fp += fp
                total_fn += fn
                n_batches += 1

        self.model.train()

        precision = total_tp / (total_tp + total_fp + 1e-8)
        recall = total_tp / (total_tp + total_fn + 1e-8)
        f1 = 2 * precision * recall / (precision + recall + 1e-8)

        return {
            "loss": total_loss / max(n_batches, 1),
            "iou": total_iou / max(n_batches, 1),
            "dice": total_dice / max(n_batches, 1),
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }

    def train_on_demo_data(self, epochs: int = 10) -> Dict[str, Any]:
        """Full training pipeline on synthetic demo data."""
        logger.info("Starting flood model training on demo data...")
        train_loader, val_loader = self.prepare_demo_dataset(n_samples=100, img_size=FLOOD_IMAGE_SIZE)

        if self.model is None:
            self.build_model()

        history = self.train(train_loader, val_loader, epochs=epochs)
        final_val = self.validate(val_loader)
        self.save_model()

        # Save training record
        insert_model_training_record({
            "model_name": "unet_flood_segmentation",
            "model_type": "U-Net (PyTorch)",
            "training_dataset": "Synthetic SAR Demo Data (100 samples)",
            "dataset_version": "demo_1.0",
            "training_config": {
                "epochs": epochs, "lr": FLOOD_LEARNING_RATE,
                "batch_size": FLOOD_BATCH_SIZE, "image_size": FLOOD_IMAGE_SIZE,
                "in_channels": 2, "out_channels": 2,
            },
            "evaluation_metrics": final_val,
            "model_file_path": str(FLOOD_MODEL_CHECKPOINT),
            "model_version": self.model_version,
            "preprocessing_requirements": "2-band SAR (VV/VH), 256x256, min-max normalized",
            "notes": "Trained on synthetic data for demonstration. For production use, "
                     "train on Sen1Floods11 dataset.",
        })

        return {"history": history, "final_metrics": final_val}

    # ============================================================
    # METRICS
    # ============================================================
    @staticmethod
    def compute_iou(pred, target, class_idx: int = 1) -> float:
        """Compute Intersection over Union."""
        if isinstance(pred, torch.Tensor):
            pred_mask = (pred == class_idx).float()
            target_mask = (target == class_idx).float()
            intersection = (pred_mask * target_mask).sum().item()
            union = pred_mask.sum().item() + target_mask.sum().item() - intersection
        else:
            pred_mask = (pred == class_idx).astype(float)
            target_mask = (target == class_idx).astype(float)
            intersection = (pred_mask * target_mask).sum()
            union = pred_mask.sum() + target_mask.sum() - intersection
        return intersection / (union + 1e-8)

    @staticmethod
    def compute_dice(pred, target, class_idx: int = 1) -> float:
        """Compute Dice coefficient."""
        if isinstance(pred, torch.Tensor):
            pred_mask = (pred == class_idx).float()
            target_mask = (target == class_idx).float()
            intersection = (pred_mask * target_mask).sum().item()
            total = pred_mask.sum().item() + target_mask.sum().item()
        else:
            pred_mask = (pred == class_idx).astype(float)
            target_mask = (target == class_idx).astype(float)
            intersection = (pred_mask * target_mask).sum()
            total = pred_mask.sum() + target_mask.sum()
        return (2 * intersection) / (total + 1e-8)

    # ============================================================
    # INFERENCE & SUITABILITY VALIDATION
    # ============================================================
    def validate_image_suitability(self, file_path: str) -> Dict[str, Any]:
        """
        Validate whether an image file is suitable for satellite flood detection.
        Rejects non-satellite images (rocks, camera photos, indoor scenes, etc.).
        """
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor

        processor = SatelliteProcessor()
        compat = processor.check_compatibility(file_path, model_type="flood_unet")
        sat_check = compat.get("satellite_check", {})

        is_suitable = compat.get("compatible", False) and not compat.get("is_rejected", False)
        rejection_reason = compat.get("rejection_reason") or (
            sat_check.get("rejection_reason") if not sat_check.get("is_valid_satellite", True) else ""
        )
        return {
            "suitable": is_suitable,
            "is_rejected": not is_suitable,
            "rejection_reason": rejection_reason,
            "compatibility": compat,
            "satellite_check": sat_check,
        }

    def estimate_impact(self, flooded_percentage: float, scene_width_km: float = 2.0,
                        population_density: float = 450.0) -> Dict[str, Any]:
        """
        Turn the flooded share of a scene into damage, restriction, and casualty estimates.

        scene_width_km is the real ground width of the image. Without a map scale the
        figure is only as good as that width. Casualties are a planning range, not a count.
        """
        pct = max(0.0, float(flooded_percentage))
        width = max(0.05, float(scene_width_km))
        density = max(1.0, float(population_density))
        scene_area = width * width
        flooded_area = scene_area * (pct / 100.0)
        restricted_area = min(scene_area, flooded_area * 1.75)

        if pct < 2:
            level = "Minimal"
        elif pct < 8:
            level = "Limited"
        elif pct < 20:
            level = "Moderate"
        elif pct < 40:
            level = "Severe"
        else:
            level = "Critical"

        exposed = int(round(flooded_area * density))
        restricted_people = int(round(restricted_area * density))
        return {
            "damage_level": level,
            "flooded_percentage": round(pct, 2),
            "scene_width_km": round(width, 2),
            "flooded_area_sqkm": round(flooded_area, 4),
            "restricted_area_sqkm": round(restricted_area, 4),
            "exposed_population": exposed,
            "people_in_restriction_zone": restricted_people,
            "potential_casualties_low": int(round(exposed * 0.001)),
            "potential_casualties_high": int(round(exposed * 0.015)),
            "population_density_per_sqkm": round(density, 1),
            "basis": (
                "Flooded area is the water share of the scene times the ground width you set. "
                "The restriction zone is 1.75× that footprint (evacuation buffer). "
                "Potential casualties are 0.1% to 1.5% of people inside the water, "
                "using Census-style density. This is a planning estimate, not a confirmed toll."
            ),
        }

    def _rgb_view(self, image_array: np.ndarray) -> Optional[np.ndarray]:
        """Return an RGB uint8 view, or None when the picture is too small."""
        import cv2

        arr = np.asarray(image_array)
        if arr.ndim == 3 and arr.shape[0] <= 4 and arr.shape[0] < arr.shape[1] and arr.shape[0] < arr.shape[2]:
            rgb = arr[:3].transpose(1, 2, 0)
        elif arr.ndim == 3:
            rgb = arr[..., :3]
        else:
            band = arr if arr.ndim == 2 else arr[0]
            rgb = np.stack([band, band, band], axis=-1)
        rgb = rgb.astype(np.float32)
        if float(np.nanmax(rgb)) <= 1.5:
            rgb = rgb * 255.0
        rgb = np.clip(rgb, 0, 255)
        if rgb.shape[0] < 32 or rgb.shape[1] < 32:
            return None
        return cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA)

    def measure_optical_scene(self, image_array: np.ndarray) -> Dict[str, Any]:
        """
        Measure how much of a photo is a water sheet versus rough soil.

        Muddy brown flood water counts as water when it forms one calm sheet.
        A landslide is the same brown colour, but the surface stays rough.
        """
        import cv2

        small = self._rgb_view(image_array)
        empty = {
            "label": "invalid", "water_fraction": 0.0, "soil_fraction": 0.0,
            "large_water_fraction": 0.0, "fire_fraction": 0.0,
            "features": [0.0] * 8, "reason": "Image is too small to classify.",
            "water_mask_small": None, "flood_similarity": 0.0,
        }
        if small is None:
            return empty

        r = small[:, :, 0]
        g = small[:, :, 1]
        b = small[:, :, 2]
        gray = 0.299 * r + 0.587 * g + 0.114 * b
        local_mean = cv2.blur(gray, (9, 9))
        local_sq = cv2.blur(gray * gray, (9, 9))
        local_std = np.sqrt(np.clip(local_sq - local_mean * local_mean, 0, None))
        mx = np.maximum(np.maximum(r, g), b)
        mn = np.minimum(np.minimum(r, g), b)
        saturation = (mx - mn) / (mx + 1e-5)
        vegetation = (g > r + 12) & (g > b + 8)
        # Ripples are allowed. Cracks and rubble are not.
        calm = local_std < 26.0
        rough = local_std > 22.0
        blue_water = calm & (b > 50) & (b > r + 8) & (b + 12 > g) & ~vegetation
        # Brown or grey flood water: a broad calm sheet, including muddy water.
        muddy_water = (
            calm & ~vegetation
            & (gray > 35) & (gray < 195)
            & (saturation < 0.62)
            & ((mx - mn) < 95)
            & (np.abs(r - g) < 55)
        )
        water = blue_water | muddy_water
        soil = rough & (r > 75) & (r > b + 12) & (g > b - 5) & ~vegetation & ~water
        fire = (r > 200) & (g > 110) & (r > g + 35) & (g > b + 30) & (saturation > 0.5) & ~water

        water_u8 = water.astype(np.uint8)
        n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(water_u8, connectivity=8)
        keep = np.zeros_like(water_u8)
        largest = 0.0
        if n_labels > 1:
            areas = stats[1:, cv2.CC_STAT_AREA]
            largest = float(areas.max()) / water_u8.size
            for idx, area in enumerate(areas, start=1):
                if area >= 900:
                    region = labels == idx
                    if float(local_std[region].mean()) < 26.0:
                        keep[region] = 1
        if keep.any():
            water = keep.astype(bool)
            largest = float(keep.sum()) / keep.size

        water_fraction = float(np.mean(water))
        soil_fraction = float(np.mean(soil))
        fire_fraction = float(np.mean(fire))
        features = [
            water_fraction,
            largest,
            float(np.mean(blue_water)),
            float(np.mean(muddy_water)),
            soil_fraction,
            float(np.mean(local_std) / 40.0),
            float(np.mean(vegetation)),
            fire_fraction,
        ]
        if largest >= 0.07:
            label = "flood"
            reason = "A continuous flood sheet is visible, including muddy or brown water, so flood mapping can run."
        elif fire_fraction >= 0.10 and fire_fraction > water_fraction:
            label = "fire"
            reason = "This looks like fire or burn scar, not flood water. Flood detection is denied."
        elif soil_fraction >= 0.16 and largest < 0.05:
            label = "landslide"
            reason = (
                "This looks like rough soil, rock, or a landslide scar, not standing flood water. "
                "Flood detection is denied."
            )
        else:
            label = "not_flood"
            reason = (
                "No flood sheet was found. Ordinary photos, dry ground, and other disasters "
                "are denied instead of being labelled as floods."
            )
        return {
            "label": label,
            "water_fraction": round(water_fraction, 4),
            "large_water_fraction": round(largest, 4),
            "soil_fraction": round(soil_fraction, 4),
            "fire_fraction": round(fire_fraction, 4),
            "features": features,
            "reason": reason,
            "water_mask_small": water.astype(np.uint8),
            "flood_similarity": 0.0,
        }

    def _ensure_optical_classifier(self):
        """Load the flood-photo classifier, or train it on the built-in flood set."""
        if self.optical_classifier is not None:
            return self.optical_classifier
        try:
            import pickle
            if OPTICAL_FLOOD_CLASSIFIER.exists():
                with open(OPTICAL_FLOOD_CLASSIFIER, "rb") as handle:
                    self.optical_classifier = pickle.load(handle)
                    return self.optical_classifier
        except Exception as exc:
            logger.warning(f"Could not load optical flood classifier: {exc}")
        self.train_optical_flood_classifier()
        return self.optical_classifier

    def train_optical_flood_classifier(self, n_each: int = 40) -> Dict[str, Any]:
        """
        Train on many synthetic flood photos: blue water and muddy brown water.

        The classifier then accepts a new photo when it resembles those floods,
        and still rejects landslide scars, rocks, and ordinary scenes.
        """
        import pickle
        from sklearn.linear_model import LogisticRegression

        samples = []
        labels = []
        rng = np.random.default_rng(11)
        for index in range(n_each):
            for kind, label in (
                ("blue_flood", 1), ("muddy_flood", 1), ("gray_flood", 1),
                ("landslide", 0), ("rock", 0), ("field", 0), ("street", 0),
            ):
                picture = self._synthetic_scene(kind, rng, index)
                measured = self.measure_optical_scene(picture.transpose(2, 0, 1))
                samples.append(measured["features"])
                labels.append(label)
        clf = LogisticRegression(max_iter=400, class_weight="balanced")
        clf.fit(np.array(samples, dtype=np.float32), np.array(labels))
        self.optical_classifier = clf
        OPTICAL_FLOOD_CLASSIFIER.parent.mkdir(parents=True, exist_ok=True)
        with open(OPTICAL_FLOOD_CLASSIFIER, "wb") as handle:
            pickle.dump(clf, handle)
        accuracy = float(clf.score(np.array(samples, dtype=np.float32), np.array(labels)))
        logger.info(f"Optical flood classifier trained on {len(labels)} photos, accuracy {accuracy:.2f}")
        return {"samples": len(labels), "training_accuracy": round(accuracy, 3)}

    def classify_optical_scene(self, image_array: np.ndarray) -> Dict[str, Any]:
        """
        Accept a photo when it resembles the flood photos the classifier was
        trained on. Rough landslides and ordinary photos stay denied.
        """
        measured = self.measure_optical_scene(image_array)
        if measured["label"] == "invalid":
            return measured
        classifier = self._ensure_optical_classifier()
        similarity = 0.0
        if classifier is not None:
            try:
                similarity = float(classifier.predict_proba(np.array([measured["features"]], dtype=np.float32))[0, 1])
            except Exception as exc:
                logger.warning(f"Optical flood score failed: {exc}")
        measured["flood_similarity"] = round(similarity, 3)
        largest = measured["large_water_fraction"]
        # A wide calm sheet is a flood even when the water is brown and muddy.
        # A thinner sheet is accepted only when it resembles the trained flood photos.
        if largest >= 0.07 or (largest >= 0.045 and similarity >= 0.50):
            measured["label"] = "flood"
            measured["reason"] = (
                f"This photo matches trained flood examples (similarity {similarity:.0%}). "
                "The water sheet, including muddy brown flood water, will be mapped."
            )
        elif measured["label"] == "landslide" and similarity >= 0.65 and largest >= 0.04:
            measured["label"] = "flood"
            measured["reason"] = (
                f"Muddy water in this photo matches the flood training set (similarity {similarity:.0%})."
            )
        return measured

    @staticmethod
    def _synthetic_scene(kind: str, rng: np.random.Generator, index: int) -> np.ndarray:
        """Build one training photo: a flood sheet, or a scene that must be denied."""
        import cv2

        size = 256
        img = np.zeros((size, size, 3), dtype=np.float32)
        if kind == "field":
            img[:, :] = (rng.integers(40, 80), rng.integers(110, 160), rng.integers(35, 70))
        elif kind == "street":
            img[:, :] = (rng.integers(90, 140), rng.integers(90, 130), rng.integers(85, 120))
            for row in range(20, size, 48):
                cv2.rectangle(img, (10, row), (size - 10, min(size - 1, row + 28)),
                              (int(rng.integers(70, 170)), int(rng.integers(60, 150)), int(rng.integers(50, 130))), -1)
        elif kind == "rock":
            img[:, :, 0] = rng.normal(130, 25, (size, size))
            img[:, :, 1] = rng.normal(100, 20, (size, size))
            img[:, :, 2] = rng.normal(80, 18, (size, size))
            for _ in range(10):
                cv2.line(img,
                         (int(rng.integers(0, size)), int(rng.integers(0, size))),
                         (int(rng.integers(0, size)), int(rng.integers(0, size))),
                         (40, 30, 25), 2)
        elif kind == "landslide":
            img[:, :, 0] = rng.normal(155, 22, (size, size))
            img[:, :, 1] = rng.normal(115, 18, (size, size))
            img[:, :, 2] = rng.normal(70, 14, (size, size))
            for _ in range(16):
                cv2.line(img,
                         (int(rng.integers(0, size)), int(rng.integers(0, size))),
                         (int(rng.integers(0, size)), int(rng.integers(0, size))),
                         (int(rng.integers(90, 190)), int(rng.integers(60, 130)), int(rng.integers(30, 80))),
                         int(rng.integers(2, 6)))
            cv2.rectangle(img, (0, 0), (size, size // 6), (50, 120, 45), -1)
        else:
            img[:, :] = (rng.integers(50, 100), rng.integers(100, 150), rng.integers(40, 80))
            y0 = int(rng.integers(size // 5, size // 2))
            y1 = min(size - 1, y0 + int(rng.integers(size // 5, size // 2)))
            if kind == "blue_flood":
                color = (int(rng.integers(40, 80)), int(rng.integers(90, 130)), int(rng.integers(140, 190)))
            elif kind == "gray_flood":
                tone = int(rng.integers(90, 140))
                color = (tone, int(np.clip(tone + int(rng.integers(-8, 8)), 0, 255)), int(np.clip(tone + int(rng.integers(0, 15)), 0, 255)))
            else:
                # Muddy brown flood water, the case that was being rejected.
                color = (int(rng.integers(120, 175)), int(rng.integers(90, 140)), int(rng.integers(55, 100)))
            cv2.rectangle(img, (0, y0), (size - 1, y1), color, -1)
            noise_scale = 4 if kind != "landslide" else 8
            img += rng.normal(0, noise_scale, img.shape)
        img += rng.normal(0, 2, img.shape)
        return np.clip(img, 0, 255).astype(np.uint8)

    def predict(self, image_array: np.ndarray, is_optical: Optional[bool] = None,
                is_satellite_verified: bool = False) -> Dict[str, Any]:
        """
        Run inference on an image array with out-of-distribution rejection
        and optical water spectral verification.
        """
        import cv2

        arr = np.array(image_array)

        # Transpose (H, W, C) -> (C, H, W) if needed
        if arr.ndim == 3 and arr.shape[2] in (3, 4) and arr.shape[0] > 4:
            arr = arr.transpose(2, 0, 1)

        # Detect optical vs SAR
        if is_optical is None:
            is_optical = (arr.ndim == 3 and arr.shape[0] >= 3)

        scene = None
        # Optical photos must actually contain flood water. Landslides, rocks,
        # houses, and other scenes are denied before any flood mask is drawn.
        if is_optical and arr.ndim == 3 and arr.shape[0] >= 3:
            scene = self.classify_optical_scene(arr)
            if scene["label"] != "flood":
                rejection_msg = scene["reason"]
                logger.warning(f"Flood prediction rejected: {rejection_msg}")
                spatial = arr.shape[1:]
                return {
                    "error": f"Image rejected: {rejection_msg}",
                    "rejected": True,
                    "is_rejected": True,
                    "rejection_reason": rejection_msg,
                    "scene_label": scene["label"],
                    "flooded_percentage": 0.0,
                    "flooded_pixels": 0,
                    "total_pixels": int(np.prod(spatial)),
                    "mask": np.zeros(spatial, dtype=np.uint8),
                    "flood_probability": np.zeros(spatial, dtype=np.float32),
                    "model_version": self.model_version,
                }

            water_small = scene["water_mask_small"]
            mask = cv2.resize(water_small, (FLOOD_IMAGE_SIZE, FLOOD_IMAGE_SIZE), interpolation=cv2.INTER_NEAREST)
            flood_prob = mask.astype(np.float32)
            stats = self.calculate_flood_stats(mask)
            return {
                "mask": mask,
                "flood_probability": flood_prob,
                "flooded_percentage": stats["flooded_percentage"],
                "flooded_pixels": stats["flooded_pixels"],
                "total_pixels": stats["total_pixels"],
                "model_version": self.model_version,
                "rejected": False,
                "is_rejected": False,
                "scene_label": "flood",
                "impact": self.estimate_impact(stats["flooded_percentage"]),
            }

        if not TORCH_AVAILABLE:
            return {"error": "PyTorch not installed"}
        if self.model is None or not self.is_loaded:
            return {"error": "Model not loaded. Train first with train_on_demo_data()"}
        self.model.eval()

        # Format to 2 channels for U-Net (VV/VH or first 2 channels)
        if arr.ndim == 2:
            model_input = np.stack([arr, arr], axis=0)
        elif arr.ndim == 3 and arr.shape[0] >= 2:
            model_input = arr[:2]
        else:
            model_input = np.concatenate([arr, arr], axis=0)[:2]

        # Resize to model input size (256x256)
        resized = np.zeros((2, FLOOD_IMAGE_SIZE, FLOOD_IMAGE_SIZE), dtype=np.float32)
        for i in range(2):
            resized[i] = cv2.resize(model_input[i].astype(np.float32),
                                     (FLOOD_IMAGE_SIZE, FLOOD_IMAGE_SIZE),
                                     interpolation=cv2.INTER_LINEAR)

        # Normalize to [0, 1]
        vmin, vmax = resized.min(), resized.max()
        if vmax - vmin > 0:
            resized = (resized - vmin) / (vmax - vmin)

        # Predict with U-Net
        tensor = torch.FloatTensor(resized).unsqueeze(0).to(self.device)
        with torch.no_grad():
            output = self.model(tensor)
            probs = torch.softmax(output, dim=1)
            mask = torch.argmax(output, dim=1).squeeze().cpu().numpy()
            flood_prob = probs[0, 1].cpu().numpy()

        stats = self.calculate_flood_stats(mask)

        return {
            "mask": mask,
            "flood_probability": flood_prob,
            "flooded_percentage": stats["flooded_percentage"],
            "flooded_pixels": stats["flooded_pixels"],
            "total_pixels": stats["total_pixels"],
            "model_version": self.model_version,
            "rejected": False,
            "is_rejected": False,
            "scene_label": scene["label"] if scene else "sar",
            "impact": self.estimate_impact(stats["flooded_percentage"]),
        }

    def predict_from_file(self, file_path: str) -> Dict[str, Any]:
        """Run inference on an image file. Only flood scenes produce a flood map."""
        # 1. Image suitability & rejection check (rocks, camera close-ups, non-images)
        suitability = self.validate_image_suitability(file_path)
        sat_check = suitability.get("satellite_check", {})
        image_type = sat_check.get("image_type", "")
        file_name_lower = Path(file_path).name.lower()
        is_sar = (
            "sar" in image_type
            or any(kw in file_name_lower for kw in ["sar", "sentinel1", "sentinel-1", "risat"])
        )

        # SAR radar scenes skip the optical water test and use the U-Net.
        # Everything else must show real flood water, even if it is not a GeoTIFF.
        if not is_sar and (not suitability.get("suitable", True) or suitability.get("is_rejected", False)):
            # Still look at the pixels: a phone photo of a flood has camera EXIF
            # and would otherwise be thrown out before the water is measured.
            try:
                from modules.satellite_analysis.satellite_processor import SatelliteProcessor
                preview = SatelliteProcessor().load_image(file_path)["image_array"]
                scene = self.classify_optical_scene(preview)
            except Exception:
                scene = {"label": "not_flood", "reason": suitability.get("rejection_reason") or "Image cannot be read"}
            if scene.get("label") != "flood":
                reason = scene.get("reason") or suitability.get("rejection_reason") or "Not a flood image"
                return {
                    "error": f"Image rejected: {reason}",
                    "rejected": True,
                    "is_rejected": True,
                    "rejection_reason": reason,
                    "scene_label": scene.get("label", "not_flood"),
                    "satellite_check": sat_check,
                    "compatibility": suitability.get("compatibility", {}),
                    "flooded_percentage": 0.0,
                    "flooded_pixels": 0,
                    "total_pixels": 0,
                    "mask": np.zeros((FLOOD_IMAGE_SIZE, FLOOD_IMAGE_SIZE), dtype=np.uint8),
                    "overlay": None,
                    "file_path": file_path,
                    "model_version": self.model_version,
                }
        elif is_sar and (not suitability.get("suitable", True) or suitability.get("is_rejected", False)):
            reason = suitability.get("rejection_reason") or "Non-satellite image detected"
            return {
                "error": f"Image rejected: {reason}",
                "rejected": True,
                "is_rejected": True,
                "rejection_reason": reason,
                "satellite_check": sat_check,
                "compatibility": suitability.get("compatibility", {}),
                "flooded_percentage": 0.0,
                "flooded_pixels": 0,
                "total_pixels": 0,
                "mask": np.zeros((FLOOD_IMAGE_SIZE, FLOOD_IMAGE_SIZE), dtype=np.uint8),
                "overlay": None,
                "file_path": file_path,
                "model_version": self.model_version,
            }

        sys.path.insert(0, str(Path(__file__).parent.parent.parent))
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        try:
            img_data = processor.load_image(file_path)
            image_array = img_data["image_array"]
        except Exception as e:
            return {"error": f"Cannot load image: {e}"}

        sat_check = suitability.get("satellite_check", {})
        image_type = sat_check.get("image_type", "")
        file_name_lower = Path(file_path).name.lower()

        is_sar = ("sar" in image_type or any(kw in file_name_lower for kw in ["sar", "sentinel1", "sentinel-1", "risat"]) or img_data.get("bands", 0) == 2)
        is_optical = not is_sar and (img_data.get("bands", 0) >= 3)
        is_satellite_verified = sat_check.get("is_valid_satellite", False)

        result = self.predict(image_array, is_optical=is_optical, is_satellite_verified=is_satellite_verified)
        if "error" in result and result.get("rejected", False):
            result["file_path"] = file_path
            result["image_metadata"] = {k: v for k, v in img_data.items() if k != "image_array"}
            result["overlay"] = None
            return result
        elif "error" in result:
            return result

        result["file_path"] = file_path
        result["image_metadata"] = {k: v for k, v in img_data.items() if k != "image_array"}
        result["satellite_check"] = suitability.get("satellite_check", {})

        # Generate overlay
        overlay = self.generate_overlay(image_array, result["mask"])
        result["overlay"] = overlay

        return result

    def generate_overlay(self, original: np.ndarray, mask: np.ndarray,
                          alpha: float = 0.4) -> np.ndarray:
        """Generate flood overlay visualization."""
        import cv2
        # Create RGB from original
        if original.ndim == 3 and original.shape[0] <= 4:
            if original.shape[0] >= 3:
                rgb = original[:3].transpose(1, 2, 0)
            else:
                band = original[0]
                rgb = np.stack([band, band, band], axis=2)
        elif original.ndim == 2:
            rgb = np.stack([original, original, original], axis=2)
        else:
            rgb = original

        # Normalize to 0-255
        rgb = rgb.astype(np.float32)
        vmin, vmax = rgb.min(), rgb.max()
        if vmax - vmin > 0:
            rgb = ((rgb - vmin) / (vmax - vmin) * 255).astype(np.uint8)
        else:
            rgb = np.zeros_like(rgb, dtype=np.uint8)

        # Resize mask to match
        h, w = rgb.shape[:2]
        mask_resized = cv2.resize(mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)

        # Create blue overlay for flood
        overlay = rgb.copy()
        flood_color = np.array([0, 100, 255], dtype=np.uint8)  # Blue
        flood_pixels = mask_resized == 1
        overlay[flood_pixels] = (overlay[flood_pixels] * (1 - alpha) + flood_color * alpha).astype(np.uint8)

        return overlay

    def calculate_flood_stats(self, mask: np.ndarray, pixel_resolution: float = 10) -> Dict[str, Any]:
        """Calculate flood statistics from mask."""
        flooded = int(np.sum(mask == 1))
        total = int(mask.size)
        percentage = round(flooded / total * 100, 2) if total > 0 else 0
        area_sqkm = round(flooded * pixel_resolution * pixel_resolution / 1e6, 4)

        return {
            "flooded_pixels": flooded,
            "total_pixels": total,
            "flooded_percentage": percentage,
            "estimated_area_sqkm": area_sqkm,
        }

    # ============================================================
    # DB INTEGRATION
    # ============================================================
    def analyze_satellite_image(self, image_id: int, event_id: str) -> Dict[str, Any]:
        """Run inference on a stored satellite image."""
        images = execute_query("SELECT * FROM satellite_images WHERE image_id=?", (image_id,))
        if not images:
            return {"error": f"Image {image_id} not found"}

        img_record = images[0]
        result = self.predict_from_file(img_record["file_path"])
        if "error" in result:
            return result

        # Save mask
        mask_dir = FLOOD_MODEL_PATH / "predictions"
        mask_dir.mkdir(parents=True, exist_ok=True)
        mask_path = mask_dir / f"flood_mask_{event_id}_{image_id}.npy"
        np.save(str(mask_path), result["mask"])

        # Save to DB
        execute_insert(
            """INSERT INTO satellite_analysis_results 
               (event_id, image_id, analysis_type, model_name, model_version,
                result_mask_path, flooded_pixel_count, total_pixel_count,
                flooded_percentage, estimated_area_sqkm, confidence_score,
                metrics_json, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, image_id, "Flood Segmentation", "U-Net",
             self.model_version, str(mask_path),
             result["flooded_pixels"], result["total_pixels"],
             result["flooded_percentage"],
             result.get("estimated_area_sqkm", 0),
             float(np.mean(result.get("flood_probability", 0.5))),
             json.dumps({"flooded_percentage": result["flooded_percentage"]}),
             "AI Generated Prediction")
        )

        return result

    def get_training_record(self) -> Dict[str, Any]:
        """Get model training information."""
        records = execute_query(
            "SELECT * FROM model_training_records WHERE model_name='unet_flood_segmentation' ORDER BY training_date DESC LIMIT 1"
        )
        if records:
            r = records[0]
            return {
                "model_name": r["model_name"],
                "model_type": r["model_type"],
                "training_dataset": r["training_dataset"],
                "training_date": r["training_date"],
                "evaluation_metrics": json.loads(r["evaluation_metrics"]) if r["evaluation_metrics"] else {},
                "model_version": r["model_version"],
                "is_loaded": self.is_loaded,
            }
        return {"is_loaded": self.is_loaded, "model_name": "unet_flood_segmentation"}

    # ============================================================
    # SYNTHETIC DEMO & BENCHMARK FIXTURES
    # ============================================================
    @staticmethod
    def generate_demo_rock_image(save_path: str, size: int = 256) -> str:
        """
        Generate a synthetic close-up photo of a rock surface with micro-texture,
        cracks, mineral speckle, and terrestrial EXIF-like features for rejection testing.
        """
        import cv2
        np.random.seed(101)
        # Base mineral tones: Brownish/grey (R > G > B)
        base = np.zeros((size, size, 3), dtype=np.float32)
        base[:, :, 0] = 125.0 + np.random.normal(0, 15, (size, size))  # Red
        base[:, :, 1] = 95.0 + np.random.normal(0, 12, (size, size))   # Green
        base[:, :, 2] = 75.0 + np.random.normal(0, 10, (size, size))   # Blue

        # High-frequency rock surface micro-texture
        noise = np.random.normal(0, 30, (size, size))
        for c in range(3):
            base[:, :, c] += noise

        # Add sharp crack lines (Laplacian edge booster)
        for _ in range(8):
            pt1 = (int(np.random.randint(0, size)), int(np.random.randint(0, size)))
            pt2 = (int(np.random.randint(0, size)), int(np.random.randint(0, size)))
            cv2.line(base, pt1, pt2, (40, 30, 25), thickness=2)

        rock_img = np.clip(base, 0, 255).astype(np.uint8)
        from PIL import Image
        img = Image.fromarray(rock_img)
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        img.save(save_path)
        return save_path

    @staticmethod
    def generate_demo_sar_image(save_path: str, size: int = 256, with_flood: bool = True) -> str:
        """
        Generate a synthetic SAR-like satellite image simulating Sentinel-1 (VV, VH)
        with smooth water body (low backscatter) and land speckle.
        """
        import cv2
        np.random.seed(42)
        # Land has moderate backscatter with radar speckle
        vv = np.random.gamma(2.0, 0.25, (size, size)).astype(np.float32)
        vh = np.random.gamma(2.0, 0.18, (size, size)).astype(np.float32)

        if with_flood:
            # Water body: very low backscatter in SAR (specular reflection away from antenna)
            mask = np.zeros((size, size), dtype=np.uint8)
            cv2.ellipse(mask, (size // 2, size // 2), (size // 3, size // 5), 25, 0, 360, 1, -1)
            vv[mask == 1] = np.random.gamma(1.0, 0.05, int(np.sum(mask == 1)))
            vh[mask == 1] = np.random.gamma(1.0, 0.03, int(np.sum(mask == 1)))

        # Format as 3-channel optical-like container or multi-band
        vv_u8 = np.clip(vv * 180, 0, 255).astype(np.uint8)
        vh_u8 = np.clip(vh * 220, 0, 255).astype(np.uint8)
        combined = np.stack([vv_u8, vh_u8, vv_u8], axis=2)

        from PIL import Image
        img = Image.fromarray(combined)
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        img.save(save_path)
        return save_path

    @staticmethod
    def generate_demo_flood_image(save_path: str, size: int = 256) -> str:
        """Optical scene with a smooth flood sheet over fields, for a true-positive check."""
        import cv2
        from PIL import Image

        img = np.zeros((size, size, 3), dtype=np.uint8)
        img[:, :] = (70, 130, 55)
        cv2.rectangle(img, (0, int(size * 0.42)), (size, int(size * 0.78)), (92, 118, 132), -1)
        cv2.ellipse(img, (size // 2, int(size * 0.58)), (int(size * 0.42), int(size * 0.16)), 0, 0, 360, (70, 100, 125), -1)
        noise = np.random.default_rng(3).normal(0, 3, img.shape)
        img = np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(save_path)
        return save_path

    @staticmethod
    def generate_demo_landslide_image(save_path: str, size: int = 256) -> str:
        """Rough brown debris slope. This must be denied as a flood."""
        import cv2
        from PIL import Image

        rng = np.random.default_rng(7)
        img = np.zeros((size, size, 3), dtype=np.float32)
        img[:, :, 0] = 150
        img[:, :, 1] = 110
        img[:, :, 2] = 70
        img += rng.normal(0, 28, img.shape)
        for _ in range(14):
            p1 = (int(rng.integers(0, size)), int(rng.integers(0, size)))
            p2 = (int(rng.integers(0, size)), int(rng.integers(0, size)))
            color = (int(rng.integers(90, 180)), int(rng.integers(60, 120)), int(rng.integers(40, 80)))
            cv2.line(img, p1, p2, color, thickness=int(rng.integers(2, 6)))
        cv2.rectangle(img, (0, 0), (size, size // 5), (60, 120, 50), -1)
        out = np.clip(img, 0, 255).astype(np.uint8)
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(out).save(save_path)
        return save_path
