from __future__ import annotations

import base64
import io
import json
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import HTTPException
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import EnhancementRecord, ImageRecord
from app.database.repositories import ImageRepository
from app.schemas.enhancement import EnhancementParameters, EnhancementPreviewResponse, EnhancementResponse
from app.services.image_storage import generate_thumbnail, get_image_file_path
from app.utils.security import compute_sha256_bytes, new_id


def _apply_enhancement_pipeline(
    pil_img: Image.Image,
    params: EnhancementParameters,
    preview_max_dim: Optional[int] = None,
) -> tuple[Image.Image, bool, Optional[str]]:
    img = ImageOps.exif_transpose(pil_img).convert("RGB")
    if preview_max_dim is not None:
        img.thumbnail((preview_max_dim, preview_max_dim), Image.Resampling.LANCZOS)

    # 1. Noise reduction (mapped from 0-100 UI slider to OpenCV fastNlMeansDenoisingColored h parameter)
    if params.noise_reduction > 0:
        arr_bgr = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
        h_strength = max(1.0, (params.noise_reduction / 100.0) * 14.0)
        denoised = cv2.fastNlMeansDenoisingColored(arr_bgr, None, h_strength, h_strength, 7, 21)
        img = Image.fromarray(cv2.cvtColor(denoised, cv2.COLOR_BGR2RGB))

    # 2. Brightness & Contrast (50-150% -> 0.5-1.5)
    if abs(params.brightness - 100.0) > 1e-3:
        img = ImageEnhance.Brightness(img).enhance(params.brightness / 100.0)
    if abs(params.contrast - 100.0) > 1e-3:
        img = ImageEnhance.Contrast(img).enhance(params.contrast / 100.0)

    # 3. Sharpening (Unsharp Mask or Gaussian-based sharpening)
    if params.sharpening_amount > 0:
        if params.sharpening_algorithm == "unsharp_mask":
            img = img.filter(
                ImageFilter.UnsharpMask(
                    radius=float(params.radius),
                    percent=int(round(params.sharpening_amount)),
                    threshold=int(params.threshold),
                )
            )
        else:
            # Gaussian-based sharpening: sharpened = orig + alpha * (orig - gaussian_blur)
            arr = np.asarray(img, dtype=np.float32)
            ksize = max(3, int(round(params.radius * 4)) | 1)
            blurred = cv2.GaussianBlur(arr, (ksize, ksize), sigmaX=float(params.radius))
            diff = arr - blurred
            if params.threshold > 0:
                mask = (np.abs(diff) >= params.threshold).astype(np.float32)
                diff = diff * mask
            alpha = params.sharpening_amount / 100.0
            sharpened = np.clip(arr + alpha * diff, 0, 255).astype(np.uint8)
            img = Image.fromarray(sharpened)

    # 4. Resize (only on full export, or proportionally scaled if requested)
    if preview_max_dim is None and (params.resize_width or params.resize_height):
        orig_w, orig_h = img.size
        target_w = params.resize_width or orig_w
        target_h = params.resize_height or orig_h
        if params.preserve_aspect_ratio:
            if params.resize_width and not params.resize_height:
                target_h = max(16, int(round(orig_h * (target_w / orig_w))))
            elif params.resize_height and not params.resize_width:
                target_w = max(16, int(round(orig_w * (target_h / orig_h))))
            else:
                ratio = min(target_w / orig_w, target_h / orig_h)
                target_w = max(16, int(round(orig_w * ratio)))
                target_h = max(16, int(round(orig_h * ratio)))

        if target_w * target_h > 40_000_000:
            raise HTTPException(status_code=400, detail="Requested resize dimensions exceed 40 megapixels.")

        interp = {
            "lanczos": Image.Resampling.LANCZOS,
            "bicubic": Image.Resampling.BICUBIC,
            "bilinear": Image.Resampling.BILINEAR,
        }.get(params.interpolation, Image.Resampling.LANCZOS)
        img = img.resize((target_w, target_h), interp)

    sr_applied = False
    sr_notice = None
    if params.optional_super_resolution in ("2x", "4x"):
        sr_notice = (
            "Real-ESRGAN super-resolution weights are not configured locally. "
            "Super-resolution was skipped; standard enhancement parameters were applied instead."
        )

    return img, sr_applied, sr_notice


