from __future__ import annotations

import time
from typing import Any, Optional

from PIL import Image, ImageOps

from app.config import Settings, get_settings
from app.database.entities import ImageRecord
from app.models.base import BaseAIDetector
from app.models.registry import ModelRegistry, get_model_registry
from app.schemas.analysis import DetectionResultSchema
from app.services.image_storage import get_image_file_path


# Known modern generative-AI tools, matched against embedded metadata / XMP / PNG
# text chunks. Ordered from most specific to most generic.
KNOWN_GENERATORS: list[tuple[str, tuple[str, ...]]] = [
    ("Automatic1111 / Stable Diffusion WebUI", ("stable-diffusion-webui", "automatic1111", "sd-webui", "a1111")),
    ("ComfyUI", ("comfyui",)),
    ("InvokeAI", ("invokeai",)),
    ("Fooocus", ("fooocus",)),
    ("Stable Diffusion", ("stable diffusion", "stable-diffusion", "sdxl", "sd_xl")),
    ("Midjourney", ("midjourney",)),
    ("DALL·E (OpenAI)", ("dall-e", "dall·e", "dalle")),
    ("Adobe Firefly", ("firefly",)),
    ("Black Forest Labs Flux", ("flux.1", "black forest labs", "bfl flux")),
    ("Leonardo.Ai", ("leonardo.ai", "leonardo ai")),
    ("Ideogram", ("ideogram",)),
    ("NovelAI", ("novelai",)),
    ("Playground AI", ("playground ai", "playgroundai")),
    ("Kandinsky", ("kandinsky",)),
    ("Google Imagen", ("imagen",)),
    ("Runway", ("runwayml", "runway ml")),
    ("Bing Image Creator", ("bing image creator",)),
    ("Canva", ("canva",)),
    ("Picsart", ("picsart",)),
]


def _extract_metadata_blob(image_path) -> tuple[str, bool]:
    """Read embedded metadata (EXIF/IPTC/XMP/PNG-text) as a lowercased blob for tool attribution."""
    candidates: list[str] = []
    try:
        with Image.open(image_path) as img:
            img.load()
            try:
                exif = img.getexif()
                for _tag_id, val in exif.items():
                    if isinstance(val, bytes):
                        val = val.decode("utf-8", errors="replace")
                    candidates.append(str(val))
                try:
                    ifd = exif.get_ifd(0x8769)  # Exif sub-IFD (UserComment, Software, etc.)
                    for _tag_id, val in ifd.items():
                        candidates.append(str(val))
                except Exception:
                    pass
            except Exception:
                pass

            for key, val in img.info.items():
                if key in (
                    "parameters",
                    "Comment",
                    "Description",
                    "prompt",
                    "workflow",
                    "Software",
                    "XML:com.adobe.xmp",
                    "xmp",
                    "exif",
                ):
                    if isinstance(val, bytes):
                        try:
                            val = val.decode("utf-8", errors="replace")
                        except Exception:
                            continue
                    candidates.append(str(val))
    except Exception:
        pass

    # Fallback: scan the leading bytes of the file for XMP/EXIF-style ASCII payloads
    # (JPEG APP1 segments are not always surfaced by Pillow's img.info).
    try:
        raw = image_path.read_bytes()[:524288]
        candidates.append(raw.decode("latin-1", errors="ignore"))
    except Exception:
        pass

    blob = " \n ".join(candidates).lower()
    return blob, bool(blob and blob.strip())


def _attribute_generator(image: ImageRecord, settings: Settings) -> tuple[Optional[str], list[str]]:
    """Best-effort generator-tool attribution from descriptive metadata only."""
    notes: list[str] = []
    image_path = get_image_file_path(image, settings)
    if not image_path.exists():
        notes.append("Source image file unavailable; generator attribution could not be attempted.")
        return None, notes

    blob, has_metadata = _extract_metadata_blob(image_path)

    for tool, keys in KNOWN_GENERATORS:
        for key in keys:
            if key in blob:
                return tool, notes

    if "trainedalgorithmicmedia" in blob:
        return "Declared AI-generative content (IPTC/C2PA digitalSourceType)", notes

    if not has_metadata:
        notes.append(
            "No embedded metadata was available to attribute the generating tool; "
            "the exact modern AI tool could not be identified."
        )
    return None, notes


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


def _run_single_detector(
    image: ImageRecord,
    detector: BaseAIDetector,
    auth_th: float,
    ai_th: float,
    settings: Settings,
) -> DetectionResultSchema:
    """Execute one detector end-to-end and return its DetectionResultSchema."""
    detector.validate_checkpoint()
    info = detector.get_model_info()
    if detector.status != "ready":
        return DetectionResultSchema(
            status=detector.status,  # type: ignore[arg-type]
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            detection_mode="single_model",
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
            detection_mode="single_model",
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
            detection_mode="single_model",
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
            detection_mode="single_model",
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(detector.device),
            error=f"Inference failed: {exc}",
        )


def _stage_summary(role: str, result: DetectionResultSchema) -> dict[str, Any]:
    return {
        "stage": role,
        "model_id": result.model_id,
        "model_name": result.model_name,
        "status": result.status,
        "prediction": result.prediction,
        "generator_family": result.generator_family,
        "ai_probability": result.ai_probability,
        "authentic_probability": result.authentic_probability,
    }


