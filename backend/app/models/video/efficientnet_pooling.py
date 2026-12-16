from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn
from torchvision.models import efficientnet_b0

from app.models.video.base import BaseVideoDetector


class EfficientNetTemporalPoolingModel(nn.Module):
    """EfficientNet-B0 frame encoder with masked temporal average pooling.

    Each frame of a clip is encoded independently through an ImageNet-style
    EfficientNet-B0 backbone. Frame embeddings are then averaged across the
    time dimension (respecting a validity mask for padded frames) and passed
    through a linear classifier to produce three-class logits.
    """

    def __init__(self, num_classes: int = 3, dropout: float = 0.2) -> None:
        super().__init__()
        backbone = efficientnet_b0(weights=None)
        self.features = backbone.features
        self.avgpool = backbone.avgpool
        self.feature_dim = int(backbone.classifier[1].in_features)
        self.dropout = nn.Dropout(dropout) if dropout and dropout > 0 else nn.Identity()
        self.classifier = nn.Linear(self.feature_dim, num_classes)

    def encode_frames(self, x: torch.Tensor) -> torch.Tensor:
        """Encode [B, T, 3, H, W] clips into per-frame features [B, T, C]."""
        b, t, c, h, w = x.shape
        flat = x.reshape(b * t, c, h, w)
        feats = self.features(flat)
        feats = self.avgpool(feats).flatten(1)
        return feats.view(b, t, self.feature_dim)

    def forward(
        self,
        x: torch.Tensor,
        valid_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        feats = self.encode_frames(x)  # [B, T, C]
        if valid_mask is None:
            pooled = feats.mean(dim=1)
        else:
            mask = valid_mask.to(feats.dtype).unsqueeze(-1)  # [B, T, 1]
            denom = mask.sum(dim=1).clamp(min=1e-6)
            pooled = (feats * mask).sum(dim=1) / denom
        return self.classifier(self.dropout(pooled))


class EfficientNetTemporalPoolingDetector(BaseVideoDetector):
    model_id = "efficientnet_temporal_pooling"
    display_name = "EfficientNet-B0 Temporal Pooling"
    architecture = "efficientnet_temporal_pooling"
    default_input_size = [224, 224]
    default_sequence_length = 16
    explainability_supported = True
    explainability_method = "Grad-CAM"
    explainability_target_name = "features[-1]"

    def build_model(self, num_classes: int = 3) -> nn.Module:
        dropout = 0.2
        if self.manifest is not None and self.manifest.dropout is not None:
            dropout = float(self.manifest.dropout)
        return EfficientNetTemporalPoolingModel(num_classes=num_classes, dropout=dropout)

    def get_explainability_target(self) -> Optional[nn.Module]:
        if self.model is None:
            return None
        return self.model.features[-1]

    def supports_sequence_mask(self) -> bool:
        return True
