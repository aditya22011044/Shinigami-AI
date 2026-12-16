from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

import cv2

from app.config import Settings, get_settings
from app.utils.security import compute_sha256_file, sanitize_untrusted_text

_METADATA_FIELDS = [
    "container_format",
    "video_codec",
    "audio_codec",
    "duration",
    "width",
    "height",
    "frame_rate",
    "frame_count",
    "bitrate",
    "pixel_format",
    "color_space",
    "color_range",
    "aspect_ratio",
    "rotation",
    "creation_time",
    "encoder",
    "audio_sample_rate",
    "audio_channels",
]


def _aspect_ratio(width: Optional[int], height: Optional[int]) -> Optional[str]:
    if not width or not height:
        return None
    g = math.gcd(int(width), int(height))
    return f"{int(width) // g}:{int(height) // g}"


def _parse_fraction(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        if "/" in value:
            num, den = value.split("/")
            den_f = float(den)
            return round(float(num) / den_f, 4) if den_f else None
        return round(float(value), 4)
    except (ValueError, ZeroDivisionError):
        return None


def _ffprobe_available(settings: Settings) -> bool:
    exe = settings.FFPROBE_PATH or "ffprobe"
    return shutil.which(exe) is not None


def _extract_with_ffprobe(path: Path, settings: Settings) -> Optional[dict[str, Any]]:
    exe = settings.FFPROBE_PATH or "ffprobe"
    try:
        proc = subprocess.run(
            [
                exe,
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=settings.VIDEO_FFMPEG_TIMEOUT_SECONDS,
        )
        if proc.returncode != 0:
            return None
        return json.loads(proc.stdout or "{}")
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return None


def _extract_with_opencv(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {}
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return out
    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC) or 0)
        codec = "".join(chr((fourcc_int >> (8 * i)) & 0xFF) for i in range(4)).strip("\x00")
        out["width"] = width or None
        out["height"] = height or None
        out["frame_rate"] = round(fps, 4) if fps else None
        out["frame_count"] = frame_count or None
        if fps > 0 and frame_count > 0:
            out["duration"] = round(frame_count / fps, 4)
        if codec:
            out["video_codec"] = codec
    finally:
        cap.release()
    return out


def _map_ffprobe(probe: dict[str, Any]) -> dict[str, Any]:
    streams = probe.get("streams") or []
    fmt = probe.get("format") or {}
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    out: dict[str, Any] = {}
    if video:
        out["video_codec"] = video.get("codec_name")
        out["width"] = video.get("width")
        out["height"] = video.get("height")
        out["frame_rate"] = _parse_fraction(video.get("avg_frame_rate")) or _parse_fraction(video.get("r_frame_rate"))
        out["pixel_format"] = video.get("pix_fmt")
        out["color_space"] = video.get("color_space")
        out["color_range"] = video.get("color_range")
        rotation = None
        for sd in video.get("side_data_list") or []:
            if "rotation" in sd:
                rotation = abs(int(sd["rotation"]))
        out["rotation"] = rotation
        nb = video.get("nb_frames")
        if nb is not None:
            try:
                out["frame_count"] = int(nb)
            except (TypeError, ValueError):
                pass
    if audio:
        out["audio_codec"] = audio.get("codec_name")
        out["audio_sample_rate"] = int(audio["sample_rate"]) if audio.get("sample_rate") else None
        out["audio_channels"] = audio.get("channels")
    if fmt:
        if fmt.get("duration"):
            try:
                out["duration"] = round(float(fmt["duration"]), 4)
            except (TypeError, ValueError):
                pass
        if fmt.get("bit_rate"):
            try:
                out["bitrate"] = int(fmt["bit_rate"])
            except (TypeError, ValueError):
                pass
        out["container_format"] = fmt.get("format_long_name") or fmt.get("format_name")
        tags = fmt.get("tags") or {}
        if tags.get("creation_time"):
            out["creation_time"] = sanitize_untrusted_text(str(tags["creation_time"]))
        if tags.get("encoder"):
            out["encoder"] = sanitize_untrusted_text(str(tags["encoder"]))
    out["video_stream_count"] = sum(1 for s in streams if s.get("codec_type") == "video")
    out["audio_stream_count"] = sum(1 for s in streams if s.get("codec_type") == "audio")
    return out


def extract_video_metadata(
    path: Path,
    settings: Optional[Settings] = None,
    file_format: Optional[str] = None,
) -> dict[str, Any]:
    """Extract container/stream metadata via ffprobe when available, else OpenCV."""
    settings = settings or get_settings()
    fields: dict[str, Any] = {}
    warnings: list[str] = []
    extraction_method = "opencv"

    if _ffprobe_available(settings):
        probe = _extract_with_ffprobe(path, settings)
        if probe:
            fields = _map_ffprobe(probe)
            extraction_method = "ffprobe"
        else:
            warnings.append("ffprobe was available but failed to parse this file; fell back to OpenCV.")
    else:
        warnings.append(
            "ffprobe is not installed; audio/bitrate/pixel-format fields are unavailable. "
            "Container properties were derived from OpenCV decoding."
        )

    opencv_fields = _extract_with_opencv(path)
    for key, value in opencv_fields.items():
        if not fields.get(key):
            fields[key] = value

    width = fields.get("width")
    height = fields.get("height")
    fields["aspect_ratio"] = fields.get("aspect_ratio") or _aspect_ratio(width, height)
    fields.setdefault("container_format", file_format)
    fields.setdefault("video_stream_count", 1 if width else 0)
    fields.setdefault("audio_stream_count", 0)
    fields["file_size"] = path.stat().st_size if path.exists() else None
    try:
        fields["sha256"] = compute_sha256_file(path)
    except OSError:
        fields["sha256"] = None

    fields_unavailable = [name for name in _METADATA_FIELDS if not fields.get(name)]

    return {
        "container_format": fields.get("container_format"),
        "video_codec": fields.get("video_codec"),
        "audio_codec": fields.get("audio_codec"),
        "duration": fields.get("duration"),
        "width": fields.get("width"),
        "height": fields.get("height"),
        "frame_rate": fields.get("frame_rate"),
        "avg_frame_rate": fields.get("frame_rate"),
        "frame_count": fields.get("frame_count"),
        "bitrate": fields.get("bitrate"),
        "pixel_format": fields.get("pixel_format"),
        "color_space": fields.get("color_space"),
        "color_range": fields.get("color_range"),
        "aspect_ratio": fields.get("aspect_ratio"),
        "rotation": fields.get("rotation"),
        "creation_time": fields.get("creation_time"),
        "modification_time": fields.get("modification_time"),
        "encoder": fields.get("encoder"),
        "encoding_software": fields.get("encoding_software"),
        "video_stream_count": int(fields.get("video_stream_count") or 0),
        "audio_stream_count": int(fields.get("audio_stream_count") or 0),
        "audio_sample_rate": fields.get("audio_sample_rate"),
        "audio_channels": fields.get("audio_channels"),
        "file_size": fields.get("file_size"),
        "sha256": fields.get("sha256"),
        "extraction_method": extraction_method,
        "fields_unavailable": fields_unavailable,
        "raw": None,
        "warnings": warnings,
    }
