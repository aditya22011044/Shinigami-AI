from __future__ import annotations

from typing import Optional

import torch.nn as nn
from torchvision.models import efficientnet_b0

from app.models.base import BaseAIDetector


class EfficientNetB0Detector(BaseAIDetector):
    model_id = "efficientnet_b0"
    display_name = "EfficientNet-B0"
    architecture = "efficientnet_b0"
    default_input_size = [224, 224]
    explainability_supported = True
    explainability_method = "Grad-CAM"
    explainability_target_name = "features[-1]"

    def build_backbone(self, num_classes: int = 2) -> nn.Module:
        model = efficientnet_b0(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = nn.Linear(in_features, num_classes)
        return model

    def get_explainability_target(self) -> Optional[nn.Module]:
        if self.model is None:
            return None
        return self.model.features[-1]
