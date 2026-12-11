from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import ArtifactRecord, ImageRecord
from app.models.registry import ModelRegistry, get_model_registry
from app.schemas.analysis import ExplainabilityResultSchema
from app.services.image_storage import get_image_file_path
from app.utils.security import compute_sha256_file, new_id


COLORMAP_LOOKUP = {
    "inferno": cv2.COLORMAP_INFERNO,
    "viridis": cv2.COLORMAP_VIRIDIS,
    "jet": cv2.COLORMAP_JET,
    "plasma": cv2.COLORMAP_PLASMA,
}


def _summarize_influential_regions(cam_full: np.ndarray) -> list[str]:
    """Describe spatial quadrants/center where normalized Grad-CAM activation is concentrated."""
    h, w = cam_full.shape
    if h == 0 or w == 0 or float(np.max(cam_full)) <= 1e-6:
        return ["No localized high-activation regions detected."]

    regions = {
        "upper-left": float(np.mean(cam_full[: h // 2, : w // 2])),
        "upper-right": float(np.mean(cam_full[: h // 2, w // 2 :])),
        "lower-left": float(np.mean(cam_full[h // 2 :, : w // 2])),
        "lower-right": float(np.mean(cam_full[h // 2 :, w // 2 :])),
        "central": float(np.mean(cam_full[h // 4 : (3 * h) // 4, w // 4 : (3 * w) // 4])),
    }
    sorted_regions = sorted(regions.items(), key=lambda x: x[1], reverse=True)
    top = [f"{name} region (mean normalized activation {val:.2f})" for name, val in sorted_regions[:2] if val > 0.15]
    return top or ["Diffuse activation spread across image without a dominant quadrant."]


def _map_cam_to_original(
    cam_small: np.ndarray,
    orig_w: int,
    orig_h: int,
    prep_meta: dict,
) -> np.ndarray:
    strategy = prep_meta.get("resize_strategy", "resize")
    if strategy == "resize_center_crop":
        left, top, right, bottom = prep_meta["crop_box"]
        crop_w = max(1, right - left)
        crop_h = max(1, bottom - top)
        cam_crop = cv2.resize(cam_small, (crop_w, crop_h), interpolation=cv2.INTER_CUBIC)
        full = np.zeros((orig_h, orig_w), dtype=np.float32)
        full[top:bottom, left:right] = cam_crop
        return np.clip(full, 0.0, 1.0)
    cam_full = cv2.resize(cam_small, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)
    return np.clip(cam_full, 0.0, 1.0)


def generate_gradcam_artifacts(
    image: ImageRecord,
    model_id: str,
    analysis_id: Optional[str],
    db: Session,
    target_class: str = "ai_generated",
    colormap_name: str = "inferno",
    overlay_opacity: float = 0.6,
    registry: Optional[ModelRegistry] = None,
    settings: Optional[Settings] = None,
) -> ExplainabilityResultSchema:
    settings = settings or get_settings()
    registry = registry or get_model_registry(settings)

    if not settings.ENABLE_GRADCAM:
        return ExplainabilityResultSchema(
            status="skipped",
            limitations=["Grad-CAM explainability is disabled in application settings."],
        )

    detector = registry.get(model_id)
    if detector is None or detector.status != "ready":
        return ExplainabilityResultSchema(
            status="skipped",
            limitations=["Grad-CAM skipped because the detection model is not configured or ready."],
        )

    if not detector.explainability_supported:
        return ExplainabilityResultSchema(
            status="unavailable",
            limitations=["Grad-CAM is not supported for the selected architecture."],
        )

    t0 = time.perf_counter()
    image_path = get_image_file_path(image, settings)
    try:
        with Image.open(image_path) as raw_img:
            oriented = ImageOps.exif_transpose(raw_img).convert("RGB")
            orig_w, orig_h = oriented.size
            orig_rgb = np.asarray(oriented, dtype=np.uint8)
            tensor, prep_meta = detector.preprocess(oriented)

        target_idx = 1 if target_class == "ai_generated" else 0
        cam_small = detector.generate_explanation_map(tensor, target_idx)
        if cam_small is None:
            return ExplainabilityResultSchema(
                status="unavailable",
                target_class=target_class,
                target_layer=detector.explainability_target_name,
                limitations=["Target layer produced an incompatible activation map shape for Grad-CAM."],
            )

        cam_full = _map_cam_to_original(cam_small, orig_w, orig_h, prep_meta)
        cam_uint8 = (cam_full * 255.0).clip(0, 255).astype(np.uint8)

        cmap = COLORMAP_LOOKUP.get(colormap_name.lower(), cv2.COLORMAP_INFERNO)
        heatmap_bgr = cv2.applyColorMap(cam_uint8, cmap)
        heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)

        alpha = float(np.clip(overlay_opacity, 0.0, 1.0))
        overlay_rgb = (orig_rgb.astype(np.float32) * (1.0 - alpha) + heatmap_rgb.astype(np.float32) * alpha)
        overlay_rgb = np.clip(overlay_rgb, 0, 255).astype(np.uint8)

        tag = analysis_id or new_id("gcam")
        heatmap_path = settings.heatmaps_dir / f"{tag}_{model_id}_heatmap.png"
        overlay_path = settings.overlays_dir / f"{tag}_{model_id}_overlay.png"
        Image.fromarray(heatmap_rgb).save(heatmap_path, format="PNG")
        Image.fromarray(overlay_rgb).save(overlay_path, format="PNG")

        hm_art_id = new_id("art")
        ov_art_id = new_id("art")
        db.add(
            ArtifactRecord(
                id=hm_art_id,
                analysis_id=analysis_id,
                image_id=image.id,
                artifact_type="gradcam_heatmap",
                storage_path=str(heatmap_path),
                mime_type="image/png",
                size_bytes=heatmap_path.stat().st_size,
                sha256=compute_sha256_file(heatmap_path),
            )
        )
        db.add(
            ArtifactRecord(
                id=ov_art_id,
                analysis_id=analysis_id,
                image_id=image.id,
                artifact_type="gradcam_overlay",
                storage_path=str(overlay_path),
                mime_type="image/png",
                size_bytes=overlay_path.stat().st_size,
                sha256=compute_sha256_file(overlay_path),
            )
        )
        db.commit()

        duration_ms = int((time.perf_counter() - t0) * 1000)
        regions = _summarize_influential_regions(cam_full)
        limitations = [
            "Grad-CAM visualizes coarse spatial gradient-weighted activations from the selected layer, not pixel-level forgery segmentation.",
            "Highlighted areas indicate regions influencing the classifier logit, not independent proof of synthetic manipulation.",
        ]
        if prep_meta.get("resize_strategy") == "resize_center_crop":
            limitations.append("Center-crop preprocessing was used; regions outside the central crop were excluded from model inference.")

        return ExplainabilityResultSchema(
            status="completed",
            method=detector.explainability_method or "Grad-CAM",
            target_class=target_class,
            target_layer=detector.explainability_target_name,
            heatmap_artifact_id=hm_art_id,
            overlay_artifact_id=ov_art_id,
            heatmap_url=f"/api/artifacts/{hm_art_id}",
            overlay_url=f"/api/artifacts/{ov_art_id}",
            original_dimensions=[orig_w, orig_h],
            model_input_dimensions=prep_meta.get("input_size"),
            colormap=colormap_name,
            overlay_opacity=alpha,
            generation_duration_ms=duration_ms,
            influential_regions=regions,
            limitations=limitations,
        )
    except Exception as exc:
        return ExplainabilityResultSchema(
            status="failed",
            target_class=target_class,
            target_layer=detector.explainability_target_name,
            error=f"Grad-CAM generation failed: {exc}",
        )
