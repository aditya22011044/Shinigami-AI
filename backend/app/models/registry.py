from __future__ import annotations

from pathlib import Path
from typing import Optional

import torch

from app.config import Settings, get_settings
from app.models.base import BaseAIDetector
from app.models.convnext import ConvNeXtTinyDetector
from app.models.efficientnet import EfficientNetB0Detector
from app.models.modern_ai import HuggingFaceModernDetector
from app.models.vit import ViTB16Detector
from app.schemas.common import ModelInfoResponse


def resolve_torch_device(device_pref: str = "auto") -> torch.device:
    pref = (device_pref or "auto").lower()
    if pref == "cuda" and torch.cuda.is_available():
        return torch.device("cuda")
    if pref == "auto" and torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


class ModelRegistry:
    """Centralized registry for AI-generated image detection architectures."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.device = resolve_torch_device(self.settings.MODEL_DEVICE)
        self._detectors: dict[str, BaseAIDetector] = {}
        self.refresh()

    def refresh(self) -> None:
        ckpt_root = self.settings.checkpoint_path
        self.device = resolve_torch_device(self.settings.MODEL_DEVICE)
        self._detectors = {
            "efficientnet_b0": EfficientNetB0Detector(ckpt_root / "efficientnet", self.device),
            "convnext_tiny": ConvNeXtTinyDetector(ckpt_root / "convnext", self.device),
            "vit_b_16": ViTB16Detector(ckpt_root / "vit", self.device),
            "modern_ai": HuggingFaceModernDetector(ckpt_root / "modern_ai", self.device),
        }

    def get(self, model_id: str) -> Optional[BaseAIDetector]:
        return self._detectors.get(model_id)

    def list_models(self) -> list[ModelInfoResponse]:
        return [det.get_model_info() for det in self._detectors.values()]

    def get_model_info(self, model_id: str) -> Optional[ModelInfoResponse]:
        det = self.get(model_id)
        return det.get_model_info() if det else None

    def configured_count(self) -> int:
        return sum(1 for det in self._detectors.values() if det.status == "ready")

    def summary_status(self) -> str:
        count = self.configured_count()
        if count == len(self._detectors):
            return "all_models_ready"
        if count > 0:
            return f"{count}_of_{len(self._detectors)}_configured"
        return "no_checkpoints_configured"


_registry_singleton: Optional[ModelRegistry] = None


def get_model_registry(settings: Optional[Settings] = None) -> ModelRegistry:
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = ModelRegistry(settings=settings)
    return _registry_singleton
