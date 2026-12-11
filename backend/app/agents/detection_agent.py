from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import ImageRecord
from app.services.event_manager import get_event_manager
from app.services.inference import run_detection_inference


def detection_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    model_id = state["selected_model"]
    cfg = state.get("analysis_configuration") or {}
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.started",
        agent_id="detection_agent",
        status="running",
        message=f"Running deep learning inference with {model_id}...",
    )

    warnings: list[str] = []
    errors: list[str] = []

    with SessionLocal() as db:
        image = db.get(ImageRecord, image_id)
        if image is None:
            dur = int((time.perf_counter() - t0) * 1000)
            rec = {
                "agent_id": "detection_agent",
                "agent_name": "Detection Agent",
                "status": "failed",
                "started_at": started.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "duration_ms": dur,
                "task": f"Execute {model_id} authenticity classifier",
                "responsibilities": [
                    "Validate model checkpoint and class mapping",
                    "Preprocess image and run PyTorch inference",
                    "Apply decision thresholds and record probabilities",
                ],
                "input_summary": f"image_id={image_id}, model_id={model_id}",
                "tools_executed": ["ModelRegistry", "ImagePreprocessor"],
                "output_summary": "Image record missing.",
                "evidence_ids": [],
                "warnings": [],
                "error": "Image record not found in database.",
            }
            events.emit(
                analysis_id=analysis_id,
                event_type="agent.failed",
                agent_id="detection_agent",
                status="failed",
                message="Detection Agent failed: image not found.",
                duration_ms=dur,
            )
            return {
                "detection_result": None,
                "errors": ["Detection Agent: Image record not found."],
                "agent_execution_records": {"detection_agent": rec},
            }

        det = run_detection_inference(
            image=image,
            model_id=model_id,
            authentic_threshold=cfg.get("authentic_threshold", settings.AUTHENTIC_THRESHOLD),
            ai_generated_threshold=cfg.get("ai_generated_threshold", settings.AI_GENERATED_THRESHOLD),
            settings=settings,
        )

    dur = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    if det.status == "completed":
        status = "completed"
        out_summary = (
            f"Prediction: {det.prediction} "
            f"(AI={det.ai_probability:.1%}, Authentic={det.authentic_probability:.1%}) "
            f"via {det.model_name}."
        )
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.completed",
            agent_id="detection_agent",
            status="completed",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )
    elif det.status in ("model_not_configured", "invalid_checkpoint", "unsupported_configuration"):
        status = "skipped"
        out_summary = f"Detection unavailable ({det.status}): {det.error}"
        warnings.append(out_summary)
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.skipped",
            agent_id="detection_agent",
            status="skipped",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )
    else:
        status = "failed"
        out_summary = det.error or "Inference failed."
        errors.append(out_summary)
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.failed",
            agent_id="detection_agent",
            status="failed",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )

    rec = {
        "agent_id": "detection_agent",
        "agent_name": "Detection Agent",
        "status": status,
        "started_at": started.isoformat(),
        "completed_at": completed.isoformat(),
        "duration_ms": dur,
        "task": f"Classify image using {det.model_name}",
        "responsibilities": [
            "Validate checkpoint manifest & SHA-256",
            "Preprocess RGB tensor with EXIF orientation handling",
            "Run calibrated/uncalibrated binary inference",
        ],
        "input_summary": f"image_id={image_id}, model={model_id}",
        "tools_executed": ["ModelRegistry", "PreprocessingService", "PyTorchInference"],
        "output_summary": out_summary,
        "evidence_ids": [],
        "warnings": list(det.warnings),
        "error": det.error,
    }

    return {
        "detection_result": det.model_dump(mode="json"),
        "warnings": warnings + list(det.warnings),
        "errors": errors,
        "agent_execution_records": {"detection_agent": rec},
    }
