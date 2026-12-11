from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import ImageRecord
from app.schemas.analysis import (
    AssessmentResultSchema,
    DetectionResultSchema,
    EvidenceItemSchema,
    ExplainabilityResultSchema,
)
from app.services.event_manager import get_event_manager
from app.services.image_storage import get_image_file_path
from app.services.llm_provider import build_deterministic_explanation, generate_llm_explanation


def llm_analysis_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    cfg = state.get("analysis_configuration") or {}
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()

    detection = (
        DetectionResultSchema.model_validate(state["detection_result"])
        if state.get("detection_result")
        else None
    )
    explainability = (
        ExplainabilityResultSchema.model_validate(state["explainability_result"])
        if state.get("explainability_result")
        else None
    )
    assessment = AssessmentResultSchema.model_validate(state["final_assessment"])
    evidence_items = [EvidenceItemSchema.model_validate(e) for e in (state.get("evidence_items") or [])]

    enable_llm = cfg.get("enable_llm", True) and settings.ENABLE_LLM_EXPLANATION and settings.LLM_PROVIDER != "disabled"

    if enable_llm:
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.started",
            agent_id="llm_analysis_agent",
            status="running",
            message=f"Synthesizing evidence-grounded narrative via {settings.LLM_PROVIDER}...",
        )
        img_path = None
        if settings.ENABLE_EXTERNAL_IMAGE_SHARING:
            with SessionLocal() as db:
                img_rec = db.get(ImageRecord, state["image_id"])
                if img_rec:
                    img_path = get_image_file_path(img_rec, settings)
        explanation = generate_llm_explanation(
            detection=detection,
            explainability=explainability,
            metadata=state.get("metadata_result"),
            provenance=state.get("provenance_result"),
            forensics=state.get("forensic_result"),
            assessment=assessment,
            evidence_items=evidence_items,
            settings=settings,
            image_path=img_path,
        )
    else:
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.started",
            agent_id="llm_analysis_agent",
            status="running",
            message="Generating deterministic rule-based forensic explanation...",
        )
        explanation = build_deterministic_explanation(
            detection=detection,
            explainability=explainability,
            metadata=state.get("metadata_result"),
            provenance=state.get("provenance_result"),
            forensics=state.get("forensic_result"),
            assessment=assessment,
            evidence_items=evidence_items,
            reason="LLM explanation disabled or provider not configured; generated deterministic rule-based narrative.",
        )

    dur = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)
    out_summary = (
        f"Generated {explanation.generation_method} narrative "
        f"referencing {len(explanation.evidence_references)} evidence item(s)."
    )

    events.emit(
        analysis_id=analysis_id,
        event_type="agent.completed",
        agent_id="llm_analysis_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )

    rec = {
        "agent_id": "llm_analysis_agent",
        "agent_name": "LLM Analysis Agent",
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": completed.isoformat(),
        "duration_ms": dur,
        "task": "Generate evidence-grounded explanation preserving deterministic policy",
        "responsibilities": [
            "Validate evidence references against recorded evidence IDs",
            "Explain classifier, metadata, provenance, and forensic findings",
            "Fall back cleanly to deterministic narrative if LLM is unavailable",
        ],
        "input_summary": f"evidence_count={len(evidence_items)}, provider={settings.LLM_PROVIDER}",
        "tools_executed": ["LLMProviderInterface" if explanation.generation_method == "llm" else "DeterministicNarrativeBuilder"],
        "output_summary": out_summary,
        "evidence_ids": list(explanation.evidence_references),
        "warnings": list(explanation.warnings),
        "error": None,
    }

    return {
        "llm_explanation": explanation.model_dump(mode="json"),
        "warnings": list(explanation.warnings),
        "agent_execution_records": {"llm_analysis_agent": rec},
    }
