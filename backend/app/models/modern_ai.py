from __future__ import annotations

import json
from typing import Any, Optional

import torch
import torch.nn as nn
from PIL import Image, ImageOps

from app.models.base import BaseAIDetector


class HuggingFaceModernDetector(BaseAIDetector):
    """
    Generalist "modern AI" detector backed by a HuggingFace image-classification
    transformer (SwinV2). It is used as the second stage of the detection cascade:
    the GAN-specialist gate first, then this model for images that the gate clears
    as real, so that modern diffusion-style generators can still be caught.

    The checkpoint lives under ``checkpoints/modern_ai/hf_model/`` as a standard
    HuggingFace save_pretrained() directory (config.json, preprocessor_config.json,
    model.safetensors). The label semantics inside the HF config
    (e.g. {"0": "artificial", "1": "real"}) are resolved dynamically and mapped
    back onto this project's fixed convention (0=authentic, 1=ai_generated).
    """

    model_id = "modern_ai"
    display_name = "Modern AI Detector (SwinV2)"
    architecture = "hf_ai_image_classifier"
    default_input_size = [256, 256]
    default_mean = [0.485, 0.456, 0.406]
    default_std = [0.229, 0.224, 0.225]
    explainability_supported = False
    explainability_method = None
    explainability_target_name = None

    AI_LABEL_HINTS = ("artificial", "ai", "fake", "generated", "synthetic", "deepfake")

    def __init__(self, checkpoint_dir, device) -> None:
        # Instance attributes must exist before BaseAIDetector.__init__ runs,
        # because it calls validate_checkpoint() immediately.
        self.hf_repo_id: str = ""
        self.hf_local_dir = None
        self._processor = None
        self.ai_label_index: int = 0
        super().__init__(checkpoint_dir, device)

    def validate_checkpoint(self) -> tuple[bool, str]:
        ok, status = super().validate_checkpoint()
        if not ok:
            return ok, status

        manifest_path = self.checkpoint_dir / "manifest.json"
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.status = "invalid_checkpoint"
            self.error_message = f"Failed to parse manifest.json: {exc}"
            return False, self.status

        self.hf_repo_id = str(raw.get("hf_repo_id", ""))
        local_dir = str(raw.get("local_dir", "hf_model"))
        self.hf_local_dir = self.checkpoint_dir / local_dir

        if not (self.hf_local_dir / "model.safetensors").exists():
            self.status = "model_not_configured"
            self.error_message = (
                f"HuggingFace weights not found at {self.hf_local_dir / 'model.safetensors'}."
            )
            return False, self.status
        if not (self.hf_local_dir / "config.json").exists():
            self.status = "invalid_checkpoint"
            self.error_message = (
                f"HuggingFace config.json not found at {self.hf_local_dir / 'config.json'}."
            )
            return False, self.status

        self.status = "ready"
        self.error_message = None
        return True, self.status

    def _resolve_ai_index(self) -> int:
        id2label = getattr(self.model.config, "id2label", {}) or {}
        for idx, label in id2label.items():
            low = str(label).lower()
            for hint in self.AI_LABEL_HINTS:
                if hint in low:
                    return int(idx)
        return 0

    def build_backbone(self, num_classes: int = 2) -> nn.Module:
        return self.load_model()

    def get_explainability_target(self) -> Optional[nn.Module]:
        return None

    def load_model(self) -> nn.Module:
        with self._lock:
            if self.model is not None:
                return self.model
            ok, status = self.validate_checkpoint()
            if not ok or self.hf_local_dir is None:
                raise RuntimeError(self.error_message or f"Model status: {status}")

            from transformers import AutoImageProcessor, AutoModelForImageClassification

            self._processor = AutoImageProcessor.from_pretrained(str(self.hf_local_dir))
            model = AutoModelForImageClassification.from_pretrained(str(self.hf_local_dir))
            self.model = model
            self.ai_label_index = self._resolve_ai_index()

            model.to(self.device)
            model.eval()
            self.status = "ready"
            return self.model

    def preprocess(self, image: Image.Image) -> tuple[torch.Tensor, dict[str, Any]]:
        self.load_model()
        oriented = ImageOps.exif_transpose(image).convert("RGB")
        orig_w, orig_h = oriented.size
        inputs = self._processor(images=oriented, return_tensors="pt")
        tensor = inputs["pixel_values"]

        m = self.manifest
        input_size = list(m.input_size) if m else self.default_input_size
        metadata = {
            "original_size": [orig_w, orig_h],
            "input_size": [int(input_size[0]), int(input_size[1])],
            "resize_strategy": m.resize_strategy if m else "hf_processor",
            "crop_box": [0, 0, orig_w, orig_h],
            "normalization_mean": list(m.normalization_mean) if m else self.default_mean,
            "normalization_std": list(m.normalization_std) if m else self.default_std,
            "exif_orientation_applied": True,
            "ai_label_index": self.ai_label_index,
        }
        return tensor, metadata

    def predict(self, tensor: torch.Tensor) -> dict[str, Any]:
        model = self.load_model()
        with self._lock:
            model.eval()
            with torch.no_grad():
                logits = model(pixel_values=tensor.to(self.device)).logits
                probs = torch.softmax(logits.float(), dim=-1)[0].detach().cpu().numpy()

        ai_idx = int(self.ai_label_index)
        auth_idx = 1 - ai_idx if ai_idx in (0, 1) else 0
        ai_p = float(probs[ai_idx])
        auth_p = float(probs[auth_idx])

        return {
            "raw_authentic_probability": auth_p,
            "raw_ai_probability": ai_p,
            "authentic_probability": auth_p,
            "ai_probability": ai_p,
            "calibration_status": "uncalibrated",
            "calibration_temperature": None,
        }
