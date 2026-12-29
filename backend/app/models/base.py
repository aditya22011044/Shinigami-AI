from __future__ import annotations

import json
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

from app.schemas.common import ModelInfoResponse
from app.services.preprocessing import preprocess_image_for_model
from app.utils.security import compute_sha256_file


@dataclass
class ModelManifest:
    model_id: str
    display_name: str
    architecture: str
    model_version: str
    checkpoint_filename: str
    sha256: str
    input_size: list[int] = field(default_factory=lambda: [224, 224])
    resize_strategy: str = "resize"
    normalization_mean: list[float] = field(default_factory=lambda: [0.485, 0.456, 0.406])
    normalization_std: list[float] = field(default_factory=lambda: [0.229, 0.224, 0.225])
    class_to_idx: dict[str, int] = field(default_factory=lambda: {"authentic": 0, "ai_generated": 1})
    calibration_temperature: Optional[float] = None
    decision_thresholds: dict[str, float] = field(
        default_factory=lambda: {"authentic": 0.25, "ai_generated": 0.75}
    )
    dataset_info: Optional[dict[str, Any]] = None
    validation_metrics: Optional[dict[str, Any]] = None
    test_metrics: Optional[dict[str, Any]] = None
    limitations: list[str] = field(default_factory=list)


class BaseAIDetector(ABC):
    """Common interface for EfficientNet-B0, ConvNeXt-Tiny, and ViT-B/16 detectors."""

    model_id: str
    display_name: str
    architecture: str
    default_input_size: list[int] = [224, 224]
    default_mean: list[float] = [0.485, 0.456, 0.406]
    default_std: list[float] = [0.229, 0.224, 0.225]
    explainability_supported: bool = True
    explainability_method: Optional[str] = "Grad-CAM"
    explainability_target_name: Optional[str] = None

    def __init__(self, checkpoint_dir: Path, device: torch.device) -> None:
        self.checkpoint_dir = checkpoint_dir
        self.device = device
        self.manifest: Optional[ModelManifest] = None
        self.model: Optional[nn.Module] = None
        self.status: str = "model_not_configured"
        self.error_message: Optional[str] = None
        self._lock = threading.Lock()
        self.validate_checkpoint()

    @abstractmethod
    def build_backbone(self, num_classes: int = 2) -> nn.Module:
        """Instantiate backbone with binary classification head (without downloading weights)."""

    @abstractmethod
    def get_explainability_target(self) -> Optional[nn.Module]:
        """Return target nn.Module layer for Grad-CAM, or None if unavailable."""

    def transform_activations_for_cam(self, tensor: torch.Tensor) -> Optional[torch.Tensor]:
        """Reshape 3D transformer token activations (B, N, C) -> (B, C, H, W) if needed."""
        if tensor.ndim == 4:
            return tensor
        return None

    def validate_checkpoint(self) -> tuple[bool, str]:
        manifest_path = self.checkpoint_dir / "manifest.json"
        if not manifest_path.exists():
            self.manifest = None
            self.status = "model_not_configured"
            self.error_message = (
                f"No trained checkpoint manifest found at {manifest_path.name}. "
                "Export a trained checkpoint and manifest.json from the training notebooks."
            )
            return False, self.status

        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.status = "invalid_checkpoint"
            self.error_message = f"Failed to parse manifest.json: {exc}"
            return False, self.status

        arch = raw.get("architecture")
        if arch != self.architecture:
            self.status = "unsupported_configuration"
            self.error_message = (
                f"Manifest architecture '{arch}' does not match '{self.architecture}'."
            )
            return False, self.status

        class_map = raw.get("class_to_idx")
        if not isinstance(class_map, dict) or class_map.get("authentic") != 0 or class_map.get("ai_generated") != 1:
            self.status = "invalid_checkpoint"
            self.error_message = (
                "Manifest class_to_idx must explicitly map {'authentic': 0, 'ai_generated': 1}."
            )
            return False, self.status

        ckpt_filename = raw.get("checkpoint_filename", "")
        ckpt_path = self.checkpoint_dir / ckpt_filename
        if not ckpt_filename or not ckpt_path.exists() or not ckpt_path.is_file():
            self.status = "model_not_configured"
            self.error_message = f"Checkpoint file '{ckpt_filename}' is missing."
            return False, self.status

        # Store the expected digest from the manifest and defer hashing the
        # (potentially very large) checkpoint until the model is first loaded,
        # so registry construction / startup stays fast. Integrity is still
        # enforced in load_model() before any weights are used.
        expected_sha = raw.get("sha256", "")

        self.manifest = ModelManifest(
            model_id=raw.get("model_id", self.model_id),
            display_name=raw.get("display_name", self.display_name),
            architecture=arch,
            model_version=str(raw.get("model_version", "1.0.0")),
            checkpoint_filename=ckpt_filename,
            sha256=expected_sha,
            input_size=list(raw.get("input_size", self.default_input_size)),
            resize_strategy=str(raw.get("resize_strategy", "resize")),
            normalization_mean=list(raw.get("normalization_mean", self.default_mean)),
            normalization_std=list(raw.get("normalization_std", self.default_std)),
            class_to_idx=class_map,
            calibration_temperature=raw.get("calibration_temperature"),
            decision_thresholds=dict(
                raw.get("decision_thresholds", {"authentic": 0.25, "ai_generated": 0.75})
            ),
            dataset_info=raw.get("dataset_info"),
            validation_metrics=raw.get("validation_metrics"),
            test_metrics=raw.get("test_metrics"),
            limitations=list(raw.get("limitations", [])),
        )
        self.status = "ready"
        self.error_message = None
        return True, self.status

    def load_model(self) -> nn.Module:
        with self._lock:
            if self.model is not None:
                return self.model
            ok, status = self.validate_checkpoint()
            if not ok or self.manifest is None:
                raise RuntimeError(self.error_message or f"Model status: {status}")

            ckpt_path = self.checkpoint_dir / self.manifest.checkpoint_filename
            if self.manifest.sha256:
                actual_sha = compute_sha256_file(ckpt_path)
                if actual_sha.lower() != self.manifest.sha256.lower():
                    self.status = "invalid_checkpoint"
                    self.error_message = "Checkpoint SHA-256 verification failed."
                    raise RuntimeError(self.error_message)
            model = self.build_backbone(num_classes=2)

            if ckpt_path.suffix.lower() == ".safetensors":
                from safetensors.torch import load_file

                state_dict = load_file(str(ckpt_path), device="cpu")
            else:
                # Safe loading: weights_only=True rejects arbitrary pickled code objects
                loaded = torch.load(str(ckpt_path), map_location="cpu", weights_only=True)
                if isinstance(loaded, dict) and "state_dict" in loaded:
                    state_dict = loaded["state_dict"]
                elif isinstance(loaded, dict) and "model_state_dict" in loaded:
                    state_dict = loaded["model_state_dict"]
                elif isinstance(loaded, dict):
                    state_dict = loaded
                else:
                    raise RuntimeError("Unsupported checkpoint format; expected state_dict mapping.")

            model.load_state_dict(state_dict, strict=True)
            model.to(self.device)
            model.eval()
            self.model = model
            self.status = "ready"
            return self.model

    def preprocess(self, image: Image.Image) -> tuple[torch.Tensor, dict[str, Any]]:
        m = self.manifest
        input_size = tuple(m.input_size) if m else tuple(self.default_input_size)
        mean = m.normalization_mean if m else self.default_mean
        std = m.normalization_std if m else self.default_std
        strategy = m.resize_strategy if m else "resize"
        return preprocess_image_for_model(
            image=image,
            input_size=(int(input_size[0]), int(input_size[1])),
            mean=mean,
            std=std,
            resize_strategy=strategy,
        )

    def predict(self, tensor: torch.Tensor) -> dict[str, Any]:
        model = self.load_model()
        with self._lock:
            model.eval()
            with torch.no_grad():
                x = tensor.to(self.device)
                logits = model(x)
                raw_probs = torch.softmax(logits, dim=-1)[0].detach().cpu().numpy()

                temp = self.manifest.calibration_temperature if self.manifest else None
                if temp is not None and temp > 0:
                    cal_logits = logits / float(temp)
                    cal_probs = torch.softmax(cal_logits, dim=-1)[0].detach().cpu().numpy()
                    cal_status = f"temperature_scaled (T={round(float(temp), 4)})"
                else:
                    cal_probs = raw_probs
                    cal_status = "uncalibrated"

        return {
            "raw_authentic_probability": float(raw_probs[0]),
            "raw_ai_probability": float(raw_probs[1]),
            "authentic_probability": float(cal_probs[0]),
            "ai_probability": float(cal_probs[1]),
            "calibration_status": cal_status,
            "calibration_temperature": float(temp) if temp is not None else None,
        }

    def generate_explanation_map(
        self,
        tensor: torch.Tensor,
        target_class_idx: int,
    ) -> Optional[np.ndarray]:
        """Compute normalized [0,1] Grad-CAM activation map in model input space."""
        if not self.explainability_supported:
            return None
        model = self.load_model()
        target_layer = self.get_explainability_target()
        if target_layer is None:
            return None

        activations: list[torch.Tensor] = []
        gradients: list[torch.Tensor] = []

        def fwd_hook(_module, _inp, out):
            activations.append(out.detach() if False else out)

        def bwd_hook(_module, _grad_in, grad_out):
            gradients.append(grad_out[0])

        with self._lock:
            model.eval()
            h_fwd = target_layer.register_forward_hook(fwd_hook)
            h_bwd = target_layer.register_full_backward_hook(bwd_hook)
            try:
                x = tensor.to(self.device).requires_grad_(True)
                model.zero_grad(set_to_none=True)
                logits = model(x)
                score = logits[0, target_class_idx]
                score.backward()

                if not activations or not gradients:
                    return None

                act = activations[0]
                grad = gradients[0]

                if act.ndim == 3:
                    act = self.transform_activations_for_cam(act)
                    grad = self.transform_activations_for_cam(grad)
                    if act is None or grad is None:
                        return None

                if act.ndim != 4 or grad.ndim != 4:
                    return None

                weights = torch.mean(grad, dim=(2, 3), keepdim=True)
                cam = torch.sum(weights * act, dim=1, keepdim=False)
                cam = torch.relu(cam)[0].detach().cpu().numpy()

                max_v = float(np.max(cam))
                min_v = float(np.min(cam))
                if max_v - min_v > 1e-8:
                    cam = (cam - min_v) / (max_v - min_v)
                else:
                    cam = np.zeros_like(cam, dtype=np.float32)
                return cam.astype(np.float32)
            finally:
                h_fwd.remove()
                h_bwd.remove()
                model.zero_grad(set_to_none=True)

    def get_model_info(self) -> ModelInfoResponse:
        m = self.manifest
        default_limitations = [
            "Binary classifier trained on a finite dataset; generalization to unseen generators or heavy post-processing is not guaranteed.",
            "Outputs represent model probability estimates, not proof of real-world authenticity or provenance.",
        ]
        if m and m.limitations:
            limitations = m.limitations
        else:
            limitations = default_limitations

        eval_metrics = None
        if m:
            if m.test_metrics or m.validation_metrics:
                eval_metrics = {
                    "validation": m.validation_metrics,
                    "test": m.test_metrics,
                }

        return ModelInfoResponse(
            model_id=self.model_id,
            display_name=m.display_name if m else self.display_name,
            architecture=self.architecture,
            model_version=m.model_version if m else "unconfigured",
            status=self.status,  # type: ignore[arg-type]
            checkpoint_available=self.status == "ready",
            checkpoint_sha256=m.sha256 if m else None,
            input_size=m.input_size if m else self.default_input_size,
            normalization_mean=m.normalization_mean if m else self.default_mean,
            normalization_std=m.normalization_std if m else self.default_std,
            class_mapping={"0": "authentic", "1": "ai_generated"},
            calibration_status=(
                f"temperature_scaled (T={round(float(m.calibration_temperature), 4)})"
                if (m and m.calibration_temperature)
                else "uncalibrated"
            ),
            calibration_temperature=m.calibration_temperature if m else None,
            decision_thresholds=m.decision_thresholds
            if m
            else {"authentic": 0.25, "ai_generated": 0.75},
            dataset_info=m.dataset_info if m else None,
            evaluation_metrics=eval_metrics,
            explainability_supported=self.explainability_supported,
            explainability_method=self.explainability_method,
            explainability_target_layer=self.explainability_target_name,
            device=str(self.device),
            limitations=limitations,
            error_message=self.error_message,
        )