def _run_cascade(
    image: ImageRecord,
    auth_th: float,
    ai_th: float,
    registry: ModelRegistry,
    settings: Settings,
) -> DetectionResultSchema:
    """
    Two-stage routing pipeline:
      Stage 1 - GAN-specialist gate (best of notebooks 03/04/05, i.e. ConvNeXt-Tiny).
                If it flags AI-generated -> the image is reported as GAN-generated.
      Stage 2 - Modern-AI detector (HuggingFace transformer). Runs only when the gate
                reports authentic. If it flags AI-generated -> reported as a modern AI
                tool (name attributed from metadata where possible). If it also reports
                authentic -> reported as a real image.
    """
    gate_id = settings.GAN_GATE_MODEL
    modern_id = settings.MODERN_AI_MODEL
    stages: list[dict[str, Any]] = []

    gate = registry.get(gate_id)
    if gate is not None:
        gate_result = _run_single_detector(image, gate, auth_th, ai_th, settings)
    else:
        gate_result = DetectionResultSchema(
            status="unsupported_configuration",
            model_id=gate_id,
            model_name=gate_id,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(registry.device),
            error=f"GAN gate model '{gate_id}' is not registered.",
        )
    stages.append(_stage_summary("gan_gate", gate_result))

    # Stage 1 decisive: GAN-family artifacts detected.
    if gate_result.status == "completed" and gate_result.prediction == "likely_ai_generated":
        gate_result.detection_mode = "cascade"
        gate_result.generator_family = "gan"
        gate_result.generator_attribution = (
            f"AI-generated by a GAN-family generator (detected by the GAN-specialist gate: {gate_result.model_name})."
        )
        gate_result.cascade_stages = stages
        gate_result.warnings.append(
            "Cascade: the GAN-specialist gate flagged AI-generated content; the modern-AI stage was skipped."
        )
        return gate_result

    # Stage 2: gate reported authentic (or was inconclusive/unavailable) -> modern detector.
    modern = registry.get(modern_id)
    if modern is not None:
        modern_result = _run_single_detector(image, modern, auth_th, ai_th, settings)
    else:
        modern_result = DetectionResultSchema(
            status="model_not_configured",
            model_id=modern_id,
            model_name=modern_id,
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(registry.device),
            error=f"Modern-AI detector '{modern_id}' is not registered.",
        )
    stages.append(_stage_summary("modern_ai", modern_result))

    gate_ok = gate_result.status == "completed"
    modern_ok = modern_result.status == "completed"

    if not gate_ok and not modern_ok:
        gate_result.detection_mode = "cascade"
        gate_result.generator_family = "unknown"
        gate_result.cascade_stages = stages
        gate_result.warnings.append(
            "Cascade: neither the GAN gate nor the modern-AI detector was available."
        )
        return gate_result

    if modern_ok and modern_result.prediction == "likely_ai_generated":
        tool, notes = _attribute_generator(image, settings)
        modern_result.detection_mode = "cascade"
        modern_result.generator_family = "modern_ai"
        if tool:
            modern_result.generator_attribution = (
                f"AI-generated by a modern (diffusion/transformer) tool: {tool} "
                "(attributed from embedded metadata)."
            )
        else:
            modern_result.generator_attribution = (
                "AI-generated by a modern (diffusion/transformer) AI tool; "
                "the exact tool could not be identified from metadata."
            )
        modern_result.warnings.extend(notes)
        modern_result.warnings.append(
            f"Cascade: GAN gate reported '{gate_result.prediction or gate_result.status}'; "
            "the modern-AI detector flagged AI-generated content."
        )
        modern_result.cascade_stages = stages
        return modern_result

    # Neither stage flagged AI: promote to the most decisive base result.
    base = gate_result if gate_ok else modern_result
    base.detection_mode = "cascade"
    base.cascade_stages = stages

    gate_auth = gate_ok and gate_result.prediction == "likely_authentic"
    modern_auth = modern_ok and modern_result.prediction == "likely_authentic"

    if gate_auth and modern_auth:
        base.prediction = "likely_authentic"
        base.generator_family = "real"
        base.generator_attribution = (
            "Real image: both the GAN-specialist gate and the modern-AI detector classified it as authentic."
        )
    else:
        base.prediction = "inconclusive"
        base.generator_family = "unknown"
        base.generator_attribution = "Inconclusive cascade result; human review recommended."
    base.warnings.append(
        "Cascade: the image passed the GAN gate and the modern-AI detector without a conclusive AI signal."
    )
    return base


def run_detection_inference(
    image: ImageRecord,
    model_id: Optional[str] = None,
    authentic_threshold: Optional[float] = None,
    ai_generated_threshold: Optional[float] = None,
    registry: Optional[ModelRegistry] = None,
    settings: Optional[Settings] = None,
    use_cascade: Optional[bool] = None,
) -> DetectionResultSchema:
    settings = settings or get_settings()
    registry = registry or get_model_registry(settings)

    auth_th = authentic_threshold if authentic_threshold is not None else settings.AUTHENTIC_THRESHOLD
    ai_th = ai_generated_threshold if ai_generated_threshold is not None else settings.AI_GENERATED_THRESHOLD

    cascade_enabled = settings.ENABLE_CASCADE_DETECTION if use_cascade is None else use_cascade
    if cascade_enabled:
        return _run_cascade(image=image, auth_th=auth_th, ai_th=ai_th, registry=registry, settings=settings)

    chosen_id = model_id or settings.DEFAULT_MODEL
    detector = registry.get(chosen_id)
    if detector is None:
        return DetectionResultSchema(
            status="unsupported_configuration",
            model_id=chosen_id,
            model_name=chosen_id,
            detection_mode="single_model",
            thresholds={"authentic": auth_th, "ai_generated": ai_th},
            device=str(registry.device),
            warnings=[f"Unknown model identifier '{chosen_id}'."],
            error=f"Model '{chosen_id}' is not registered.",
        )
    return _run_single_detector(image, detector, auth_th, ai_th, settings)
