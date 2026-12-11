from __future__ import annotations

from typing import Optional

import torch.nn as nn
from torchvision.models import convnext_tiny

from app.models.base import BaseAIDetector


class ConvNeXtTinyDetector(BaseAIDetector):
    model_id = "convnext_tiny"
    display_name = "ConvNeXt-Tiny"
    architecture = "convnext_tiny"
    default_input_size = [224, 224]
    explainability_supported = True
    explainability_method = "Grad-CAM"
    explainability_target_name = "features[-1]"

    def build_backbone(self, num_classes: int = 2) -> nn.Module:
        model = convnext_tiny(weights=None)
        in_features = model.classifier[2].in_features
        model.classifier[2] = nn.Linear(in_features, num_classes)
        return model

    def get_explainability_target(self) -> Optional[nn.Module]:
        if self.model is None:
            return None
        return self.model.features[-1]
