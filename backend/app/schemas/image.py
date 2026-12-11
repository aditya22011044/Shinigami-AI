from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ImageUploadResponse(BaseModel):
    image_id: str
    filename: str
    format: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    megapixels: float
    aspect_ratio: str
    sha256: str
    variant_type: str
    parent_image_id: Optional[str] = None
    preview_url: str
    thumbnail_url: Optional[str] = None
    created_at: datetime


class ImageDetailResponse(ImageUploadResponse):
    analyses_count: int = 0
    child_images_count: int = 0
