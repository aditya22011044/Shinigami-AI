from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps


def _block_boundary_discontinuity(gray: np.ndarray, block_size: int = 8) -> float:
    """Measure average absolute pixel step across 8x8 block boundaries vs interior steps."""
    h, w = gray.shape
    if h < block_size * 2 or w < block_size * 2:
        return 0.0
    dx = np.abs(np.diff(gray, axis=1))
    dy = np.abs(np.diff(gray, axis=0))

    bx_cols = np.arange(block_size - 1, w - 1, block_size)
    by_rows = np.arange(block_size - 1, h - 1, block_size)

    boundary_vals = []
    if len(bx_cols) > 0:
        boundary_vals.append(float(np.mean(dx[:, bx_cols])))
    if len(by_rows) > 0:
        boundary_vals.append(float(np.mean(dy[by_rows, :])))

    interior_h = float(np.mean(dx))
    interior_v = float(np.mean(dy))
    interior = (interior_h + interior_v) / 2.0
    boundary = float(np.mean(boundary_vals)) if boundary_vals else interior
    return round(boundary / max(interior, 1e-6), 4)


def compute_compression_analysis(
    image_path: Path,
    file_format: str,
    ela_output_path: Optional[Path] = None,
    ela_quality: int = 90,
) -> dict[str, Any]:
    """Inspect JPEG quantization tables, 8x8 block boundary discontinuities, and optional ELA heuristic."""
    fmt = (file_format or "").upper()
    with Image.open(image_path) as img:
        img = ImageOps.exif_transpose(img)
        rgb = img.convert("RGB")
        quant_tables = getattr(img, "quantization", None)
        subsampling = img.info.get("subsampling")
        progressive = bool(img.info.get("progressive", False))

        arr = np.asarray(rgb, dtype=np.float32)
        gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        blockiness = _block_boundary_discontinuity(gray)

        ela_stats = None
        if ela_output_path is not None:
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=ela_quality)
            buf.seek(0)
            with Image.open(buf) as resaved:
                resaved_arr = np.asarray(resaved.convert("RGB"), dtype=np.float32)
            diff = np.abs(arr - resaved_arr)
            mean_diff = float(np.mean(diff))
            max_diff = float(np.max(diff))
            # Scale conservatively for visual inspection
            vis = (diff * 12.0).clip(0, 255).astype(np.uint8)
            ela_output_path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(ela_output_path), cv2.cvtColor(vis, cv2.COLOR_RGB2BGR))
            ela_stats = {
                "resave_quality": ela_quality,
                "mean_absolute_error": round(mean_diff, 4),
                "max_absolute_error": round(max_diff, 4),
                "heuristic_note": (
                    "Error Level Analysis (ELA) is a heuristic visualization showing recompression differences. "
                    "It is NOT a reliable AI detector or pixel-level forgery mask and can highlight natural high-contrast edges."
                ),
            }

    if fmt == "JPEG":
        qt_summary = {}
        if isinstance(quant_tables, dict):
            for table_id, values in quant_tables.items():
                vals = list(values) if values is not None else []
                qt_summary[str(table_id)] = {
                    "length": len(vals),
                    "min": min(vals) if vals else None,
                    "max": max(vals) if vals else None,
                    "mean": round(sum(vals) / len(vals), 2) if vals else None,
                    "preview": vals[:16],
                }
        return {
            "format": "JPEG",
            "supported": True,
            "quantization_tables_present": bool(qt_summary),
            "quantization_tables": qt_summary,
            "progressive": progressive,
            "chroma_subsampling": str(subsampling) if subsampling is not None else "unknown",
            "block_boundary_ratio": blockiness,
            "ela": ela_stats,
            "limitations": [
                "8x8 block boundary ratio can be elevated by prior JPEG re-saving, cropping, or sharp edges.",
                "Quantization tables reflect the last encoder that saved the file, not necessarily original capture.",
            ],
        }

    return {
        "format": fmt,
        "supported": False,
        "quantization_tables_present": False,
        "quantization_tables": None,
        "progressive": None,
        "chroma_subsampling": None,
        "block_boundary_ratio": blockiness,
        "ela": ela_stats,
        "unsupported_reason": f"JPEG quantization table inspection is not applicable to {fmt} format.",
        "limitations": [
            f"Input is {fmt}; JPEG-specific quantization table analysis is unavailable.",
            "Block boundary ratio is still reported to check whether a PNG/WEBP was previously derived from a JPEG.",
        ],
    }
