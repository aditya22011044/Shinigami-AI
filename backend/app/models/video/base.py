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

from app.schemas.video import VideoModelInfoResponse
from app.services.preprocessing import preprocess_image_for_model
from app.utils.security import compute_sha256_file

REQUIRED_VIDEO_CLASSES = ["authentic", "deepfake", "ai_generated"]


@dataclass
class VideoModelManifest:
    """Contract describing a trained video classifier checkpoint."""

    model_id: str
    display_name: str
    architecture: str
    model_version: str = "1.0.0"
    checkpoint_filename: str = ""
    sha256: str = ""
    media_type: str = "video"
    num_classes: int = 3
    class_to_index: dict[str, int] = field(
        default_factory=lambda: {"authentic": 0, "deepfake": 1, "ai_generated": 2}
    )
    input_size: list[int] = field(default_factory=lambda: [224, 224])
    sequence_length: int = 16
    frame_stride: int = 2
    sampling_strategy: str = "temporal_clips"
    normalization_mean: list[float] = field(default_factory=lambda: [0.485, 0.456, 0.406])
    normalization_std: list[float] = field(default_factory=lambda: [0.229, 0.224, 0.225])
    feature_dimension: Optional[int] = None
    projection_dimension: Optional[int] = None
    lstm_hidden_size: Optional[int] = None
    lstm_layers: Optional[int] = None
    bidirectional: Optional[bool] = None
    dropout: Optional[float] = None
    aggregation: str = "mean_logits"
    calibration_temperature: Optional[float] = None
    decision_thresholds: dict[str, float] = field(
        default_factory=lambda: {"min_class_score": 0.75, "min_class_margin": 0.15}
    )
    dataset_info: Optional[dict[str, Any]] = None
    validation_metrics: Optional[dict[str, Any]] = None
    test_metrics: Optional[dict[str, Any]] = None
    limitations: list[str] = field(default_factory=list)
    explainability_supported: bool = True
    explainability_method: Optional[str] = "Grad-CAM"
    explainability_target_name: Optional[str] = None

    @property
    def ordered_classes(self) -> list[str]:
        return [c for c, _ in sorted(self.class_to_index.items(), key=lambda kv: kv[1])]


