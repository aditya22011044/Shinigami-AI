from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import ImageRecord
from app.services.event_manager import get_event_manager
from app.services.gradcam import generate_gradcam_artifacts


def explainability_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    # Prefer the model that actually produced the cascade decision so that Grad-CAM
    # highlights the winning detector; fall back to the requested model.
    model_id = (state.get("detection_result") or {}).get("model_id") or state["selected_model"]
    cfg = state.get("analysis_configuration") or {}
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.started",
        agent_id="explainability_agent",
        status="running",
        message=f"Generating Grad-CAM heatmap and overlay for {model_id}...",
    )

    with SessionLocal() as db:
        image = db.get(ImageRecord, image_id)
        if image is None:
            dur = int((time.perf_counter() - t0) * 1000)
            events.emit(
                analysis_id=analysis_id,
                event_type="agent.failed",
                agent_id="explainability_agent",
                status="failed",
                message="Explainability Agent failed: image missing.",
                duration_ms=dur,
            )
            return {
                "explainability_result": {"status": "failed", "error": "Image missing"},
                "errors": ["Explainability Agent: Image record missing."],
            }

        res = generate_gradcam_artifacts(
            image=image,
            model_id=model_id,
            analysis_id=analysis_id,
            db=db,
            target_class=cfg.get("target_class", "ai_generated"),
            colormap_name=cfg.get("colormap", "inferno"),
            overlay_opacity=0.6,
            settings=settings,
        )

    dur = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    if res.status == "completed":
        out_summary = (
            f"Grad-CAM generated via {res.target_layer} for '{res.target_class}'. "
            f"Top regions: {', '.join(res.influential_regions[:2])}."
        )
        events.emit(
            analysis_id=analysis_id,
            event_type="artifact.created",
            agent_id="explainability_agent",
            status="completed",
            message="Heatmap and overlay artifacts saved.",
            duration_ms=dur,
        )
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.completed",
            agent_id="explainability_agent",
            status="completed",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )
        status = "completed"
    elif res.status in ("skipped", "unavailable"):
        status = "skipped"
        out_summary = "; ".join(res.limitations) or f"Explainability {res.status}."
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.skipped",
            agent_id="explainability_agent",
            status="skipped",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )
    else:
        status = "failed"
        out_summary = res.error or "Grad-CAM failed."
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.failed",
            agent_id="explainability_agent",
            status="failed",
            message=out_summary,
            duration_ms=dur,
            output_summary=out_summary,
        )

    rec = {
        "agent_id": "explainability_agent",
        "agent_name": "Explainability Agent",
        "status": status,
        "started_at": started.isoformat(),
        "completed_at": completed.isoformat(),
        "duration_ms": dur,
        "task": "Compute Grad-CAM spatial attribution heatmap & overlay",
        "responsibilities": [
            "Register forward/backward hooks on model target layer",
            "Compute ReLU-weighted gradient activation map",
            "Align heatmap to original coordinates and render overlay",
        ],
        "input_summary": f"model_id={model_id}, target_class={cfg.get('target_class', 'ai_generated')}",
        "tools_executed": ["GradCAMService", "OpenCVColormap"],
        "output_summary": out_summary,
        "evidence_ids": [],
        "warnings": [],
        "error": res.error,
    }

    return {
        "explainability_result": res.model_dump(mode="json"),
        "agent_execution_records": {"explainability_agent": rec},
    }


def explainability_skip_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    cfg = state.get("analysis_configuration") or {}
    det = state.get("detection_result") or {}
    events = get_event_manager()

    if not cfg.get("enable_explainability", True):
        reason = "Grad-CAM disabled in analysis request."
    else:
        reason = f"Grad-CAM skipped because detection status is '{det.get('status', 'unavailable')}'."

    now = datetime.now(timezone.utc)
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.skipped",
        agent_id="explainability_agent",
        status="skipped",
        message=reason,
        duration_ms=0,
        output_summary=reason,
    )

    rec = {
        "agent_id": "explainability_agent",
        "agent_name": "Explainability Agent",
        "status": "skipped",
        "started_at": now.isoformat(),
        "completed_at": now.isoformat(),
        "duration_ms": 0,
        "task": "Compute Grad-CAM spatial attribution heatmap & overlay",
        "responsibilities": [
            "Verify detection succeeded before computing gradients",
        ],
        "input_summary": f"detection_status={det.get('status', 'unavailable')}",
        "tools_executed": [],
        "output_summary": reason,
        "evidence_ids": [],
        "warnings": [reason],
        "error": None,
    }

    return {
        "explainability_result": {
            "status": "skipped",
            "method": "Grad-CAM",
            "limitations": [reason],
        },
        "agent_execution_records": {"explainability_agent": rec},
    }
