from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import cv2
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import VideoAssetRecord
from app.database.video_repositories import VideoRepository
from app.utils.security import compute_sha256_bytes, new_id, sanitize_filename

# Container formats we accept and how they are treated for web playback.
ALLOWED_VIDEO_FORMATS = {"MP4", "MOV", "M4V", "AVI", "MKV", "WEBM"}
WEB_PLAYABLE_FORMATS = {"MP4", "MOV", "M4V", "WEBM"}

FORMAT_TO_MIME = {
    "MP4": "video/mp4",
    "M4V": "video/x-m4v",
    "MOV": "video/quicktime",
    "AVI": "video/x-msvideo",
    "MKV": "video/x-matroska",
    "WEBM": "video/webm",
}

FORMAT_TO_EXT = {
    "MP4": ".mp4",
    "M4V": ".m4v",
    "MOV": ".mov",
    "AVI": ".avi",
    "MKV": ".mkv",
    "WEBM": ".webm",
}

EXT_TO_FORMAT = {v: k for k, v in FORMAT_TO_EXT.items()}


def detect_container(data: bytes, filename: str = "") -> Optional[str]:
    """Identify the video container from magic bytes (falls back to extension)."""
    if len(data) >= 12:
        if data[4:8] == b"ftyp":
            brand = data[8:12]
            if brand in (b"qt  ",):
                return "MOV"
            if brand.startswith(b"M4V") or brand.startswith(b"M4A"):
                return "M4V"
            return "MP4"
        if data[0:4] == b"RIFF" and data[8:12] == b"AVI ":
            return "AVI"
        if data[0:4] == b"\x1a\x45\xdf\xa3":
            # EBML (Matroska/WebM). Distinguish via extension/DocType hint.
            ext = Path(filename or "").suffix.lower()
            if ext == ".webm":
                return "WEBM"
            return "MKV"
    ext = Path(filename or "").suffix.lower()
    return EXT_TO_FORMAT.get(ext)


