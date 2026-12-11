from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import (
    AgentExecutionRecord,
    AnalysisRecord,
    EvidenceRecord,
    ImageRecord,
)
from app.schemas.analysis import (
    AgentExecutionSchema,
    AssessmentResultSchema,
    DetectionResultSchema,
    EvidenceItemSchema,
    ExplainabilityResultSchema,
    ExplanationResultSchema,
    FullAnalysisResponse,
    ReportSummarySchema,
)
from app.services.event_manager import get_event_manager
from app.services.report_generator import generate_investigation_reports
from app.utils.security import new_id


ORDERED_AGENTS = [
    "detection_agent",
    "metadata_agent",
    "forensic_agent",
    "explainability_agent",
    "llm_analysis_agent",
    "report_agent",
]


def report_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.started",
        agent_id="report_agent",
        status="running",
        message="Compiling structured JSON and multi-page PDF forensic report...",
    )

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
    assessment = (
        AssessmentResultSchema.model_validate(state["final_assessment"])
        if state.get("final_assessment")
        else None
    )
    explanation = (
        ExplanationResultSchema.model_validate(state["llm_explanation"])
        if state.get("llm_explanation")
        else None
    )
    evidence_items = [EvidenceItemSchema.model_validate(e) for e in (state.get("evidence_items") or [])]

    # Build preliminary report agent record so it appears in the exported report
    report_rec_prelim = {
        "agent_id": "report_agent",
        "agent_name": "Report Agent",
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": 0,
        "task": "Compile JSON & PDF forensic reports and persist database state",
        "responsibilities": [
            "Aggregate validated results and evidence",
            "Generate structured JSON and ReportLab PDF",
            "Persist investigation records to SQLite",
        ],
        "input_summary": f"analysis_id={analysis_id}",
        "tools_executed": ["JSONSerializer", "ReportLabPDFBuilder", "SQLiteRepository"],
        "output_summary": "Report artifacts generated.",
        "evidence_ids": [],
        "warnings": [],
        "error": None,
    }

    records_map = dict(state.get("agent_execution_records") or {})
    records_map["report_agent"] = report_rec_prelim
    agent_exec_schemas = [
        AgentExecutionSchema.model_validate(records_map[aid])
        for aid in ORDERED_AGENTS
        if aid in records_map
    ]

    overall_status = "completed"
    if detection is None or detection.status != "completed" or state.get("errors"):
        overall_status = "partial"

    completed_at = datetime.now(timezone.utc)
    started_dt = datetime.fromisoformat(state["started_at"])
    total_dur_ms = int((completed_at - started_dt).total_seconds() * 1000)

    report_summary_dict: dict[str, Any] = {
        "report_id": None,
        "pdf_available": False,
        "json_available": False,
        "pdf_url": None,
        "json_url": None,
    }
    report_error: str | None = None

    with SessionLocal() as db:
        image = db.get(ImageRecord, image_id)
        analysis = db.get(AnalysisRecord, analysis_id)
        if image is not None and analysis is not None:
            image_info = (state.get("metadata_result") or {}).get("file_information") or {
                "image_id": image.id,
                "filename": image.original_filename,
                "format": image.file_format,
                "mime_type": image.mime_type,
                "size_bytes": image.size_bytes,
                "width": image.width,
                "height": image.height,
                "sha256": image.sha256,
                "variant_type": image.variant_type,
                "parent_image_id": image.parent_image_id,
            }

            full_resp = FullAnalysisResponse(
                analysis_id=analysis_id,
                image_id=image_id,
                image_variant=state.get("image_variant", "original"),
                is_demo=bool(analysis.is_demo),
                status=overall_status,  # type: ignore[arg-type]
                created_at=started_dt,
                completed_at=completed_at,
                duration_ms=total_dur_ms,
                image_info=image_info,
                detection=detection,
                explainability=explainability,
                metadata=state.get("metadata_result"),
                provenance=state.get("provenance_result"),
                forensics=state.get("forensic_result"),
                agent_executions=agent_exec_schemas,
                evidence_items=evidence_items,
                assessment=assessment,
                explanation=explanation,
                report=None,
                warnings=list(state.get("warnings") or []),
                errors=list(state.get("errors") or []),
            )

            try:
                rep_artifacts = generate_investigation_reports(full_resp, image, db, settings=settings)
                report_summary_dict = {
                    "report_id": rep_artifacts["report_id"],
                    "pdf_available": rep_artifacts["pdf_available"],
                    "json_available": rep_artifacts["json_available"],
                    "pdf_url": rep_artifacts["pdf_url"],
                    "json_url": rep_artifacts["json_url"],
                }
                full_resp.report = ReportSummarySchema.model_validate(report_summary_dict)
            except Exception as exc:
                report_error = f"Report generation failed: {exc}"
                full_resp.warnings.append(report_error)

            dur = int((time.perf_counter() - t0) * 1000)
            report_rec_prelim["duration_ms"] = dur
            report_rec_prelim["completed_at"] = datetime.now(timezone.utc).isoformat()
            if report_error:
                report_rec_prelim["status"] = "failed"
                report_rec_prelim["error"] = report_error
                report_rec_prelim["output_summary"] = report_error
            else:
                report_rec_prelim["output_summary"] = (
                    f"Generated PDF & JSON reports (id={report_summary_dict['report_id']})."
                )
            full_resp.agent_executions = [
                AgentExecutionSchema.model_validate(
                    report_rec_prelim if aid == "report_agent" else records_map[aid]
                )
                for aid in ORDERED_AGENTS
                if aid in records_map
            ]

            # Persist normalized AgentExecutionRecord & EvidenceRecord rows
            for ag in full_resp.agent_executions:
                db.add(
                    AgentExecutionRecord(
                        id=new_id("agx"),
                        analysis_id=analysis_id,
                        agent_name=ag.agent_name,
                        status=ag.status,
                        started_at=ag.started_at,
                        completed_at=ag.completed_at,
                        duration_ms=ag.duration_ms,
                        input_summary=ag.input_summary,
                        output_summary=ag.output_summary,
                        error_message=ag.error,
                    )
                )
            for ev in evidence_items:
                db.add(
                    EvidenceRecord(
                        id=new_id("evr"),
                        analysis_id=analysis_id,
                        evidence_id=ev.evidence_id,
                        source_agent=ev.source_agent,
                        evidence_type=ev.evidence_type,
                        observation=ev.observation,
                        measured_value=ev.measured_value,
                        verification_status=ev.verification_status,
                        limitations=ev.limitations,
                    )
                )

            analysis.status = overall_status
            analysis.model_version = detection.model_version if detection else None
            analysis.classifier_prediction = detection.prediction if detection else None
            analysis.authentic_probability = detection.authentic_probability if detection else None
            analysis.ai_probability = detection.ai_probability if detection else None
            analysis.final_assessment = assessment.classification if assessment else "inconclusive"
            analysis.requires_review = assessment.requires_review if assessment else False
            analysis.completed_at = completed_at
            analysis.duration_ms = total_dur_ms
            analysis.result_json = full_resp.model_dump_json()

            if report_error:
                events.emit(
                    analysis_id=analysis_id,
                    event_type="agent.failed",
                    agent_id="report_agent",
                    status="failed",
                    message=report_error,
                    duration_ms=dur,
                )
            else:
                events.emit(
                    analysis_id=analysis_id,
                    event_type="artifact.created",
                    agent_id="report_agent",
                    status="completed",
                    message=f"Report {report_summary_dict['report_id']} created.",
                    duration_ms=dur,
                )
                events.emit(
                    analysis_id=analysis_id,
                    event_type="agent.completed",
                    agent_id="report_agent",
                    status="completed",
                    message=report_rec_prelim["output_summary"],
                    duration_ms=dur,
                )

            terminal_event = "analysis.completed" if overall_status == "completed" else "analysis.partial"
            events.emit(
                analysis_id=analysis_id,
                event_type=terminal_event,
                status=overall_status,
                message=f"Investigation finished with status '{overall_status}' ({assessment.display_label if assessment else 'Inconclusive'}).",
                duration_ms=total_dur_ms,
            )

            persisted_events = [e.model_dump(mode="json") for e in events.get_events(analysis_id)]
            analysis.events_json = json.dumps(persisted_events)
            db.commit()

    return {
        "report_artifacts": report_summary_dict,
        "completed_at": completed_at.isoformat(),
        "agent_execution_records": {"report_agent": report_rec_prelim},
    }
