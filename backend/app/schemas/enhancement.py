from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class EnhancementParameters(BaseModel):
    image_id: str
    sharpening_algorithm: Literal["unsharp_mask", "gaussian"] = "unsharp_mask"
    sharpening_amount: float = Field(default=100.0, ge=0.0, le=300.0)
    radius: float = Field(default=1.5, ge=0.1, le=10.0)
    threshold: int = Field(default=3, ge=0, le=30)
    brightness: float = Field(default=100.0, ge=50.0, le=150.0)
    contrast: float = Field(default=100.0, ge=50.0, le=150.0)
    noise_reduction: float = Field(default=0.0, ge=0.0, le=100.0)
    resize_width: Optional[int] = Field(default=None, ge=16, le=8192)
    resize_height: Optional[int] = Field(default=None, ge=16, le=8192)
    preserve_aspect_ratio: bool = True
    interpolation: Literal["lanczos", "bicubic", "bilinear"] = "lanczos"
    optional_super_resolution: Optional[Literal["none", "2x", "4x"]] = "none"


class EnhancementPreviewResponse(BaseModel):
    image_id: str
    preview_data_url: str
    width: int
    height: int
    processing_duration_ms: int
    super_resolution_applied: bool = False
    super_resolution_notice: Optional[str] = None


class EnhancementResponse(BaseModel):
    enhancement_id: str
    enhanced_image_id: str
    parent_image_id: str
    preview_url: str
    download_url: str
    applied_parameters: EnhancementParameters
    sha256: str
    width: int
    height: int
    processing_duration: int
    created_at: datetime
    notice: str = (
        "Original image bytes remain preserved. Enhancement creates a separate derivative image."
    )
