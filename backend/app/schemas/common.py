from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error: str
    detail: str
    code: Optional[str] = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    backend_status: str
    database_status: str
    available_device: str
    cuda_available: bool
    model_registry_status: str
    active_default_model: str
    configured_models_count: int
    llm_provider: str
    llm_status: str
    exiftool_available: bool
    exiftool_version: Optional[str] = None
    c2pa_available: bool
    c2pa_verifier: Optional[str] = None
    demo_mode_enabled: bool = False
    timestamp: datetime


class ModelInfoResponse(BaseModel):
    model_id: str
    display_name: str
    architecture: str
    model_version: str
    status: Literal[
        "ready",
        "loading",
        "model_not_configured",
        "invalid_checkpoint",
        "unsupported_configuration",
        "model_error",
    ]
    checkpoint_available: bool
    checkpoint_sha256: Optional[str] = None
    input_size: list[int]
    normalization_mean: list[float]
    normalization_std: list[float]
    class_mapping: dict[str, str]
    calibration_status: str
    calibration_temperature: Optional[float] = None
    decision_thresholds: dict[str, float]
    dataset_info: Optional[dict[str, Any]] = None
    evaluation_metrics: Optional[dict[str, Any]] = None
    explainability_supported: bool
    explainability_method: Optional[str] = None
    explainability_target_layer: Optional[str] = None
    device: str
    limitations: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
