from __future__ import annotations

import json
from typing import Optional

import torch
import torch.nn as nn

from app.models.video.base import (
    REQUIRED_VIDEO_CLASSES,
    BaseVideoDetector,
    VideoModelManifest,
)
from app.utils.security import compute_sha256_file


class VideoMAEDetector(BaseVideoDetector):
    """VideoMAE video classifier loaded from a HuggingFace ``save_pretrained`` directory.

    Unlike the CNN temporal models, VideoMAE is a transformer checkpoint that is
    exported as a directory (``config.json`` + ``model.safetensors``), mirroring the
    ``modern_ai`` image detector. The manifest points to that directory via the
    optional ``local_dir`` key (default ``hf_model``).
    """

    model_id = "videomae"
    display_name = "VideoMAE (Video Transformer)"
    architecture = "videomae"
    default_input_size = [224, 224]
    default_sequence_length = 16
    explainability_supported = False
    explainability_method = None
    explainability_target_name = None

    def __init__(self, checkpoint_dir, device) -> None:
        self.hf_local_dir = None
        super().__init__(checkpoint_dir, device)

    def supports_sequence_mask(self) -> bool:
        return False

    def validate_checkpoint(self) -> tuple[bool, str]:
        manifest_path = self.checkpoint_dir / "manifest.json"
        if not manifest_path.exists():
            self.manifest = None
            self.status = "model_not_configured"
            self.error_message = (
                f"No trained video checkpoint manifest found at {self.checkpoint_dir.name}/manifest.json. "
                "Export a trained VideoMAE checkpoint (save_pretrained) and manifest from the video notebook."
            )
            return False, self.status

        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.status = "invalid_checkpoint"
            self.error_message = f"Failed to parse video manifest.json: {exc}"
            return False, self.status

        arch = raw.get("architecture")
        if arch and arch != self.architecture:
            self.status = "unsupported_configuration"
            self.error_message = f"Manifest architecture '{arch}' does not match '{self.architecture}'."
            return False, self.status

        class_map = raw.get("class_to_index") or raw.get("class_to_idx")
        if not isinstance(class_map, dict) or any(c not in class_map for c in REQUIRED_VIDEO_CLASSES):
            self.status = "invalid_checkpoint"
            self.error_message = (
                "Video manifest class_to_index must explicitly map authentic/deepfake/ai_generated."
            )
            return False, self.status

        local_dir = str(raw.get("local_dir", "hf_model"))
        self.hf_local_dir = self.checkpoint_dir / local_dir
        weights_path = self.hf_local_dir / "model.safetensors"
        if not weights_path.exists():
            alt = self.hf_local_dir / "pytorch_model.bin"
            if alt.exists():
                weights_path = alt
        if not weights_path.exists():
            self.status = "model_not_configured"
            self.error_message = f"VideoMAE weights not found at {self.hf_local_dir}."
            return False, self.status
        if not (self.hf_local_dir / "config.json").exists():
            self.status = "invalid_checkpoint"
            self.error_message = f"VideoMAE config.json not found at {self.hf_local_dir / 'config.json'}."
            return False, self.status

        expected_sha = raw.get("sha256", "")
        if expected_sha:
            actual_sha = compute_sha256_file(weights_path)
            if actual_sha.lower() != str(expected_sha).lower():
                self.status = "invalid_checkpoint"
                self.error_message = "VideoMAE checkpoint SHA-256 verification failed."
                return False, self.status

        self.manifest = VideoModelManifest(
            model_id=raw.get("model_id", self.model_id),
            display_name=raw.get("display_name", self.display_name),
            architecture=arch or self.architecture,
            model_version=str(raw.get("model_version", raw.get("version", "1.0.0"))),
            checkpoint_filename=weights_path.name,
            sha256=expected_sha or compute_sha256_file(weights_path),
            media_type=raw.get("media_type", "video"),
            num_classes=int(raw.get("num_classes", self.num_classes)),
            class_to_index=dict(class_map),
            input_size=list(raw.get("input_size", self.default_input_size)),
            sequence_length=int(raw.get("sequence_length", self.default_sequence_length)),
            frame_stride=int(raw.get("frame_stride", 2)),
            sampling_strategy=str(raw.get("sampling_strategy", "temporal_clips")),
            normalization_mean=list(raw.get("normalization_mean", self.default_mean)),
            normalization_std=list(raw.get("normalization_std", self.default_std)),
            feature_dimension=raw.get("feature_dimension"),
            aggregation=str(raw.get("aggregation", "clip_logits")),
            calibration_temperature=raw.get("calibration_temperature"),
            decision_thresholds=dict(
                raw.get("decision_thresholds", {"min_class_score": 0.75, "min_class_margin": 0.15})
            ),
            dataset_info=raw.get("dataset_info"),
            validation_metrics=raw.get("validation_metrics"),
            test_metrics=raw.get("test_metrics"),
            limitations=list(raw.get("limitations", [])),
            explainability_supported=False,
            explainability_method=None,
            explainability_target_name=None,
        )
        self.status = "ready"
        self.error_message = None
        return True, self.status

    def build_model(self, num_classes: int = 3) -> nn.Module:
        raise NotImplementedError(
            "VideoMAE is loaded from a HuggingFace save_pretrained directory via load_model()."
        )

    def load_model(self) -> nn.Module:
        with self._lock:
            if self.model is not None:
                return self.model
            ok, status = self.validate_checkpoint()
            if not ok or self.hf_local_dir is None:
                raise RuntimeError(self.error_message or f"Model status: {status}")

            from transformers import VideoMAEForVideoClassification

            model = VideoMAEForVideoClassification.from_pretrained(str(self.hf_local_dir))
            model.to(self.device)
            model.eval()
            self.model = model
            self.status = "ready"
            return self.model

    def get_explainability_target(self) -> Optional[nn.Module]:
        return None
