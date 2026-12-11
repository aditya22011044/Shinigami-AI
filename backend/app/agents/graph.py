from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.detection_agent import detection_agent_node
from app.agents.explainability_agent import (
    explainability_agent_node,
    explainability_skip_node,
)
from app.agents.forensic_agent import forensic_agent_node
from app.agents.llm_analysis_agent import llm_analysis_agent_node
from app.agents.metadata_agent import metadata_agent_node
from app.agents.report_agent import report_agent_node
from app.agents.state import InvestigationState
from app.database.connection import SessionLocal
from app.database.entities import AnalysisRecord, ImageRecord
from app.schemas.analysis import (
    DetectionResultSchema,
    ExplainabilityResultSchema,
)
from app.services.assessment_policy import evaluate_assessment_policy
from app.services.event_manager import get_event_manager
from app.services.evidence_manager import build_evidence_items


AGENT_DISPLAY_NAMES = {
    "detection_agent": "Detection Agent",
    "metadata_agent": "Metadata Agent",
    "forensic_agent": "Forensic Agent",
    "explainability_agent": "Explainability Agent",
    "llm_analysis_agent": "LLM Analysis Agent",
    "report_agent": "Report Agent",
}


def validate_input_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    events = get_event_manager()

    events.emit(
        analysis_id=analysis_id,
        event_type="analysis.started",
        status="running",
        message=f"Investigation {analysis_id} started for image {image_id}.",
    )

    pending_records: dict[str, dict[str, Any]] = {}
    for aid, aname in AGENT_DISPLAY_NAMES.items():
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.pending",
            agent_id=aid,
            status="pending",
            message=f"{aname} queued.",
        )
        pending_records[aid] = {
            "agent_id": aid,
            "agent_name": aname,
            "status": "pending",
            "task": f"Execute {aname}",
        }

    with SessionLocal() as db:
        img = db.get(ImageRecord, image_id)
        analysis = db.get(AnalysisRecord, analysis_id)
        if analysis is not None:
            analysis.status = "running"
            db.commit()
        if img is None:
            return {
                "errors": [f"Uploaded image '{image_id}' not found."],
                "agent_execution_records": pending_records,
            }
        return {
            "original_image_reference": img.parent_image_id or img.id,
            "agent_execution_records": pending_records,
        }


def explainability_gate_node(state: InvestigationState) -> dict[str, Any]:
    """Synchronization gate after parallel Detection & Metadata agents."""
    return {}


def route_after_detection_and_metadata(state: InvestigationState) -> str:
    cfg = state.get("analysis_configuration") or {}
    det = state.get("detection_result") or {}
    if cfg.get("enable_explainability", True) and det.get("status") == "completed":
        return "explainability_agent"
    return "explainability_skip"


def evidence_aggregation_node(state: InvestigationState) -> dict[str, Any]:
    det = (
        DetectionResultSchema.model_validate(state["detection_result"])
        if state.get("detection_result")
        else None
    )
    exp = (
        ExplainabilityResultSchema.model_validate(state["explainability_result"])
        if state.get("explainability_result")
        else None
    )
    image_info = (state.get("metadata_result") or {}).get("file_information") or {
        "image_id": state["image_id"],
        "variant_type": state.get("image_variant", "original"),
        "parent_image_id": state.get("original_image_reference"),
    }
    items = build_evidence_items(
        image_info=image_info,
        detection=det,
        explainability=exp,
        metadata=state.get("metadata_result"),
        provenance=state.get("provenance_result"),
        forensics=state.get("forensic_result"),
    )
    return {"evidence_items": [item.model_dump(mode="json") for item in items]}


def assessment_policy_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    events = get_event_manager()

    det = (
        DetectionResultSchema.model_validate(state["detection_result"])
        if state.get("detection_result")
        else None
    )
    from app.schemas.analysis import EvidenceItemSchema

    ev_items = [EvidenceItemSchema.model_validate(e) for e in (state.get("evidence_items") or [])]
    image_info = (state.get("metadata_result") or {}).get("file_information") or {
        "image_id": state["image_id"],
        "variant_type": state.get("image_variant", "original"),
    }

    assessment = evaluate_assessment_policy(
        image_info=image_info,
        detection=det,
        provenance=state.get("provenance_result"),
        evidence_items=ev_items,
    )

    events.emit(
        analysis_id=analysis_id,
        event_type="assessment.created",
        status="completed",
        message=f"Deterministic assessment: {assessment.display_label}",
        output_summary=assessment.rationale,
    )

    return {
        "final_assessment": assessment.model_dump(mode="json"),
        "requires_review": assessment.requires_review,
        "supporting_evidence": [e.model_dump(mode="json") for e in assessment.supporting_evidence],
        "conflicting_evidence": [e.model_dump(mode="json") for e in assessment.conflicting_evidence],
    }


def build_investigation_graph():
    builder = StateGraph(InvestigationState)

    builder.add_node("validate_input", validate_input_node)
    builder.add_node("detection_agent", detection_agent_node)
    builder.add_node("metadata_agent", metadata_agent_node)
    builder.add_node("explainability_gate", explainability_gate_node)
    builder.add_node("explainability_agent", explainability_agent_node)
    builder.add_node("explainability_skip", explainability_skip_node)
    builder.add_node("forensic_agent", forensic_agent_node)
    builder.add_node("evidence_aggregation", evidence_aggregation_node)
    builder.add_node("assessment_policy", assessment_policy_node)
    builder.add_node("llm_analysis_agent", llm_analysis_agent_node)
    builder.add_node("report_agent", report_agent_node)

    builder.add_edge(START, "validate_input")

    # Parallel fan-out: Detection & Metadata execute concurrently
    builder.add_edge("validate_input", "detection_agent")
    builder.add_edge("validate_input", "metadata_agent")

    # Fan-in join barrier before conditional Explainability routing
    builder.add_edge(["detection_agent", "metadata_agent"], "explainability_gate")
    builder.add_conditional_edges(
        "explainability_gate",
        route_after_detection_and_metadata,
        {
            "explainability_agent": "explainability_agent",
            "explainability_skip": "explainability_skip",
        },
    )

    builder.add_edge("explainability_agent", "forensic_agent")
    builder.add_edge("explainability_skip", "forensic_agent")
    builder.add_edge("forensic_agent", "evidence_aggregation")
    builder.add_edge("evidence_aggregation", "assessment_policy")
    builder.add_edge("assessment_policy", "llm_analysis_agent")
    builder.add_edge("llm_analysis_agent", "report_agent")
    builder.add_edge("report_agent", END)

    return builder.compile()


_compiled_graph = None


def get_investigation_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_investigation_graph()
    return _compiled_graph


def execute_investigation(initial_state: InvestigationState) -> InvestigationState:
    graph = get_investigation_graph()
    try:
        return graph.invoke(initial_state)
    except Exception as exc:
        analysis_id = initial_state["analysis_id"]
        events = get_event_manager()
        events.emit(
            analysis_id=analysis_id,
            event_type="analysis.failed",
            status="failed",
            message=f"Investigation failed unexpectedly: {exc}",
        )
        with SessionLocal() as db:
            rec = db.get(AnalysisRecord, analysis_id)
            if rec is not None:
                rec.status = "failed"
                rec.error_summary = str(exc)
                rec.completed_at = datetime.now(timezone.utc)
                db.commit()
        raise
