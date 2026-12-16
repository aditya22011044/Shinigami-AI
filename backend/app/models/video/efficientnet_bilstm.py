from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn
from torchvision.models import efficientnet_b0

from app.models.video.base import BaseVideoDetector


class EfficientNetBiLSTMModel(nn.Module):
    """EfficientNet-B0 frame encoder followed by a bidirectional LSTM.

    Per-frame EfficientNet features are projected to a lower dimension,
    consumed by a (bidirectional) LSTM to model temporal dynamics, and the
    mask-pooled sequence representation is classified into three classes.
    """

    def __init__(
        self,
        num_classes: int = 3,
        feature_dim: int = 1280,
        projection_dim: int = 256,
        lstm_hidden_size: int = 256,
        lstm_layers: int = 2,
        bidirectional: bool = True,
        dropout: float = 0.3,
    ) -> None:
        super().__init__()
        backbone = efficientnet_b0(weights=None)
        self.features = backbone.features
        self.avgpool = backbone.avgpool
        self.feature_dim = int(backbone.classifier[1].in_features)

        self.projection = nn.Sequential(
            nn.Linear(self.feature_dim, projection_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout) if dropout and dropout > 0 else nn.Identity(),
        )
        self.lstm = nn.LSTM(
            input_size=projection_dim,
            hidden_size=lstm_hidden_size,
            num_layers=lstm_layers,
            batch_first=True,
            bidirectional=bidirectional,
            dropout=dropout if (lstm_layers > 1 and dropout and dropout > 0) else 0.0,
        )
        out_dim = lstm_hidden_size * (2 if bidirectional else 1)
        self.classifier = nn.Sequential(
            nn.Dropout(dropout) if dropout and dropout > 0 else nn.Identity(),
            nn.Linear(out_dim, num_classes),
        )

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
        projected = self.projection(feats)  # [B, T, P]
        sequence, _ = self.lstm(projected)  # [B, T, H*dir]
        if valid_mask is None:
            pooled = sequence.mean(dim=1)
        else:
            mask = valid_mask.to(sequence.dtype).unsqueeze(-1)  # [B, T, 1]
            denom = mask.sum(dim=1).clamp(min=1e-6)
            pooled = (sequence * mask).sum(dim=1) / denom
        return self.classifier(pooled)


class EfficientNetBiLSTMDetector(BaseVideoDetector):
    model_id = "efficientnet_bilstm"
    display_name = "EfficientNet-B0 + BiLSTM"
    architecture = "efficientnet_bilstm"
    default_input_size = [224, 224]
    default_sequence_length = 16
    explainability_supported = True
    explainability_method = "Grad-CAM"
    explainability_target_name = "features[-1]"

    def build_model(self, num_classes: int = 3) -> nn.Module:
        m = self.manifest
        return EfficientNetBiLSTMModel(
            num_classes=num_classes,
            feature_dim=int(m.feature_dimension) if (m and m.feature_dimension) else 1280,
            projection_dim=int(m.projection_dimension) if (m and m.projection_dimension) else 256,
            lstm_hidden_size=int(m.lstm_hidden_size) if (m and m.lstm_hidden_size) else 256,
            lstm_layers=int(m.lstm_layers) if (m and m.lstm_layers) else 2,
            bidirectional=bool(m.bidirectional) if (m and m.bidirectional is not None) else True,
            dropout=float(m.dropout) if (m and m.dropout is not None) else 0.3,
        )

    def get_explainability_target(self) -> Optional[nn.Module]:
        if self.model is None:
            return None
        return self.model.features[-1]

    def supports_sequence_mask(self) -> bool:
        return True
