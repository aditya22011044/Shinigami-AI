from __future__ import annotations

import math
from typing import Optional

import torch
import torch.nn as nn
from torchvision.models import vit_b_16

from app.models.base import BaseAIDetector


class ViTB16Detector(BaseAIDetector):
    model_id = "vit_b_16"
    display_name = "ViT-B/16"
    architecture = "vit_b_16"
    default_input_size = [224, 224]
    explainability_supported = True
    explainability_method = "Grad-CAM (Spatial Token Reshape)"
    explainability_target_name = "encoder.layers[-1].ln_1"

    def build_backbone(self, num_classes: int = 2) -> nn.Module:
        model = vit_b_16(weights=None)
        in_features = model.heads.head.in_features
        model.heads.head = nn.Linear(in_features, num_classes)
        return model

    def get_explainability_target(self) -> Optional[nn.Module]:
        if self.model is None:
            return None
        return self.model.encoder.layers[-1].ln_1

    def transform_activations_for_cam(self, tensor: torch.Tensor) -> Optional[torch.Tensor]:
        """Convert ViT token sequence (B, 1 + H*W, C) -> (B, C, H, W) excluding class token."""
        if tensor.ndim != 3 or tensor.shape[1] < 2:
            return None
        patch_tokens = tensor[:, 1:, :]
        n_patches = patch_tokens.shape[1]
        side = int(math.isqrt(n_patches))
        if side * side != n_patches:
            return None
        b, _, c = patch_tokens.shape
        return patch_tokens.reshape(b, side, side, c).permute(0, 3, 1, 2).contiguous()
