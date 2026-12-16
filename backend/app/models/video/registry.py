from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.models.registry import resolve_torch_device
from app.models.video.base import BaseVideoDetector
from app.models.video.efficientnet_bilstm import EfficientNetBiLSTMDetector
from app.models.video.efficientnet_pooling import EfficientNetTemporalPoolingDetector
from app.models.video.videomae import VideoMAEDetector
from app.schemas.video import VideoModelInfoResponse


class VideoModelRegistry:
    """Centralized registry for video authenticity detection architectures.

    Mirrors :class:`app.models.registry.ModelRegistry` but for the video module.
    Missing checkpoints never raise; detectors simply report
    ``model_not_configured`` and the assessment pipeline stays inconclusive.
    """

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.device = resolve_torch_device(self.settings.VIDEO_DEVICE)
        self._detectors: dict[str, BaseVideoDetector] = {}
        self.refresh()

    def refresh(self) -> None:
        root = self.settings.video_model_path
        self.device = resolve_torch_device(self.settings.VIDEO_DEVICE)
        self._detectors = {
            "efficientnet_temporal_pooling": EfficientNetTemporalPoolingDetector(
                root / "efficientnet_temporal_pooling", self.device
            ),
            "efficientnet_bilstm": EfficientNetBiLSTMDetector(
                root / "efficientnet_bilstm", self.device
            ),
            "videomae": VideoMAEDetector(root / "videomae", self.device),
        }

    def get(self, model_id: str) -> Optional[BaseVideoDetector]:
        return self._detectors.get(model_id)

    def list_models(self) -> list[VideoModelInfoResponse]:
        return [det.get_model_info() for det in self._detectors.values()]

    def get_model_info(self, model_id: str) -> Optional[VideoModelInfoResponse]:
        det = self.get(model_id)
        return det.get_model_info() if det else None

    def default_model_id(self) -> str:
        pref = self.settings.VIDEO_DEFAULT_MODEL
        if pref in self._detectors and self._detectors[pref].ready:
            return pref
        for model_id, det in self._detectors.items():
            if det.ready:
                return model_id
        if pref in self._detectors:
            return pref
        return next(iter(self._detectors))

    def configured_count(self) -> int:
        return sum(1 for det in self._detectors.values() if det.status == "ready")

    def summary_status(self) -> str:
        count = self.configured_count()
        if count == len(self._detectors):
            return "all_models_ready"
        if count > 0:
            return f"{count}_of_{len(self._detectors)}_configured"
        return "no_checkpoints_configured"


_video_registry_singleton: Optional[VideoModelRegistry] = None


def get_video_model_registry(settings: Optional[Settings] = None) -> VideoModelRegistry:
    global _video_registry_singleton
    if _video_registry_singleton is None:
        _video_registry_singleton = VideoModelRegistry(settings=settings)
    return _video_registry_singleton