def generate_enhancement_preview(
    image: ImageRecord,
    params: EnhancementParameters,
    settings: Optional[Settings] = None,
) -> EnhancementPreviewResponse:
    settings = settings or get_settings()
    image_path = get_image_file_path(image, settings)
    t0 = time.perf_counter()

    with Image.open(image_path) as img:
        enhanced, sr_applied, sr_notice = _apply_enhancement_pipeline(img, params, preview_max_dim=900)

    buf = io.BytesIO()
    enhanced.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    duration_ms = int((time.perf_counter() - t0) * 1000)

    return EnhancementPreviewResponse(
        image_id=image.id,
        preview_data_url=f"data:image/png;base64,{b64}",
        width=enhanced.width,
        height=enhanced.height,
        processing_duration_ms=duration_ms,
        super_resolution_applied=sr_applied,
        super_resolution_notice=sr_notice,
    )


def apply_and_save_enhancement(
    image: ImageRecord,
    params: EnhancementParameters,
    db: Session,
    settings: Optional[Settings] = None,
) -> EnhancementResponse:
    settings = settings or get_settings()
    image_path = get_image_file_path(image, settings)
    t0 = time.perf_counter()

    with Image.open(image_path) as img:
        enhanced, _, _ = _apply_enhancement_pipeline(img, params, preview_max_dim=None)

    buf = io.BytesIO()
    out_fmt = "JPEG" if image.file_format == "JPEG" else "PNG"
    ext = ".jpg" if out_fmt == "JPEG" else ".png"
    mime = "image/jpeg" if out_fmt == "JPEG" else "image/png"
    if out_fmt == "JPEG":
        enhanced.save(buf, format="JPEG", quality=95)
    else:
        enhanced.save(buf, format="PNG")
    out_bytes = buf.getvalue()

    duration_ms = int((time.perf_counter() - t0) * 1000)
    enhanced_id = new_id("img")
    storage_filename = f"{enhanced_id}{ext}"
    out_path = settings.enhanced_dir / storage_filename
    out_path.write_bytes(out_bytes)

    thumb_filename = f"{enhanced_id}_thumb.jpg"
    generate_thumbnail(out_bytes, settings.thumbnails_dir / thumb_filename)

    sha256 = compute_sha256_bytes(out_bytes)
    orig_stem = Path(image.original_filename).stem
    enhanced_display_name = f"{orig_stem}_enhanced{ext}"

    enhanced_record = ImageRecord(
        id=enhanced_id,
        original_filename=enhanced_display_name,
        storage_filename=storage_filename,
        mime_type=mime,
        file_format=out_fmt,
        size_bytes=len(out_bytes),
        width=enhanced.width,
        height=enhanced.height,
        sha256=sha256,
        variant_type="enhanced",
        parent_image_id=image.id,
        thumbnail_filename=thumb_filename,
    )
    ImageRepository.create(db, enhanced_record)

    enh_id = new_id("enh")
    enh_record = EnhancementRecord(
        id=enh_id,
        original_image_id=image.id,
        enhanced_image_id=enhanced_id,
        parameters_json=params.model_dump_json(),
        processing_duration=duration_ms,
    )
    db.add(enh_record)
    db.commit()
    db.refresh(enh_record)

    return EnhancementResponse(
        enhancement_id=enh_id,
        enhanced_image_id=enhanced_id,
        parent_image_id=image.id,
        preview_url=f"/api/images/{enhanced_id}/original",
        download_url=f"/api/images/{enhanced_id}/original",
        applied_parameters=params,
        sha256=sha256,
        width=enhanced.width,
        height=enhanced.height,
        processing_duration=duration_ms,
        created_at=enh_record.created_at,
    )