class BaseVideoDetector(ABC):
    """Common interface for video authenticity classifiers.

    The public contract mirrors :class:`app.models.base.BaseAIDetector` so the
    video registry can be consumed uniformly by the API and agent layers.
    """

    model_id: str = "video_base"
    display_name: str = "Video Model"
    architecture: str = "video_base"
    media_type: str = "video"
    num_classes: int = 3
    default_input_size: list[int] = [224, 224]
    default_mean: list[float] = [0.485, 0.456, 0.406]
    default_std: list[float] = [0.229, 0.224, 0.225]
    default_sequence_length: int = 16
    explainability_supported: bool = True
    explainability_method: Optional[str] = "Grad-CAM"
    explainability_target_name: Optional[str] = None

    def __init__(self, checkpoint_dir: Path, device: torch.device) -> None:
        self.checkpoint_dir = Path(checkpoint_dir)
        self.device = device
        self.manifest: Optional[VideoModelManifest] = None
        self.model: Optional[nn.Module] = None
        self.status: str = "model_not_configured"
        self.error_message: Optional[str] = None
        self._lock = threading.Lock()
        self.validate_checkpoint()

    # -- required overrides -------------------------------------------------
    @abstractmethod
    def build_model(self, num_classes: int) -> nn.Module:
        """Instantiate the architecture without downloading pretrained weights."""

    def get_explainability_target(self) -> Optional[nn.Module]:
        return None

    def supports_sequence_mask(self) -> bool:
        """Whether forward() accepts a valid-frame mask argument."""
        return True

    # -- checkpoint handling ------------------------------------------------
    def validate_checkpoint(self) -> tuple[bool, str]:
        manifest_path = self.checkpoint_dir / "manifest.json"
        if not manifest_path.exists():
            self.manifest = None
            self.status = "model_not_configured"
            self.error_message = (
                f"No trained video checkpoint manifest found at {self.checkpoint_dir.name}/manifest.json. "
                "Export a trained video checkpoint and manifest from the video training notebook."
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

        ckpt_filename = raw.get("checkpoint_filename") or raw.get("checkpoint_file", "")
        ckpt_path = self.checkpoint_dir / ckpt_filename
        if not ckpt_filename or not ckpt_path.exists() or not ckpt_path.is_file():
            self.status = "model_not_configured"
            self.error_message = f"Video checkpoint file '{ckpt_filename}' is missing."
            return False, self.status

        # Defer checkpoint hashing until the model is first loaded so startup
        # stays fast; integrity is enforced in load_model() before use.
        expected_sha = raw.get("sha256", "")

        self.manifest = VideoModelManifest(
            model_id=raw.get("model_id", self.model_id),
            display_name=raw.get("display_name", self.display_name),
            architecture=arch or self.architecture,
            model_version=str(raw.get("model_version", raw.get("version", "1.0.0"))),
            checkpoint_filename=ckpt_filename,
            sha256=str(expected_sha),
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
            projection_dimension=raw.get("projection_dimension"),
            lstm_hidden_size=raw.get("lstm_hidden_size"),
            lstm_layers=raw.get("lstm_layers"),
            bidirectional=raw.get("bidirectional"),
            dropout=raw.get("dropout"),
            aggregation=str(raw.get("aggregation", "mean_logits")),
            calibration_temperature=raw.get("calibration_temperature"),
            decision_thresholds=dict(
                raw.get("decision_thresholds", {"min_class_score": 0.75, "min_class_margin": 0.15})
            ),
            dataset_info=raw.get("dataset_info"),
            validation_metrics=raw.get("validation_metrics"),
            test_metrics=raw.get("test_metrics"),
            limitations=list(raw.get("limitations", [])),
            explainability_supported=bool(raw.get("explainability_supported", self.explainability_supported)),
            explainability_method=raw.get("explainability_method", self.explainability_method),
            explainability_target_name=raw.get("explainability_target_name", self.explainability_target_name),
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
                    self.error_message = "Video checkpoint SHA-256 verification failed."
                    raise RuntimeError(self.error_message)
            model = self.build_model(num_classes=self.manifest.num_classes)

            if ckpt_path.suffix.lower() == ".safetensors":
                from safetensors.torch import load_file

                state_dict = load_file(str(ckpt_path), device="cpu")
            else:
                loaded = torch.load(str(ckpt_path), map_location="cpu", weights_only=True)
                if isinstance(loaded, dict) and "state_dict" in loaded:
                    state_dict = loaded["state_dict"]
                elif isinstance(loaded, dict) and "model_state_dict" in loaded:
                    state_dict = loaded["model_state_dict"]
                elif isinstance(loaded, dict):
                    state_dict = loaded
                else:
                    raise RuntimeError("Unsupported video checkpoint format.")

            model.load_state_dict(state_dict, strict=True)
            model.to(self.device)
            model.eval()
            self.model = model
            self.status = "ready"
            return self.model

    # -- preprocessing ------------------------------------------------------
    def preprocess_frames(self, frames: list[np.ndarray]) -> tuple[torch.Tensor, dict[str, Any]]:
        """Convert a list of RGB numpy frames into a normalized clip tensor [1, T, 3, H, W]."""
        m = self.manifest
        input_size = tuple(m.input_size) if m else tuple(self.default_input_size)
        mean = m.normalization_mean if m else self.default_mean
        std = m.normalization_std if m else self.default_std

        tensors: list[torch.Tensor] = []
        meta: dict[str, Any] = {}
        for frame in frames:
            pil = Image.fromarray(frame.astype(np.uint8))
            t, meta = preprocess_image_for_model(
                image=pil,
                input_size=(int(input_size[0]), int(input_size[1])),
                mean=mean,
                std=std,
                resize_strategy="resize",
            )
            tensors.append(t[0])
        if not tensors:
            raise ValueError("No frames supplied for video preprocessing.")
        clip = torch.stack(tensors, dim=0).unsqueeze(0)  # [1, T, 3, H, W]
        return clip, meta

    # -- inference ----------------------------------------------------------
    @staticmethod
    def _extract_logits(output: Any) -> torch.Tensor:
        """Normalize model output to a logits tensor (supports HF ModelOutput objects)."""
        if isinstance(output, torch.Tensor):
            return output
        logits = getattr(output, "logits", None)
        if logits is not None:
            return logits
        if isinstance(output, (tuple, list)) and output:
            return output[0]
        raise TypeError("Video model output does not expose logits.")

    def predict_clip(
        self,
        clip_tensor: torch.Tensor,
        valid_mask: Optional[torch.Tensor] = None,
    ) -> dict[str, Any]:
        model = self.load_model()
        assert self.manifest is not None
        with self._lock:
            model.eval()
            with torch.no_grad():
                x = clip_tensor.to(self.device)
                if valid_mask is not None and self.supports_sequence_mask():
                    logits = self._extract_logits(model(x, valid_mask.to(self.device)))
                else:
                    logits = self._extract_logits(model(x))
                if logits.ndim != 2:
                    logits = logits.view(logits.shape[0], -1)
                raw_probs = torch.softmax(logits, dim=-1)[0].detach().cpu().numpy()

                temp = self.manifest.calibration_temperature
                if temp is not None and temp > 0:
                    cal_probs = torch.softmax(logits / float(temp), dim=-1)[0].detach().cpu().numpy()
                    cal_status = f"temperature_scaled (T={round(float(temp), 4)})"
                else:
                    cal_probs = raw_probs
                    cal_status = "not_fitted"

        classes = self.manifest.ordered_classes
        return {
            "class_probabilities": {c: float(cal_probs[i]) for i, c in enumerate(classes)},
            "raw_class_probabilities": {c: float(raw_probs[i]) for i, c in enumerate(classes)},
            "calibration_status": cal_status,
            "calibration_temperature": float(temp) if temp is not None else None,
        }

    def predict_logits(
        self,
        clip_tensor: torch.Tensor,
        valid_mask: Optional[torch.Tensor] = None,
    ) -> Optional[np.ndarray]:
        try:
            model = self.load_model()
        except Exception:
            return None
        with self._lock:
            model.eval()
            with torch.no_grad():
                x = clip_tensor.to(self.device)
                if valid_mask is not None and self.supports_sequence_mask():
                    logits = self._extract_logits(model(x, valid_mask.to(self.device)))
                else:
                    logits = self._extract_logits(model(x))
                if logits.ndim != 2:
                    logits = logits.view(logits.shape[0], -1)
                return logits[0].detach().cpu().numpy()

    # -- explainability -----------------------------------------------------
    def generate_explanation_map(
        self,
        clip_tensor: torch.Tensor,
        target_class_idx: int,
        frame_index: int = 0,
        valid_mask: Optional[torch.Tensor] = None,
    ) -> Optional[np.ndarray]:
        """Compute a normalized [0,1] Grad-CAM map for one frame within a clip."""
        if not self.explainability_supported:
            return None
        try:
            model = self.load_model()
        except Exception:
            return None
        target_layer = self.get_explainability_target()
        if target_layer is None:
            return None

        activations: list[torch.Tensor] = []
        gradients: list[torch.Tensor] = []

        def fwd_hook(_module, _inp, out):
            activations.append(out)

        def bwd_hook(_module, _grad_in, grad_out):
            gradients.append(grad_out[0])

        with self._lock:
            model.eval()
            h_fwd = target_layer.register_forward_hook(fwd_hook)
            h_bwd = target_layer.register_full_backward_hook(bwd_hook)
            try:
                x = clip_tensor.to(self.device).requires_grad_(True)
                model.zero_grad(set_to_none=True)
                if valid_mask is not None and self.supports_sequence_mask():
                    logits = self._extract_logits(model(x, valid_mask.to(self.device)))
                else:
                    logits = self._extract_logits(model(x))
                if logits.ndim != 2:
                    logits = logits.view(logits.shape[0], -1)
                score = logits[0, target_class_idx]
                score.backward()

                if not activations or not gradients:
                    return None
                act = activations[-1]
                grad = gradients[-1]
                if act.ndim != 4 or grad.ndim != 4:
                    return None
                t = int(max(0, min(frame_index, act.shape[0] - 1)))
                a = act[t : t + 1]
                g = grad[t : t + 1]
                weights = torch.mean(g, dim=(2, 3), keepdim=True)
                cam = torch.sum(weights * a, dim=1, keepdim=False)
                cam = torch.relu(cam)[0].detach().cpu().numpy()
                mn, mx = float(cam.min()), float(cam.max())
                if mx - mn > 1e-8:
                    cam = (cam - mn) / (mx - mn)
                else:
                    cam = np.zeros_like(cam, dtype=np.float32)
                return cam.astype(np.float32)
            finally:
                h_fwd.remove()
                h_bwd.remove()
                model.zero_grad(set_to_none=True)

    # -- metadata -----------------------------------------------------------
    def get_model_info(self) -> VideoModelInfoResponse:
        m = self.manifest
        default_limitations = [
            "Video classifier trained on a finite manipulation/generation dataset; generalization to unseen "
            "generators, codecs and heavy re-compression is not guaranteed.",
            "Classifier outputs are model probability estimates and must not be treated as proof of authenticity.",
        ]
        limitations = m.limitations if (m and m.limitations) else default_limitations
        eval_metrics: Optional[dict[str, Any]] = None
        if m and (m.test_metrics or m.validation_metrics):
            eval_metrics = {"validation": m.validation_metrics, "test": m.test_metrics}

        return VideoModelInfoResponse(
            model_id=self.model_id,
            display_name=m.display_name if m else self.display_name,
            media_type="video",
            architecture=m.architecture if m else self.architecture,
            model_version=m.model_version if m else "unconfigured",
            status=self.status,  # type: ignore[arg-type]
            checkpoint_available=self.status == "ready",
            checkpoint_sha256=m.sha256 if (m and m.sha256) else None,
            supported_classes=m.ordered_classes if m else list(REQUIRED_VIDEO_CLASSES),
            class_to_index=m.class_to_index if m else {c: i for i, c in enumerate(REQUIRED_VIDEO_CLASSES)},
            input_size=m.input_size if m else self.default_input_size,
            required_frame_count=m.sequence_length if m else self.default_sequence_length,
            sampling_strategy=m.sampling_strategy if m else "temporal_clips",
            frame_stride=m.frame_stride if m else 2,
            normalization_mean=m.normalization_mean if m else self.default_mean,
            normalization_std=m.normalization_std if m else self.default_std,
            feature_dimension=m.feature_dimension if m else None,
            aggregation=m.aggregation if m else "mean_logits",
            calibration_status=(
                f"temperature_scaled (T={round(float(m.calibration_temperature), 4)})"
                if (m and m.calibration_temperature)
                else "not_fitted"
            ),
            decision_thresholds=(
                m.decision_thresholds
                if m
                else {"min_class_score": 0.75, "min_class_margin": 0.15}
            ),
            dataset_info=m.dataset_info if m else None,
            evaluation_metrics=eval_metrics,
            explainability_supported=self.explainability_supported,
            explainability_method=self.explainability_method if self.explainability_supported else None,
            device=str(self.device),
            limitations=limitations,
            error_message=self.error_message,
        )

    # -- helpers ------------------------------------------------------------
    @property
    def ready(self) -> bool:
        return self.status == "ready"

    @property
    def ordered_classes(self) -> list[str]:
        if self.manifest is not None:
            return self.manifest.ordered_classes
        return list(REQUIRED_VIDEO_CLASSES)