def _probe_stream(path: Path, max_pixels: int) -> dict[str, Any]:
    """Read core stream properties with OpenCV."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"readable": False}
    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC) or 0)
        codec = "".join([chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4)]).strip("\x00")
        duration = float(frame_count / fps) if fps > 0 and frame_count > 0 else None
        return {
            "readable": True,
            "width": width,
            "height": height,
            "fps": round(fps, 4) if fps else None,
            "frame_count": frame_count or None,
            "duration": round(duration, 4) if duration else None,
            "codec": codec or None,
        }
    finally:
        cap.release()


def extract_thumbnail(video_path: Path, thumb_path: Path, max_size: int = 480) -> bool:
    """Extract a representative frame and save it as a JPEG thumbnail."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return False
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        target = int(total * 0.25) if total > 4 else 0
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, target))
        ok, frame = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = cap.read()
        if not ok or frame is None:
            return False
        h, w = frame.shape[:2]
        scale = min(max_size / max(w, 1), max_size / max(h, 1), 1.0)
        if scale < 1.0:
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(thumb_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        return thumb_path.exists()
    finally:
        cap.release()


def generate_preview(video_path: Path, preview_path: Path, max_seconds: int = 120) -> bool:
    """Re-encode a web-playable MP4 preview using OpenCV (best effort, no audio)."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return False
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if fps <= 0:
            fps = 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        if width <= 0 or height <= 0:
            return False
        # Keep a web-friendly width to bound file size.
        max_w = 1280
        if width > max_w:
            height = int(height * (max_w / width))
            width = max_w
        writer = cv2.VideoWriter(
            str(preview_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
        )
        if not writer.isOpened():
            return False
        max_frames = int(fps * max_seconds)
        written = 0
        try:
            while written < max_frames:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                if frame.shape[1] != width or frame.shape[0] != height:
                    frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
                writer.write(frame)
                written += 1
        finally:
            writer.release()
        return preview_path.exists() and written > 0
    finally:
        cap.release()


async def save_uploaded_video(
    file: UploadFile,
    db: Session,
    settings: Optional[Settings] = None,
) -> tuple[VideoAssetRecord, list[str]]:
    """Validate, persist and register an uploaded video."""
    settings = settings or get_settings()
    warnings: list[str] = []
    max_bytes = settings.VIDEO_MAX_UPLOAD_MB * 1024 * 1024

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Video exceeds maximum allowed upload size of {settings.VIDEO_MAX_UPLOAD_MB} MB.",
        )

    cont = detect_container(raw_bytes, file.filename or "")
    if cont not in ALLOWED_VIDEO_FORMATS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported or invalid video container. Supported: MP4, MOV, M4V, AVI, MKV, WEBM.",
        )

    video_id = new_id("vid")
    safe_orig = sanitize_filename(file.filename or f"video{FORMAT_TO_EXT[cont]}")
    storage_filename = f"{video_id}{FORMAT_TO_EXT[cont]}"
    storage_path = settings.video_originals_dir / storage_filename

    storage_path.write_bytes(raw_bytes)

    probe = _probe_stream(storage_path, settings.VIDEO_MAX_PIXELS)
    if not probe.get("readable"):
        storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Corrupted or unreadable video file.")

    width = int(probe.get("width") or 0)
    height = int(probe.get("height") or 0)
    if width > 0 and height > 0 and width * height > settings.VIDEO_MAX_PIXELS:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Video resolution ({width}x{height}) exceeds the allowed maximum of "
                f"{settings.VIDEO_MAX_PIXELS} pixels."
            ),
        )

    duration = probe.get("duration")
    if duration is not None and duration > settings.VIDEO_MAX_DURATION_SECONDS:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=(
                f"Video duration ({duration:.1f}s) exceeds the maximum of "
                f"{settings.VIDEO_MAX_DURATION_SECONDS}s."
            ),
        )

    thumb_filename = f"{video_id}_thumb.jpg"
    thumb_path = settings.video_thumbnails_dir / thumb_filename
    if not extract_thumbnail(storage_path, thumb_path):
        thumb_filename = None
        warnings.append("Thumbnail could not be generated for this video.")

    preview_filename: Optional[str] = None
    if cont in WEB_PLAYABLE_FORMATS:
        preview_filename = storage_filename
    else:
        preview_name = f"{video_id}_preview.mp4"
        preview_path = settings.video_previews_dir / preview_name
        if generate_preview(storage_path, preview_path, settings.VIDEO_MAX_DURATION_SECONDS):
            preview_filename = preview_name
        else:
            warnings.append(
                "A browser-playable preview could not be generated (ffmpeg unavailable); "
                "the original file will be served for download only."
            )

    if probe.get("fps") is None:
        warnings.append("Frame rate could not be detected from the container.")

    sha256 = compute_sha256_bytes(raw_bytes)
    record = VideoAssetRecord(
        id=video_id,
        original_filename=safe_orig,
        storage_filename=storage_filename,
        preview_filename=preview_filename,
        thumbnail_filename=thumb_filename,
        mime_type=FORMAT_TO_MIME[cont],
        file_format=cont,
        file_size=len(raw_bytes),
        sha256=sha256,
        duration=probe.get("duration"),
        fps=probe.get("fps"),
        width=width or None,
        height=height or None,
        frame_count=probe.get("frame_count"),
        codec=probe.get("codec"),
        metadata_json=json.dumps({k: v for k, v in probe.items() if k != "readable"}),
        validation_status="valid",
    )
    return VideoRepository.create(db, record), warnings


def get_video_file_path(record: VideoAssetRecord, settings: Optional[Settings] = None) -> Path:
    settings = settings or get_settings()
    return settings.video_originals_dir / record.storage_filename


def get_video_preview_path(record: VideoAssetRecord, settings: Optional[Settings] = None) -> Optional[Path]:
    settings = settings or get_settings()
    if not record.preview_filename:
        return None
    if record.preview_filename == record.storage_filename:
        return settings.video_originals_dir / record.preview_filename
    return settings.video_previews_dir / record.preview_filename
