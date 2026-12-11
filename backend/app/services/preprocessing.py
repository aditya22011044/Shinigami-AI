from __future__ import annotations

from typing import Any

import numpy as np
import torch
from PIL import Image, ImageOps
from torchvision import transforms


def preprocess_image_for_model(
    image: Image.Image,
    input_size: tuple[int, int] = (224, 224),
    mean: list[float] | tuple[float, ...] = (0.485, 0.456, 0.406),
    std: list[float] | tuple[float, ...] = (0.229, 0.224, 0.225),
    resize_strategy: str = "resize",
) -> tuple[torch.Tensor, dict[str, Any]]:
    """
    Apply EXIF orientation, convert to RGB, resize deterministically, normalize, and batch.
    Returns (tensor[1, 3, H, W], spatial_alignment_metadata).
    """
    oriented = ImageOps.exif_transpose(image).convert("RGB")
    orig_w, orig_h = oriented.size
    target_h, target_w = int(input_size[0]), int(input_size[1])

    crop_box: tuple[int, int, int, int] = (0, 0, orig_w, orig_h)
    if resize_strategy == "resize_center_crop":
        short_side = min(orig_w, orig_h)
        left = (orig_w - short_side) // 2
        top = (orig_h - short_side) // 2
        crop_box = (left, top, left + short_side, top + short_side)
        processed = oriented.crop(crop_box).resize((target_w, target_h), Image.Resampling.BILINEAR)
    else:
        processed = oriented.resize((target_w, target_h), Image.Resampling.BILINEAR)

    tensor_transform = transforms.Compose(
        [
            transforms.ToTensor(),
            transforms.Normalize(mean=list(mean), std=list(std)),
        ]
    )
    tensor = tensor_transform(processed).unsqueeze(0)

    metadata = {
        "original_size": [orig_w, orig_h],
        "input_size": [target_h, target_w],
        "resize_strategy": resize_strategy,
        "crop_box": list(crop_box),
        "normalization_mean": list(mean),
        "normalization_std": list(std),
        "exif_orientation_applied": True,
    }
    return tensor, metadata


def pil_from_oriented_path(path) -> Image.Image:
    with Image.open(path) as img:
        return ImageOps.exif_transpose(img).convert("RGB")
