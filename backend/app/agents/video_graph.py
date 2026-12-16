from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.video_agents import (
    assessment_policy_node,
    detection_agent_node,
    evidence_aggregation_node,
    explainability_agent_node,
    forensic_agent_node,
    llm_analysis_agent_node,
    metadata_agent_node,
    report_agent_node,
    validate_input_node,
)
from app.agents.video_state import VideoInvestigationState
from app.database.connection import SessionLocal
from app.database.entities import VideoInvestigationRecord
from app.services.event_manager import get_event_manager


def _gate_node(state: VideoInvestigationState) -> dict[str, Any]:
    """Synchronization gate after parallel Detection & Metadata agents."""
    return {}


def route_after_detection_and_metadata(state: VideoInvestigationState) -> str:
    cfg = state.get("processing_configuration") or {}
    det = state.get("detection_result") or {}
    if cfg.get("enable_explainability", True) and det.get("status") == "completed":
        return "explainability_agent"
    return "explainability_skip"


def _explainability_skip_node(state: VideoInvestigationState) -> dict[str, Any]:
    return {
        "explainability_result": {
            "status": "skipped",
            "method": "Grad-CAM",
            "target_layer": None,
            "available_frames": 0,
            "frames": [],
            "artifacts": [],
            "temporal_occlusion": None,
            "limitations": [],
            "warning_banner": "",
            "error": None,
        },
        "frames": [],
    }


def build_video_investigation_graph():
    builder = StateGraph(VideoInvestigationState)

    builder.add_node("validate_input", validate_input_node)
    builder.add_node("detection_agent", detection_agent_node)
    builder.add_node("metadata_agent", metadata_agent_node)
    builder.add_node("explainability_gate", _gate_node)
    builder.add_node("explainability_agent", explainability_agent_node)
    builder.add_node("explainability_skip", _explainability_skip_node)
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


_compiled_video_graph = None


def get_video_investigation_graph():
    global _compiled_video_graph
    if _compiled_video_graph is None:
        _compiled_video_graph = build_video_investigation_graph()
    return _compiled_video_graph


def execute_video_investigation(initial_state: VideoInvestigationState) -> VideoInvestigationState:
    graph = get_video_investigation_graph()
    investigation_id = initial_state["investigation_id"]
    try:
        return graph.invoke(initial_state)
    except Exception as exc:  # noqa: BLE001
        events = get_event_manager()
        events.emit(
            analysis_id=investigation_id,
            event_type="analysis.failed",
            status="failed",
            message=f"Video investigation failed unexpectedly: {exc}",
        )
        with SessionLocal() as db:
            rec = db.get(VideoInvestigationRecord, investigation_id)
            if rec is not None:
                rec.status = "failed"
                rec.error_summary = str(exc)
                rec.completed_at = datetime.now(timezone.utc)
                db.commit()
        raise
