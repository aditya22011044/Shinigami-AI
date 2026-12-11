from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps


def load_grayscale_array(image_path: Path) -> np.ndarray:
    """Load image with documented EXIF orientation handling and ITU-R BT.601 grayscale conversion."""
    with Image.open(image_path) as img:
        img = ImageOps.exif_transpose(img)
        rgb = img.convert("RGB")
        arr = np.asarray(rgb, dtype=np.float32)
    # ITU-R BT.601 luma conversion: Y = 0.299 R + 0.587 G + 0.114 B
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    return gray


def compute_fft_analysis(
    image_path: Path,
    vis_output_path: Path | None = None,
    low_band_ratio: float = 0.15,
    mid_band_ratio: float = 0.45,
) -> dict[str, Any]:
    """Compute 2D FFT magnitude spectrum, radial frequency profile, and band energy ratios."""
    gray = load_grayscale_array(image_path)
    h, w = gray.shape

    # Zero-mean window reduces boundary cross-artifact leakage in spectrum
    f_transform = np.fft.fft2(gray - np.mean(gray))
    f_shift = np.fft.fftshift(f_transform)
    magnitude = np.abs(f_shift)
    log_mag = np.log1p(magnitude)

    max_val = float(np.max(log_mag)) if log_mag.size else 1.0
    norm_mag = (log_mag / max(max_val, 1e-8) * 255.0).clip(0, 255).astype(np.uint8)

    if vis_output_path is not None:
        colored = cv2.applyColorMap(norm_mag, cv2.COLORMAP_INFERNO)
        vis_output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(vis_output_path), colored)

    # Radial frequency profile & energy bands
    cy, cx = h // 2, w // 2
    y_idx, x_idx = np.indices((h, w))
    r = np.sqrt((x_idx - cx) ** 2 + (y_idx - cy) ** 2)
    max_r = float(np.sqrt(cx ** 2 + cy ** 2)) or 1.0
    r_norm = r / max_r

    power = magnitude ** 2
    total_power = float(np.sum(power)) or 1.0

    low_mask = r_norm <= low_band_ratio
    mid_mask = (r_norm > low_band_ratio) & (r_norm <= mid_band_ratio)
    high_mask = r_norm > mid_band_ratio

    low_energy = float(np.sum(power[low_mask]) / total_power)
    mid_energy = float(np.sum(power[mid_mask]) / total_power)
    high_energy = float(np.sum(power[high_mask]) / total_power)

    # Compute 32 radial bins for interactive chart
    num_bins = 32
    bin_edges = np.linspace(0.0, 1.0, num_bins + 1)
    radial_profile = []
    for i in range(num_bins):
        mask = (r_norm >= bin_edges[i]) & (r_norm < bin_edges[i + 1] if i < num_bins - 1 else r_norm <= 1.0)
        mean_log = float(np.mean(log_mag[mask])) if np.any(mask) else 0.0
        radial_profile.append(
            {
                "radius_norm": round(float((bin_edges[i] + bin_edges[i + 1]) / 2.0), 3),
                "mean_log_magnitude": round(mean_log, 4),
            }
        )

    return {
        "image_dimensions": [int(w), int(h)],
        "grayscale_method": "ITU-R BT.601 (0.299R + 0.587G + 0.114B)",
        "band_thresholds": {
            "low_max_radius": low_band_ratio,
            "mid_max_radius": mid_band_ratio,
        },
        "frequency_statistics": {
            "low_frequency_energy_ratio": round(low_energy, 6),
            "mid_frequency_energy_ratio": round(mid_energy, 6),
            "high_frequency_energy_ratio": round(high_energy, 6),
            "mean_log_magnitude": round(float(np.mean(log_mag)), 4),
            "max_log_magnitude": round(max_val, 4),
            "spectral_flatness_proxy": round(
                float(np.exp(np.mean(np.log(magnitude + 1e-8))) / (np.mean(magnitude) + 1e-8)), 6
            ),
        },
        "radial_profile": radial_profile,
        "explanation": (
            "Low-frequency energy captures smooth tonal gradients and global structure; "
            "mid-frequency energy captures edges and textures; high-frequency energy captures fine detail, sensor noise, or sharpening/compression artifacts. "
            "Frequency patterns alone do not prove AI generation."
        ),
    }
