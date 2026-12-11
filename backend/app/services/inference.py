from __future__ import annotations

import time
from typing import Optional

from PIL import Image, ImageOps

from app.config import Settings, get_settings
from app.database.entities import ImageRecord
from app.models.registry import ModelRegistry, get_model_registry
from app.schemas.analysis import DetectionResultSchema
from app.services.image_storage import get_image_file_path


def apply_decision_thresholds(
    ai_prob: float,
    authentic_threshold: float,
    ai_generated_threshold: float,
) -> str:
    if ai_prob <= authentic_threshold:
        return "likely_authentic"
    if ai_prob >= ai_generated_threshold:
        return "likely_ai_generated"
    return "inconclusive"


def run_detection_inference(
    image: ImageRecord,
    model_id: Optional[str] = None,
    authentic_threshold: Optional[float] = None,
    ai_generated_threshold: Optional[float] = None,
    registry: Optional[ModelRegistry] = None,
    settings: Optional[Settings] = None,
) -> DetectionResultSchema:
    settings = settings or get_settings()
    registry = registry or get_model_registry(settings)
    chosen_id = model_id or settings.DEFAULT_MODEL

    auth_th = authentic_threshold if authentic_threshold is not None else settings.AUTHENTIC_THRESHOLD
    ai_th = ai_generated_threshold if ai_generated_threshold is not None else settings.AI_GENERATED_THRESHOLD

    detector = registry.get(chosen_id)
    if detector is None:
        return DetectionResultSchema(
            status="unsupported_configuration",
            model_id=chosen_id,
            model_name=chosen_id,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(registry.device),
            warnings=[f"Unknown model identifier '{chosen_id}'."],
            error=f"Model '{chosen_id}' is not registered.",
        )

    detector.validate_checkpoint()
    info = detector.get_model_info()
    if detector.status != "ready":
        return DetectionResultSchema(
            status=detector.status,  # type: ignore[arg-type]
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(detector.device),
            input_dimensions=info.input_size,
            dataset_info=info.dataset_info,
            evaluation_metrics=info.evaluation_metrics,
            limitations=info.limitations,
            warnings=[
                detector.error_message
                or "Model checkpoint is not configured. Classification unavailable."
            ],
            error=detector.error_message,
        )

    image_path = get_image_file_path(image, settings)
    if not image_path.exists():
        return DetectionResultSchema(
            status="failed",
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(detector.device),
            error="Source image file is missing from storage.",
        )

    t0 = time.perf_counter()
    try:
        with Image.open(image_path) as raw_img:
            oriented = ImageOps.exif_transpose(raw_img).convert("RGB")
            tensor, prep_meta = detector.preprocess(oriented)

        preds = detector.predict(tensor)
        duration_ms = int((time.perf_counter() - t0) * 1000)

        auth_p = float(preds["authentic_probability"])
        ai_p = float(preds["ai_probability"])
        if not (0.0 <= auth_p <= 1.0 and 0.0 <= ai_p <= 1.0 and abs((auth_p + ai_p) - 1.0) < 1e-3):
            raise ValueError("Validated softmax probabilities failed sanity check.")

        prediction = apply_decision_thresholds(ai_p, auth_th, ai_th)
        warnings: list[str] = []
        if preds["calibration_status"] == "uncalibrated":
            warnings.append(
                "Model probabilities are uncalibrated raw softmax outputs and must not be interpreted as calibrated statistical confidence."
            )
        if image.variant_type == "enhanced":
            warnings.append(
                "This analysis was run on an enhanced derivative image; enhancement may introduce or amplify artifacts."
            )

        return DetectionResultSchema(
            status="completed",
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            prediction=prediction,  # type: ignore[arg-type]
            raw_label="ai_generated" if ai_p >= 0.5 else "authentic",
            authentic_probability=round(auth_p, 6),
            ai_probability=round(ai_p, 6),
            raw_authentic_probability=round(float(preds["raw_authentic_probability"]), 6),
            raw_ai_probability=round(float(preds["raw_ai_probability"]), 6),
            calibration_status=preds["calibration_status"],
            calibration_temperature=preds["calibration_temperature"],
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            inference_duration_ms=duration_ms,
            device=str(detector.device),
            input_dimensions=info.input_size,
            preprocessing_config=prep_meta,
            dataset_info=info.dataset_info,
            evaluation_metrics=info.evaluation_metrics,
            limitations=info.limitations,
            warnings=warnings,
        )
    except Exception as exc:
        return DetectionResultSchema(
            status="failed",
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(detector.device),
            error=f"Inference failed: {exc}",
        )
