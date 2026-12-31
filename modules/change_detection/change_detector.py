"""
Change Detection Module - Pre/post disaster image comparison and verification.
"""
import sys
import os
import json
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import SATELLITE_DATA_DIR, get_logger
from database.db_manager import execute_insert, execute_query

logger = get_logger(__name__)


class ChangeDetector:
    """Pre/post disaster image comparison, verification, and change classification."""

    def validate_pair(self, pre_path: str, post_path: str) -> Dict[str, Any]:
        """
        Validate compatibility of pre/post image pair.
        Tolerates differences in band counts (e.g. RGB vs RGBA) and dimensions
        by marking them as adaptable warnings rather than fatal errors.
        """
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()
        result = {
            "compatible": False,
            "errors": [],
            "warnings": [],
            "reasons": [],
            "alignment_status": "Unknown",
        }

        try:
            pre_val = processor.validate_image(pre_path)
            post_val = processor.validate_image(post_path)

            if not pre_val.get("is_valid", False):
                err = f"Pre-image cannot be loaded: {pre_val.get('errors', ['Invalid file format'])}"
                result["errors"].append(err)
                result["reasons"].append(err)
                return result

            if not post_val.get("is_valid", False):
                err = f"Post-image cannot be loaded: {post_val.get('errors', ['Invalid file format'])}"
                result["errors"].append(err)
                result["reasons"].append(err)
                return result

            # Check dimensions / resolution
            if pre_val.get("width") != post_val.get("width") or pre_val.get("height") != post_val.get("height"):
                result["warnings"].append(
                    f"Dimension variance: pre=({pre_val.get('width')}x{pre_val.get('height')}), "
                    f"post=({post_val.get('width')}x{post_val.get('height')}). Will auto-resize."
                )

            # Check band differences
            pre_bands = pre_val.get("bands", 0)
            post_bands = post_val.get("bands", 0)
            if pre_bands != post_bands:
                result["warnings"].append(
                    f"Band count difference: pre={pre_bands}, post={post_bands}. Channels will be aligned automatically."
                )

            # CRS check
            pre_crs, post_crs = pre_val.get("crs"), post_val.get("crs")
            if pre_crs and post_crs and pre_crs != post_crs:
                result["warnings"].append(f"CRS mismatch: pre={pre_crs}, post={post_crs}. Spatial reprojection assumed.")
                result["alignment_status"] = "Reprojected / Rescaled"
            elif pre_crs == post_crs and pre_crs:
                result["alignment_status"] = "CRS Matched"
            else:
                result["alignment_status"] = "Pixel-aligned (Auto-scaled)"

            # Both images loaded successfully -> pair is compatible!
            result["compatible"] = True
            if not result["warnings"]:
                result["reasons"].append("Images perfectly matched for comparison")
            else:
                result["reasons"].append(f"Images compatible with adaptations: {'; '.join(result['warnings'])}")

            result["pre_info"] = pre_val
            result["post_info"] = post_val
        except Exception as e:
            err = f"Validation error: {e}"
            result["errors"].append(err)
            result["reasons"].append(err)
            result["compatible"] = False

        return result

    def preprocess_pair(self, pre_array: np.ndarray, post_array: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Preprocess and geometrically align pre and post image arrays.
        Handles grayscale, RGB, RGBA, and multi-spectral gracefully.
        """
        import cv2

        # Convert to 3D: (channels, H, W)
        if pre_array.ndim == 2:
            pre_array = pre_array[np.newaxis, ...]
        if post_array.ndim == 2:
            post_array = post_array[np.newaxis, ...]

        # If 4-channel RGBA, take first 3 RGB channels (drop alpha for comparison)
        if pre_array.shape[0] == 4:
            pre_array = pre_array[:3]
        if post_array.shape[0] == 4:
            post_array = post_array[:3]

        # If one is grayscale (1 channel) and one is RGB (3 channels), duplicate grayscale to 3 channels
        if pre_array.shape[0] == 1 and post_array.shape[0] >= 3:
            pre_array = np.repeat(pre_array, 3, axis=0)
        elif post_array.shape[0] == 1 and pre_array.shape[0] >= 3:
            post_array = np.repeat(post_array, 3, axis=0)

        # Match number of channels
        min_bands = min(pre_array.shape[0], post_array.shape[0])
        pre_array = pre_array[:min_bands]
        post_array = post_array[:min_bands]

        # Target dimensions (use common bounding area)
        h = min(pre_array.shape[1], post_array.shape[1])
        w = min(pre_array.shape[2], post_array.shape[2])

        pre_resized = np.zeros((min_bands, h, w), dtype=np.float32)
        post_resized = np.zeros((min_bands, h, w), dtype=np.float32)

        for i in range(min_bands):
            pre_resized[i] = cv2.resize(pre_array[i].astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
            post_resized[i] = cv2.resize(post_array[i].astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)

        # Normalize to [0.0, 1.0]
        for arr in [pre_resized, post_resized]:
            vmin, vmax = float(arr.min()), float(arr.max())
            if vmax - vmin > 1e-6:
                arr[:] = (arr - vmin) / (vmax - vmin)

        return pre_resized, post_resized

    def _to_rgb_u8(self, arr: np.ndarray) -> np.ndarray:
        """Convert CHW or HWC imagery to an RGB uint8 image."""
        arr = np.asarray(arr)
        if arr.ndim == 2:
            rgb = np.stack([arr, arr, arr], axis=-1)
        elif arr.ndim == 3 and arr.shape[0] <= 4 and arr.shape[0] < arr.shape[1] and arr.shape[0] < arr.shape[2]:
            band = arr[:3]
            if band.shape[0] == 1:
                rgb = np.stack([band[0]] * 3, axis=-1)
            else:
                rgb = np.repeat(band, int(np.ceil(3 / band.shape[0])), axis=0)[:3]
                rgb = rgb.transpose(1, 2, 0)
        else:
            rgb = arr[..., :3] if arr.shape[-1] >= 3 else np.repeat(arr[..., :1], 3, axis=-1)
        rgb = rgb.astype(np.float32)
        if float(np.nanmax(rgb)) <= 1.5:
            rgb = rgb * 255.0
        return np.clip(rgb, 0, 255).astype(np.uint8)

    def assess_scene_alignment(self, pre_array: np.ndarray, post_array: np.ndarray) -> Dict[str, Any]:
        """
        Decide whether two photos show the same place.

        Unrelated pictures (a house photo and some other photo, or two different
        scenes) must not be scored as disaster damage. Same-place pairs are kept
        even when part of the scene has been destroyed.
        """
        import cv2

        pre = self._to_rgb_u8(pre_array)
        post = self._to_rgb_u8(post_array)
        size = (384, 384)
        pre = cv2.resize(pre, size, interpolation=cv2.INTER_AREA)
        post = cv2.resize(post, size, interpolation=cv2.INTER_AREA)
        pre_g = cv2.cvtColor(pre, cv2.COLOR_RGB2GRAY)
        post_g = cv2.cvtColor(post, cv2.COLOR_RGB2GRAY)

        def _ssim(a: np.ndarray, b: np.ndarray) -> float:
            a = a.astype(np.float64)
            b = b.astype(np.float64)
            mu_a, mu_b = a.mean(), b.mean()
            var_a, var_b = a.var(), b.var()
            cov = float(((a - mu_a) * (b - mu_b)).mean())
            c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
            return float(((2 * mu_a * mu_b + c1) * (2 * cov + c2)) /
                         ((mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2) + 1e-8))

        ssim = _ssim(pre_g, post_g)

        unchanged_blocks = 0
        total_blocks = 0
        block = 48
        for y in range(0, pre_g.shape[0] - block + 1, block):
            for x in range(0, pre_g.shape[1] - block + 1, block):
                total_blocks += 1
                if _ssim(pre_g[y:y + block, x:x + block], post_g[y:y + block, x:x + block]) >= 0.72:
                    unchanged_blocks += 1
        unchanged_fraction = unchanged_blocks / max(total_blocks, 1)

        hist_corrs = []
        for ch in range(3):
            h1 = cv2.calcHist([pre], [ch], None, [32], [0, 256])
            h2 = cv2.calcHist([post], [ch], None, [32], [0, 256])
            cv2.normalize(h1, h1)
            cv2.normalize(h2, h2)
            hist_corrs.append(float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL)))
        hist_corr = float(np.mean(hist_corrs))

        good_matches = 0
        try:
            orb = cv2.ORB_create(nfeatures=800)
            k1, d1 = orb.detectAndCompute(pre_g, None)
            k2, d2 = orb.detectAndCompute(post_g, None)
            if d1 is not None and d2 is not None and len(d1) >= 8 and len(d2) >= 8:
                matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
                matches = matcher.match(d1, d2)
                if matches:
                    matches = sorted(matches, key=lambda m: m.distance)
                    cutoff = max(48, int(np.percentile([m.distance for m in matches], 40)))
                    good_matches = sum(1 for m in matches if m.distance <= cutoff)
        except Exception as exc:
            logger.warning(f"Feature matching skipped: {exc}")

        # A real before/after pair keeps some of the same ground: roads, fields,
        # or rooftops that the disaster did not cover. Global SSIM falls when a
        # flood or collapse covers a large area, so unchanged blocks and shared
        # landmarks are the check. Two unrelated photos fail all of these.
        same_place = (
            (good_matches >= 18 and hist_corr >= 0.45)
            or (unchanged_fraction >= 0.22 and hist_corr >= 0.55)
            or ssim >= 0.62
            or good_matches >= 45
        )
        reason = (
            "Both images show the same location, so damage comparison can run."
            if same_place else
            "These two photos are not the same place. A house photo, a random photo, "
            "or any unrelated pair cannot be used as pre-disaster and post-disaster imagery."
        )
        return {
            "same_place": bool(same_place),
            "ssim": round(ssim, 3),
            "histogram_correlation": round(hist_corr, 3),
            "feature_matches": int(good_matches),
            "unchanged_fraction": round(unchanged_fraction, 3),
            "reason": reason,
        }

    def structural_change_mask(self, pre_norm: np.ndarray, post_norm: np.ndarray) -> np.ndarray:
        """
        Mark pixels where buildings or terrain edges appear or disappear.
        Color shift alone misses collapsed structures that keep a similar tone.
        """
        import cv2

        def edges(arr: np.ndarray) -> np.ndarray:
            gray = np.mean(arr, axis=0) if arr.ndim == 3 else arr
            gray_u8 = np.clip(gray * 255.0, 0, 255).astype(np.uint8)
            edge = cv2.Canny(gray_u8, 40, 120)
            return cv2.dilate(edge, np.ones((3, 3), np.uint8), iterations=1)

        lost_or_new = ((edges(pre_norm) > 0) ^ (edges(post_norm) > 0)).astype(np.uint8)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        edge_mask = cv2.morphologyEx(lost_or_new, cv2.MORPH_CLOSE, kernel)
        block_mask = self.block_destruction_mask(pre_norm, post_norm)
        return np.clip(edge_mask + block_mask, 0, 1).astype(np.uint8)

    def block_destruction_mask(self, pre_norm: np.ndarray, post_norm: np.ndarray,
                               block: int = 32) -> np.ndarray:
        """
        Mark blocks whose structure no longer matches.

        Collapsed buildings often keep a similar average colour, so a simple
        colour threshold misses them. A drop in local similarity catches rubble,
        missing roofs, and broken ground.
        """
        import cv2

        pre = self._to_rgb_u8(pre_norm)
        post = self._to_rgb_u8(post_norm)
        if post.shape[:2] != pre.shape[:2]:
            post = cv2.resize(post, (pre.shape[1], pre.shape[0]), interpolation=cv2.INTER_AREA)
        pre_g = cv2.cvtColor(pre, cv2.COLOR_RGB2GRAY).astype(np.float64)
        post_g = cv2.cvtColor(post, cv2.COLOR_RGB2GRAY).astype(np.float64)
        h, w = pre_g.shape
        mask = np.zeros((h, w), dtype=np.uint8)
        step = max(8, block // 2)

        def _local_ssim(a: np.ndarray, b: np.ndarray) -> float:
            mu_a, mu_b = a.mean(), b.mean()
            var_a, var_b = a.var(), b.var()
            cov = float(((a - mu_a) * (b - mu_b)).mean())
            c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
            return float(((2 * mu_a * mu_b + c1) * (2 * cov + c2)) /
                         ((mu_a ** 2 + mu_b ** 2 + c1) * (var_a + var_b + c2) + 1e-8))

        for y in range(0, max(h - block, 0) + 1, step):
            for x in range(0, max(w - block, 0) + 1, step):
                a = pre_g[y:y + block, x:x + block]
                b = post_g[y:y + block, x:x + block]
                if a.size < block * block // 2:
                    continue
                if _local_ssim(a, b) < 0.42:
                    mask[y:y + block, x:x + block] = 1

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        return cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)

    def compute_difference(self, pre_array: np.ndarray, post_array: np.ndarray,
                           method: str = 'absolute') -> np.ndarray:
        """Compute difference map between pre and post images."""
        pre, post = self.preprocess_pair(pre_array, post_array)

        if method == 'absolute':
            diff = np.abs(post - pre)
        elif method == 'signed':
            diff = post - pre
        elif method == 'normalized':
            diff = (post - pre) / (pre + post + 1e-6)
        elif method == 'ratio':
            diff = post / (pre + 1e-6)
        else:
            diff = np.abs(post - pre)

        return diff

    def threshold_changes(self, diff_image: np.ndarray, threshold: float = 0.3) -> np.ndarray:
        """
        Create binary change mask from difference image.
        Supports both 0..1 normalized and 0..255 uint8 range inputs.
        """
        if diff_image.ndim == 3:
            avg_diff = np.mean(diff_image, axis=0)
        else:
            avg_diff = diff_image

        return (avg_diff > threshold).astype(np.uint8)

    def verify_disaster_changes(
        self,
        pre_norm: np.ndarray,
        post_norm: np.ndarray,
        change_mask: np.ndarray,
        threshold: float = 0.3
    ) -> Dict[str, Any]:
        """
        Comprehensive disaster change verification.
        Analyzes change magnitude, spatial clustering/coherence, and spectral shift
        to verify whether changes reflect a real disaster event.
        """
        import cv2

        total_pixels = int(change_mask.size)
        changed_pixels = int(np.sum(change_mask == 1))
        changed_pct = round((changed_pixels / total_pixels) * 100, 2) if total_pixels > 0 else 0.0

        # 1. Spatial Coherence (disasters form contiguous patches, noise is scattered)
        spatial_coherence = 0.0
        cluster_count = 0
        if changed_pixels > 0:
            num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
                change_mask.astype(np.uint8), connectivity=8
            )
            # Filter out tiny noise clusters (< 15 pixels)
            valid_clusters = [s[cv2.CC_STAT_AREA] for s in stats[1:] if s[cv2.CC_STAT_AREA] >= 15]
            clustered_pixels = sum(valid_clusters)
            cluster_count = len(valid_clusters)
            spatial_coherence = round(clustered_pixels / max(changed_pixels, 1), 3)

        # 2. Spectral shift analysis on changed areas
        changed_bool = change_mask == 1
        if np.any(changed_bool):
            pre_mean = float(np.mean(pre_norm[:, changed_bool]))
            post_mean = float(np.mean(post_norm[:, changed_bool]))
            delta = round(post_mean - pre_mean, 3)

            # Classify primary signature
            if delta < -0.12:
                change_type = "Water Inundation / Inundated Surface"
                change_desc = "Significant surface darkening in post-imagery, characteristic of flood inundation."
            elif delta > 0.12:
                change_type = "Debris / Soil Deposition / Structural Exposure"
                change_desc = "Significant surface reflectance increase, characteristic of exposed silt, debris, or damaged structures."
            else:
                change_type = "Surface Texture / Vegetation Alteration"
                change_desc = "Moderate spectral shift consistent with localized ground disturbance."
        else:
            delta = 0.0
            change_type = "No Detectable Change"
            change_desc = "Pre and post imagery show no significant variance above threshold."

        # 3. Severity Level
        if changed_pct >= 20.0 and spatial_coherence >= 0.5:
            severity = "Critical"
        elif changed_pct >= 10.0 or (changed_pct >= 6.0 and spatial_coherence >= 0.6):
            severity = "High"
        elif changed_pct >= 3.0:
            severity = "Moderate"
        elif changed_pct >= 1.0:
            severity = "Low"
        else:
            severity = "Negligible"

        # 4. Verification Verdict & Confidence
        # Genuine disasters show both sufficient extent and spatial coherence
        if changed_pct >= 8.0 and spatial_coherence >= 0.4:
            verdict = "CONFIRMED DISASTER IMPACT"
            confidence = min(0.70 + (changed_pct / 100.0) * 0.2 + (spatial_coherence * 0.1), 0.98)
            explanation = (
                f"High-confidence disaster impact verified: {changed_pct}% area affected "
                f"with {spatial_coherence * 100:.1f}% spatial clustering into {cluster_count} coherent zones."
            )
        elif changed_pct >= 3.5:
            verdict = "LIKELY DISASTER IMPACT"
            confidence = min(0.50 + (changed_pct / 100.0) * 0.25 + (spatial_coherence * 0.1), 0.85)
            explanation = (
                f"Probable disaster change: {changed_pct}% surface modification detected. "
                f"Field verification recommended."
            )
        elif changed_pct >= 1.2:
            verdict = "POSSIBLE LOCALIZED CHANGE"
            confidence = 0.35 + (spatial_coherence * 0.15)
            explanation = (
                f"Minor surface variations ({changed_pct}%). Could be localized impact or seasonal/agricultural change."
            )
        else:
            verdict = "NO SIGNIFICANT DISASTER CHANGE"
            confidence = 0.15
            explanation = "Minimal change detected (< 1.2%). Consistent with normal baseline conditions or sensor noise."

        confidence = round(float(confidence), 3)

        return {
            "verdict": verdict,
            "confidence": confidence,
            "severity": severity,
            "changed_pixels": changed_pixels,
            "total_pixels": total_pixels,
            "changed_percentage": changed_pct,
            "spatial_coherence": spatial_coherence,
            "cluster_count": cluster_count,
            "change_type": change_type,
            "change_description": change_desc,
            "spectral_delta": delta,
            "explanation": explanation,
        }

    def detect_changes(
        self,
        pre_path: str,
        post_path: str,
        threshold: float = 0.3,
        method: str = "absolute"
    ) -> Dict[str, Any]:
        """
        Full change detection pipeline with automated compatibility,
        difference computation, and disaster impact verification.
        """
        from modules.satellite_analysis.satellite_processor import SatelliteProcessor
        processor = SatelliteProcessor()

        validation = self.validate_pair(pre_path, post_path)
        if not validation.get("compatible", False):
            return {"error": "Images not compatible", "details": validation}

        try:
            pre_data = processor.load_image(pre_path)
            post_data = processor.load_image(post_path)

            pre_arr = pre_data["image_array"].astype(np.float32)
            post_arr = post_data["image_array"].astype(np.float32)

            alignment = self.assess_scene_alignment(pre_arr, post_arr)
            if not alignment.get("same_place", False):
                return {
                    "error": alignment["reason"],
                    "rejected": True,
                    "rejection_reason": alignment["reason"],
                    "details": {"alignment": alignment, "validation": validation},
                }

            # Preprocess and align
            pre_norm, post_norm = self.preprocess_pair(pre_arr, post_arr)

            # Compute difference and mask
            diff = self.compute_difference(pre_arr, post_arr, method=method)
            spectral_mask = self.threshold_changes(diff, threshold)
            structure_mask = self.structural_change_mask(pre_norm, post_norm)
            # Keep coherent color change, and add structural breakage that is
            # also at least a moderate color/texture shift (not sensor speckle).
            if diff.ndim == 3:
                mean_diff = np.mean(np.abs(diff), axis=0)
            else:
                mean_diff = np.abs(diff)
            supported_structure = ((structure_mask == 1) & (mean_diff > max(threshold * 0.55, 0.12))).astype(np.uint8)
            change_mask = np.clip(spectral_mask + supported_structure, 0, 1).astype(np.uint8)

            # Run comprehensive disaster verification
            verification = self.verify_disaster_changes(pre_norm, post_norm, change_mask, threshold)
            structure_pct = round(float(np.mean(structure_mask == 1) * 100), 2)
            # Darkening is water. Structural collapse is labelled only when the
            # new surface is not a darker flood sheet.
            if structure_pct >= 6.0 and verification.get("spectral_delta", 0) > -0.05:
                verification["change_type"] = "Structural Destruction / Building Collapse"
                verification["change_description"] = (
                    "Edges of structures appear or disappear between the two dates, "
                    "which matches collapsed buildings, debris, or broken ground rather than a simple color shift."
                )
                if "CONFIRMED" not in verification["verdict"] and structure_pct >= 6.0:
                    verification["verdict"] = "CONFIRMED DISASTER IMPACT"
                    verification["severity"] = "High" if verification["severity"] in ("Low", "Negligible", "Moderate") else verification["severity"]
                    verification["confidence"] = max(verification["confidence"], 0.74)
                    verification["explanation"] = (
                        f"Structural destruction verified across {structure_pct:.1f}% of the scene, "
                        f"with {verification['changed_percentage']}% of the surface altered."
                    )

            def _blue_share(arr: np.ndarray) -> float:
                rgb = self._to_rgb_u8(arr).astype(np.float32)
                return float(np.mean((rgb[:, :, 2] > 70) & (rgb[:, :, 2] > rgb[:, :, 0] + 12)))

            blue_gain = _blue_share(post_arr) - _blue_share(pre_arr)
            if blue_gain >= 0.08 and verification["changed_percentage"] >= 5:
                verification["change_type"] = "Water Inundation / Inundated Surface"
                verification["change_description"] = (
                    "A new blue-gray water sheet covers ground that was dry in the earlier photo."
                )
                verification["explanation"] = (
                    f"Flood inundation verified across {verification['changed_percentage']}% of the scene."
                )

            # Estimate area if resolution/bounds available
            area_sqkm = 0.0
            if pre_data.get("bounds"):
                pixel_res = pre_data.get("resolution", (10, 10))
                if isinstance(pixel_res, (tuple, list)) and len(pixel_res) >= 2:
                    area_sqkm = round(verification["changed_pixels"] * abs(pixel_res[0]) * abs(pixel_res[1]) / 1e6, 4)
            elif pre_data.get("width") and pre_data.get("height"):
                # Approximate 10m ground sampling distance baseline
                area_sqkm = round(verification["changed_pixels"] * 100 / 1e6, 4)

            return {
                "difference_image": diff,
                "change_mask": change_mask,
                "changed_pixels": verification["changed_pixels"],
                "total_pixels": verification["total_pixels"],
                "changed_percentage": verification["changed_percentage"],
                "changed_area_sqkm": area_sqkm,
                "threshold": threshold,
                "method": method,
                "validation": validation,
                # Verification outputs
                "verification_verdict": verification["verdict"],
                "verification_confidence": verification["confidence"],
                "severity_level": verification["severity"],
                "spatial_coherence": verification["spatial_coherence"],
                "cluster_count": verification["cluster_count"],
                "change_type": verification["change_type"],
                "change_description": verification["change_description"],
                "spectral_delta": verification["spectral_delta"],
                "explanation": verification["explanation"],
                "structural_change_percentage": structure_pct,
                "scene_alignment": alignment,
            }
        except Exception as e:
            logger.error(f"Change detection failed: {e}", exc_info=True)
            return {"error": f"Change detection processing failed: {e}", "details": validation}

    def create_side_by_side(self, pre_array: np.ndarray, post_array: np.ndarray,
                            diff_array: np.ndarray = None) -> np.ndarray:
        """Create side-by-side visualization."""
        import cv2

        def to_rgb(arr):
            if arr.ndim == 3 and arr.shape[0] <= 4:
                if arr.shape[0] >= 3:
                    rgb = arr[:3].transpose(1, 2, 0)
                else:
                    rgb = np.stack([arr[0]] * 3, axis=2)
            elif arr.ndim == 2:
                rgb = np.stack([arr] * 3, axis=2)
            else:
                rgb = arr
            vmin, vmax = rgb.min(), rgb.max()
            if vmax - vmin > 0:
                rgb = ((rgb - vmin) / (vmax - vmin) * 255).astype(np.uint8)
            return rgb

        pre_rgb = to_rgb(pre_array)
        post_rgb = to_rgb(post_array)

        # Resize to same size
        h = min(pre_rgb.shape[0], post_rgb.shape[0])
        w = min(pre_rgb.shape[1], post_rgb.shape[1])
        pre_rgb = cv2.resize(pre_rgb, (w, h))
        post_rgb = cv2.resize(post_rgb, (w, h))

        panels = [pre_rgb, post_rgb]
        if diff_array is not None:
            diff_rgb = to_rgb(diff_array)
            diff_rgb = cv2.resize(diff_rgb, (w, h))
            panels.append(diff_rgb)

        return np.concatenate(panels, axis=1)

    def create_overlay(self, post_array: np.ndarray, change_mask: np.ndarray,
                        alpha: float = 0.45) -> np.ndarray:
        """Create red-highlight change overlay on post-disaster image."""
        import cv2

        def to_rgb(arr):
            if arr.ndim == 3 and arr.shape[0] <= 4:
                if arr.shape[0] >= 3:
                    rgb = arr[:3].transpose(1, 2, 0)
                else:
                    rgb = np.stack([arr[0]] * 3, axis=2)
            elif arr.ndim == 2:
                rgb = np.stack([arr] * 3, axis=2)
            else:
                rgb = arr
            vmin, vmax = float(rgb.min()), float(rgb.max())
            if vmax - vmin > 0:
                return ((rgb - vmin) / (vmax - vmin) * 255).astype(np.uint8)
            return np.zeros_like(rgb, dtype=np.uint8)

        rgb = to_rgb(post_array)
        h, w = rgb.shape[:2]
        mask_resized = cv2.resize(change_mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)

        overlay = rgb.copy()
        change_color = np.array([231, 76, 60], dtype=np.uint8)  # Bright Red
        changed = mask_resized == 1
        overlay[changed] = (overlay[changed] * (1 - alpha) + change_color * alpha).astype(np.uint8)

        return overlay

    def save_results(self, event_id: str, pre_image_id: int, post_image_id: int,
                     results: Dict[str, Any],
                     diff_image_path: str = "",
                     overlay_image_path: str = "") -> Optional[int]:
        """Save change detection results and verification status to database."""
        if not event_id:
            return None

        pre_id = pre_image_id if pre_image_id and pre_image_id > 0 else None
        post_id = post_image_id if post_image_id and post_image_id > 0 else None

        meta = {
            "threshold": results.get("threshold", 0.3),
            "verification_verdict": results.get("verification_verdict", "Unknown"),
            "verification_confidence": results.get("verification_confidence", 0.0),
            "severity_level": results.get("severity_level", "Unknown"),
            "change_type": results.get("change_type", "General Change"),
            "spatial_coherence": results.get("spatial_coherence", 0.0),
            "cluster_count": results.get("cluster_count", 0),
        }

        verif_status = f"{results.get('verification_verdict', 'AI Verified')} ({results.get('changed_percentage', 0):.1f}%)"

        return execute_insert(
            """INSERT INTO change_detection_results 
               (event_id, pre_image_id, post_image_id, difference_image_path, overlay_path,
                changed_area_percentage, changed_area_sqkm, detection_method, metadata_json, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                event_id,
                pre_id,
                post_id,
                diff_image_path,
                overlay_image_path,
                results.get("changed_percentage", 0),
                results.get("changed_area_sqkm", 0),
                results.get("method", "absolute"),
                json.dumps(meta),
                verif_status,
            )
        )

    def generate_demo_pair(self, event_id: str = "DEMO") -> Tuple[str, str]:
        """
        Generate realistic pre-disaster and post-disaster demo images (e.g., flood scenario)
        and save them to disk for testing and demonstration.
        Returns: (pre_image_path, post_image_path).
        """
        from PIL import Image, ImageDraw

        demo_dir = SATELLITE_DATA_DIR / "demo_change_detection"
        demo_dir.mkdir(parents=True, exist_ok=True)
        pre_path = demo_dir / f"demo_pre_{event_id}.png"
        post_path = demo_dir / f"demo_post_{event_id}.png"

        w, h = 512, 512

        # 1. Base pre-disaster terrain: Green landscape with narrow river
        pre_img = Image.new("RGB", (w, h), color=(85, 139, 47))  # Lush green
        draw_pre = ImageDraw.Draw(pre_img)

        # Draw some fields/urban grid
        for i in range(20, 240, 40):
            draw_pre.rectangle([i, 30, i + 30, 90], fill=(139, 115, 85))  # Bare fields
            draw_pre.rectangle([i, 110, i + 30, 160], fill=(120, 144, 156))  # Built structures

        # Normal river channel (blue curve)
        river_points = [(0, 220), (120, 240), (250, 260), (380, 270), (512, 280)]
        for i in range(len(river_points) - 1):
            draw_pre.line([river_points[i], river_points[i+1]], fill=(41, 128, 185), width=24)

        # 2. Post-disaster: River swollen, massive flood inundation zone
        post_img = pre_img.copy()
        draw_post = ImageDraw.Draw(post_img)

        # Inundation polygon (water overflow covers fields and settlement)
        flood_poly = [
            (0, 180), (140, 170), (280, 200), (450, 210), (512, 220),
            (512, 380), (390, 420), (240, 390), (110, 370), (0, 360)
        ]
        # Inundated murky flood water (dark blue/gray)
        draw_post.polygon(flood_poly, fill=(31, 78, 120))

        # Mud/debris edges around the flood
        debris_poly = [
            (0, 170), (150, 160), (290, 190), (460, 200), (512, 210),
            (512, 230), (440, 220), (270, 210), (130, 180), (0, 190)
        ]
        draw_post.polygon(debris_poly, fill=(110, 85, 60))

        pre_img.save(pre_path)
        post_img.save(post_path)

        return str(pre_path), str(post_path)

