from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
import torch

from app.config import Settings, get_settings
from app.models.video.base import BaseVideoDetector
from app.services.video_frames import SampledClip
from app.utils.security import compute_sha256_file, new_id

EXPLAINABILITY_BANNER = (
    "Highlighted regions indicate where the model's decision was most influenced. "
    "They do not independently establish that the corresponding content was manipulated or AI-generated."
)


def _artifact(artifact_type: str, path: Path) -> dict[str, Any]:
    return {
        "artifact_type": artifact_type,
        "storage_path": str(path),
        "mime_type": "image/png",
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "sha256": compute_sha256_file(path) if path.exists() else "",
    }


def save_frame_image(frame: np.ndarray, out_path: Path) -> dict[str, Any]:
    bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(out_path), bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    return {
        "artifact_type": "frame_image",
        "storage_path": str(out_path),
        "mime_type": "image/jpeg",
        "size_bytes": out_path.stat().st_size if out_path.exists() else 0,
        "sha256": compute_sha256_file(out_path) if out_path.exists() else "",
    }


def build_overlay(
    frame: np.ndarray,
    cam: np.ndarray,
    out_heatmap: Path,
    out_overlay: Path,
    opacity: float = 0.6,
) -> tuple[dict[str, Any], dict[str, Any]]:
    h, w = frame.shape[:2]
    cam_resized = cv2.resize(cam.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    cam_norm = np.clip(cam_resized, 0.0, 1.0)
    heatmap = cv2.applyColorMap((cam_norm * 255).astype(np.uint8), cv2.COLORMAP_JET)
    cv2.imwrite(str(out_heatmap), heatmap)

    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    overlay = cv2.addWeighted(frame_bgr, 1.0 - opacity, heatmap, opacity, 0)
    cv2.imwrite(str(out_overlay), overlay)
    return _artifact("heatmap", out_heatmap), _artifact("overlay", out_overlay)


def generate_frame_explanations(
    detector: BaseVideoDetector,
    clips: list[SampledClip],
    target_class: Optional[str],
    *,
    settings: Optional[Settings] = None,
    investigation_id: str,
    max_frames: int = 8,
    opacity: float = 0.6,
) -> dict[str, Any]:
    """Produce Grad-CAM heatmaps/overlays for a spread of frames across the video."""
    settings = settings or get_settings()
    if not detector.ready or not detector.explainability_supported:
        return {
            "status": "unavailable",
            "method": "Grad-CAM",
            "target_layer": None,
            "available_frames": 0,
            "frames": [],
            "artifacts": [],
            "limitations": [],
            "warning_banner": EXPLAINABILITY_BANNER,
            "error": None if detector.ready else "model_not_configured",
        }

    info = detector.get_model_info()
    classes = info.supported_classes or ["authentic", "deepfake", "ai_generated"]
    class_to_index = info.class_to_index or {c: i for i, c in enumerate(classes)}
    if target_class not in class_to_index:
        target_class = classes[0]
    target_idx = int(class_to_index.get(target_class, 0))

    if not clips:
        return {
            "status": "skipped",
            "method": "Grad-CAM",
            "target_layer": detector.explainability_target_name,
            "available_frames": 0,
            "frames": [],
            "artifacts": [],
            "limitations": [],
            "warning_banner": EXPLAINABILITY_BANNER,
            "error": None,
        }

    step = max(1, len(clips) // max(1, max_frames))
    selected = [clips[i] for i in range(0, len(clips), step)][:max_frames]

    frame_entries: list[dict[str, Any]] = []
    artifacts: list[dict[str, Any]] = []

    for clip in selected:
        if not clip.frames:
            continue
        clip_tensor, _ = detector.preprocess_frames(clip.frames)
        valid_mask = torch.tensor([clip.valid_mask], dtype=torch.float32)
        cam = detector.generate_explanation_map(clip_tensor, target_idx, frame_index=0, valid_mask=valid_mask)
        if cam is None:
            continue

        frame_id = new_id("vframe")
        frame = clip.frames[0]
        frame_path = settings.video_frames_dir / f"{investigation_id}_{frame_id}.jpg"
        frame_artifact = save_frame_image(frame, frame_path)
        frame_artifact["artifact_type"] = "frame_image"

        heatmap_path = settings.video_heatmaps_dir / f"{investigation_id}_{frame_id}_heatmap.png"
        overlay_path = settings.video_overlays_dir / f"{investigation_id}_{frame_id}_overlay.png"
        heatmap_artifact, overlay_artifact = build_overlay(frame, cam, heatmap_path, overlay_path, opacity)
        artifacts.extend([frame_artifact, heatmap_artifact, overlay_artifact])

        frame_entries.append(
            {
                "frame_index": clip.frame_indices[0] if clip.frame_indices else 0,
                "timestamp": clip.start_timestamp,
                "target_class": target_class,
                "target_layer": detector.explainability_target_name,
                "frame_url": f"/api/video/artifacts/{Path(frame_path).name}",
                "heatmap_url": f"/api/video/artifacts/{Path(heatmap_path).name}",
                "overlay_url": f"/api/video/artifacts/{Path(overlay_path).name}",
                "artifacts": [frame_artifact, heatmap_artifact, overlay_artifact],
            }
        )

    if not frame_entries:
        return {
            "status": "failed",
            "method": "Grad-CAM",
            "target_layer": detector.explainability_target_name,
            "available_frames": 0,
            "frames": [],
            "artifacts": [],
            "limitations": ["Grad-CAM could not be computed for any sampled frame."],
            "warning_banner": EXPLAINABILITY_BANNER,
            "error": "gradcam_failed",
        }

    return {
        "status": "completed",
        "method": "Grad-CAM",
        "target_layer": detector.explainability_target_name,
        "available_frames": len(frame_entries),
        "frames": frame_entries,
        "artifacts": artifacts,
        "limitations": [
            "Grad-CAM localizes model attention, which may reflect low-level compression or texture cues "
            "rather than semantic manipulation.",
        ],
        "warning_banner": EXPLAINABILITY_BANNER,
        "error": None,
    }
