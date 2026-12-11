from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import ArtifactRecord, ForensicResultRecord, ImageRecord
from app.services.compression_analysis import compute_compression_analysis
from app.services.frequency_analysis import compute_fft_analysis
from app.services.image_storage import get_image_file_path
from app.utils.security import compute_sha256_file, new_id


def compute_image_statistics(image_path: Path) -> dict[str, Any]:
    with Image.open(image_path) as img:
        img = ImageOps.exif_transpose(img)
        rgb = img.convert("RGB")
        arr = np.asarray(rgb, dtype=np.uint8)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)

    # 32-bin histograms for clean visualization
    bins = 32
    hist_r = np.histogram(r, bins=bins, range=(0, 256))[0].tolist()
    hist_g = np.histogram(g, bins=bins, range=(0, 256))[0].tolist()
    hist_b = np.histogram(b, bins=bins, range=(0, 256))[0].tolist()
    hist_luma = np.histogram(gray, bins=bins, range=(0, 256))[0].tolist()
    hist_sat = np.histogram(hsv[:, :, 1], bins=16, range=(0, 256))[0].tolist()

    # Shannon entropy on grayscale
    probs = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    probs = probs / max(float(gray.size), 1.0)
    nz = probs[probs > 0]
    entropy = float(-np.sum(nz * np.log2(nz)))

    # Edge density via Canny and sharpness proxy via Laplacian variance
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.mean(edges > 0))
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    return {
        "mean_intensity": round(float(np.mean(gray)), 3),
        "std_intensity": round(float(np.std(gray)), 3),
        "rms_contrast": round(float(np.std(gray)), 3),
        "michelson_contrast": round(
            float((int(gray.max()) - int(gray.min())) / max(int(gray.max()) + int(gray.min()), 1)), 4
        ),
        "shannon_entropy": round(entropy, 4),
        "edge_density": round(edge_density, 6),
        "laplacian_variance": round(lap_var, 3),
        "mean_saturation": round(float(np.mean(hsv[:, :, 1])), 3),
        "channel_means": {
            "red": round(float(np.mean(r)), 2),
            "green": round(float(np.mean(g)), 2),
            "blue": round(float(np.mean(b)), 2),
        },
        "histograms": {
            "bins": bins,
            "red": hist_r,
            "green": hist_g,
            "blue": hist_b,
            "brightness": hist_luma,
            "saturation_bins": 16,
            "saturation": hist_sat,
        },
    }


def _register_artifact(
    db: Session,
    path: Path,
    artifact_type: str,
    image_id: str,
    analysis_id: Optional[str] = None,
) -> Optional[str]:
    if not path.exists():
        return None
    art_id = new_id("art")
    rec = ArtifactRecord(
        id=art_id,
        analysis_id=analysis_id,
        image_id=image_id,
        artifact_type=artifact_type,
        storage_path=str(path),
        mime_type="image/png",
        size_bytes=path.stat().st_size,
        sha256=compute_sha256_file(path),
    )
    db.add(rec)
    db.commit()
    return art_id


def run_forensic_suite(
    image: ImageRecord,
    db: Session,
    analysis_id: Optional[str] = None,
    requested_methods: Optional[list[str]] = None,
    settings: Optional[Settings] = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    methods = set(requested_methods or ["fft", "compression", "statistics", "ela"])
    image_path = get_image_file_path(image, settings)

    fft_res: dict[str, Any] = {}
    freq_stats: dict[str, Any] = {}
    compression_res: dict[str, Any] = {}
    stats_res: dict[str, Any] = {}
    artifacts: dict[str, Optional[str]] = {
        "fft_artifact_id": None,
        "fft_url": None,
        "ela_artifact_id": None,
        "ela_url": None,
    }

    run_tag = analysis_id or new_id("for")

    if "fft" in methods:
        fft_vis_path = (
            settings.forensic_vis_dir / f"{image.id}_{run_tag}_fft.png"
            if settings.ENABLE_FORENSIC_VISUALIZATIONS
            else None
        )
        fft_res = compute_fft_analysis(image_path, fft_vis_path)
        freq_stats = fft_res.get("frequency_statistics", {})
        if fft_vis_path and fft_vis_path.exists():
            art_id = _register_artifact(db, fft_vis_path, "forensic_fft", image.id, analysis_id)
            artifacts["fft_artifact_id"] = art_id
            artifacts["fft_url"] = f"/api/artifacts/{art_id}" if art_id else None

    if "compression" in methods or "ela" in methods:
        ela_vis_path = (
            settings.forensic_vis_dir / f"{image.id}_{run_tag}_ela.png"
            if ("ela" in methods and settings.ENABLE_FORENSIC_VISUALIZATIONS)
            else None
        )
        compression_res = compute_compression_analysis(image_path, image.file_format, ela_vis_path)
        if ela_vis_path and ela_vis_path.exists():
            art_id = _register_artifact(db, ela_vis_path, "forensic_ela", image.id, analysis_id)
            artifacts["ela_artifact_id"] = art_id
            artifacts["ela_url"] = f"/api/artifacts/{art_id}" if art_id else None

    if "statistics" in methods:
        stats_res = compute_image_statistics(image_path)

    limitations = [
        "Frequency-domain metrics and image statistics are descriptive physical measurements, not standalone detectors of AI generation.",
        "Resizing, re-saving, social media compression, or sharpening substantially alter high-frequency energy, Laplacian variance, and blockiness.",
        "Error Level Analysis (ELA), when enabled, is a heuristic visualization and must not be treated as a forgery segmentation mask.",
    ]

    categorized = {
        "direct_measurements": [
            f"Image dimensions: {image.width}x{image.height} ({image.file_format})",
            f"FFT low/mid/high energy ratios: {freq_stats.get('low_frequency_energy_ratio', 'N/A')} / {freq_stats.get('mid_frequency_energy_ratio', 'N/A')} / {freq_stats.get('high_frequency_energy_ratio', 'N/A')}"
            if freq_stats
            else "FFT not run",
            f"Mean intensity: {stats_res.get('mean_intensity', 'N/A')}, Shannon entropy: {stats_res.get('shannon_entropy', 'N/A')}, Laplacian variance: {stats_res.get('laplacian_variance', 'N/A')}"
            if stats_res
            else "Image statistics not run",
        ],
        "heuristic_observations": [
            f"8x8 block boundary ratio: {compression_res.get('block_boundary_ratio', 'N/A')}"
            if compression_res
            else "Compression check not run",
            "ELA visualization generated as a heuristic recompression inspection aid."
            if artifacts.get("ela_artifact_id")
            else "ELA visualization not generated.",
        ],
        "unavailable_evidence": (
            [f"JPEG quantization tables unavailable for {image.file_format} image."]
            if compression_res and not compression_res.get("supported", True)
            else []
        ),
        "limitations": limitations,
    }

    payload = {
        "image_id": image.id,
        "fft": fft_res,
        "frequency_statistics": freq_stats,
        "compression_analysis": compression_res,
        "image_statistics": stats_res,
        "artifacts": artifacts,
        "categorized_findings": categorized,
        "limitations": limitations,
    }

    import json

    rec = ForensicResultRecord(
        id=new_id("fres"),
        image_id=image.id,
        analysis_id=analysis_id,
        measurements_json=json.dumps(payload),
        limitations_json=json.dumps(limitations),
    )
    db.add(rec)
    db.commit()
    return payload
