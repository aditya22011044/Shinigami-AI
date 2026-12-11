from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import ImageRecord
from app.database.repositories import ImageRepository
from app.utils.security import compute_sha256_bytes, new_id, sanitize_filename

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
FORMAT_TO_MIME = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}
FORMAT_TO_EXT = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}


def compute_aspect_ratio(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "0:0"
    g = math.gcd(width, height)
    return f"{width // g}:{height // g}"


def validate_magic_bytes(data: bytes) -> Optional[str]:
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def generate_thumbnail(image_bytes: bytes, thumb_path: Path, max_size: int = 320) -> None:
    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (17, 24, 39))
            bg.paste(img, mask=img.split()[3])
            img = bg
        img.save(thumb_path, format="JPEG", quality=85)


async def save_uploaded_image(
    file: UploadFile,
    db: Session,
    settings: Optional[Settings] = None,
) -> ImageRecord:
    settings = settings or get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed upload size of {settings.MAX_UPLOAD_MB} MB.",
        )

    detected_magic = validate_magic_bytes(raw_bytes)
    if detected_magic not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported or invalid image signature. Supported formats: JPG, JPEG, PNG, WEBP.",
        )

    # Protect against decompression bombs
    Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if getattr(img, "is_animated", False) and getattr(img, "n_frames", 1) > 1:
                raise HTTPException(
                    status_code=400,
                    detail="Animated images (multi-frame WebP/APNG) are not supported. Upload a single still image.",
                )
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS or fmt != detected_magic:
                raise HTTPException(
                    status_code=400,
                    detail="Decoded image format does not match file signature or is unsupported.",
                )
            width, height = img.size
            if width * height > settings.MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Image dimensions ({width}x{height}) exceed max allowed {settings.MAX_IMAGE_PIXELS} pixels.",
                )
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=400,
            detail="Image rejected by decompression bomb protection.",
        ) from exc
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Corrupted or unreadable image file.",
        ) from exc

    image_id = new_id("img")
    safe_orig = sanitize_filename(file.filename or f"image{FORMAT_TO_EXT[fmt]}")
    storage_filename = f"{image_id}{FORMAT_TO_EXT[fmt]}"
    storage_path = settings.originals_dir / storage_filename
    thumb_filename = f"{image_id}_thumb.jpg"
    thumb_path = settings.thumbnails_dir / thumb_filename

    # Write exact original bytes without re-encoding
    storage_path.write_bytes(raw_bytes)
    generate_thumbnail(raw_bytes, thumb_path)

    sha256 = compute_sha256_bytes(raw_bytes)
    record = ImageRecord(
        id=image_id,
        original_filename=safe_orig,
        storage_filename=storage_filename,
        mime_type=FORMAT_TO_MIME[fmt],
        file_format=fmt,
        size_bytes=len(raw_bytes),
        width=width,
        height=height,
        sha256=sha256,
        variant_type="original",
        parent_image_id=None,
        thumbnail_filename=thumb_filename,
    )
    return ImageRepository.create(db, record)


def get_image_file_path(image: ImageRecord, settings: Optional[Settings] = None) -> Path:
    settings = settings or get_settings()
    folder = settings.enhanced_dir if image.variant_type == "enhanced" else settings.originals_dir
    return folder / image.storage_filename
