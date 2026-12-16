from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.agents.video_state import VideoInvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import (
    VideoArtifactRecord,
    VideoAssetRecord,
    VideoClipPredictionRecord,
    VideoForensicResultRecord,
    VideoFrameRecord,
    VideoInvestigationRecord,
)
from app.schemas.video import (
    VideoFullInvestigationResponse,
    VideoReportSummarySchema,
)
from app.models.video.registry import get_video_model_registry
from app.services.event_manager import get_event_manager
from app.services.video_evidence import (
    build_video_evidence_items,
    evaluate_video_assessment,
)
from app.services.video_explainability import generate_frame_explanations
from app.services.video_forensics import run_video_forensics
from app.services.video_frames import sample_video_clips
from app.services.video_inference import run_video_detection
from app.services.video_llm import generate_video_llm_explanation
from app.services.video_metadata import extract_video_metadata
from app.services.video_report_generator import generate_video_investigation_reports
from app.services.video_storage import get_video_file_path
from app.utils.security import new_id


VIDEO_AGENT_DISPLAY = {
    "validation_agent": "Input Validation Agent",
    "detection_agent": "Video Detection Agent",
    "metadata_agent": "Metadata Agent",
    "explainability_agent": "Explainability Agent",
    "forensic_agent": "Forensic Agent",
    "assessment_agent": "Assessment Agent",
    "llm_analysis_agent": "LLM Analysis Agent",
    "report_agent": "Report Agent",
}

ORDERED_VIDEO_AGENTS = [
    "validation_agent",
    "detection_agent",
    "metadata_agent",
    "explainability_agent",
    "forensic_agent",
    "assessment_agent",
    "llm_analysis_agent",
    "report_agent",
]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def validate_input_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    video_id = state["video_id"]
    events = get_event_manager()

    events.emit(
        analysis_id=investigation_id,
        event_type="investigation.started",
        status="running",
        message=f"Video investigation {investigation_id} started for asset {video_id}.",
    )

    pending_records: dict[str, dict[str, Any]] = {}
    for aid, aname in VIDEO_AGENT_DISPLAY.items():
        events.emit(
            analysis_id=investigation_id,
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
            "responsibilities": [],
        }

    with SessionLocal() as db:
        rec = db.get(VideoInvestigationRecord, investigation_id)
        if rec is not None:
            rec.status = "running"
            db.commit()
        asset = db.get(VideoAssetRecord, video_id)
        if asset is None:
            return {
                "errors": [f"Uploaded video '{video_id}' not found."],
                "agent_execution_records": pending_records,
            }
        video_info = {
            "video_id": asset.id,
            "original_filename": asset.original_filename,
            "file_format": asset.file_format,
            "mime_type": asset.mime_type,
            "file_size": asset.file_size,
            "width": asset.width,
            "height": asset.height,
            "duration": asset.duration,
            "fps": asset.fps,
            "frame_count": asset.frame_count,
            "codec": asset.codec,
            "sha256": asset.sha256,
            "thumbnail_filename": asset.thumbnail_filename,
        }

    validation_rec = {
        "agent_id": "validation_agent",
        "agent_name": VIDEO_AGENT_DISPLAY["validation_agent"],
        "status": "completed",
        "task": "Validate uploaded asset integrity and initialize the investigation.",
        "responsibilities": ["Verify asset existence", "Confirm immutable SHA-256 digest"],
        "input_summary": f"video_id={video_id}",
        "tools_executed": ["VideoStorageValidator"],
        "output_summary": "Asset validated and registered for analysis.",
        "evidence_ids": [],
        "warnings": [],
        "error": None,
    }
    events.emit(
        analysis_id=investigation_id,
        event_type="agent.completed",
        agent_id="validation_agent",
        status="completed",
        message="Asset validated.",
    )
    return {
        "video_info": video_info,
        "agent_execution_records": {**pending_records, "validation_agent": validation_rec},
    }


def _emit_agent_running(investigation_id: str, agent_id: str, message: str) -> None:
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="agent.started",
        agent_id=agent_id,
        status="running",
        message=message,
    )


def _agent_record(
    agent_id: str,
    *,
    status: str,
    started: datetime,
    duration_ms: int,
    task: str,
    responsibilities: list[str],
    input_summary: str,
    tools: list[str],
    output_summary: str,
    evidence_ids: Optional[list[str]] = None,
    warnings: Optional[list[str]] = None,
    error: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "agent_id": agent_id,
        "agent_name": VIDEO_AGENT_DISPLAY[agent_id],
        "status": status,
        "started_at": started.isoformat(),
        "completed_at": _now().isoformat(),
        "duration_ms": duration_ms,
        "task": task,
        "responsibilities": responsibilities,
        "input_summary": input_summary,
        "tools_executed": tools,
        "output_summary": output_summary,
        "evidence_ids": evidence_ids or [],
        "warnings": warnings or [],
        "error": error,
    }


def _build_timeline(detection: dict[str, Any]) -> dict[str, Any]:
    points = []
    for clip in detection.get("clip_predictions") or []:
        points.append(
            {
                "clip_index": clip.get("clip_index"),
                "timestamp": clip.get("start_timestamp") or 0.0,
                "end_timestamp": clip.get("end_timestamp") or clip.get("start_timestamp") or 0.0,
                "probabilities": clip.get("probabilities") or {},
            }
        )
    return {
        "available": bool(points),
        "points": points,
        "unanalyzed_regions": [],
        "notes": [
            "Probabilities are shown per sampled temporal clip and averaged into the video-level result.",
        ]
        if points
        else [],
    }


def _build_temporal_occlusion(detection: dict[str, Any]) -> Optional[dict[str, Any]]:
    clips = detection.get("clip_predictions") or []
    if len(clips) < 2:
        return None
    ordered = detection.get("class_probabilities") or {}
    if not ordered:
        return None
    predicted = detection.get("predicted_class")
    base_score = float(ordered.get(predicted, 0.0))
    leaves = []
    for i, clip in enumerate(clips):
        remaining = [c for j, c in enumerate(clips) if j != i]
        if not remaining:
            continue
        sums: dict[str, float] = {}
        for c in remaining:
            for k, v in (c.get("probabilities") or {}).items():
                sums[k] = sums.get(k, 0.0) + float(v)
        total = sum(sums.values()) or 1.0
        avg = {k: v / total for k, v in sums.items()}
        leaves.append(
            {
                "clip_index": clip.get("clip_index"),
                "timestamp": clip.get("start_timestamp"),
                "predicted_probability_without_clip": round(float(avg.get(predicted, 0.0)), 6),
                "delta": round(float(avg.get(predicted, 0.0)) - base_score, 6),
            }
        )
    return {
        "method": "leave_one_out_aggregation_sensitivity",
        "target_class": predicted,
        "base_probability": round(base_score, 6),
        "clip_sensitivities": sorted(leaves, key=lambda x: abs(x["delta"]), reverse=True)[:8],
        "note": (
            "Measures how removing each temporal clip changes the aggregated class probability. "
            "It indicates temporal sensitivity of the decision and is not proof of localized manipulation."
        ),
    }


def detection_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    events = get_event_manager()
    started = _now()
    t0 = time.perf_counter()
    _emit_agent_running(investigation_id, "detection_agent", "Sampling temporal clips and running the video classifier...")

    warnings: list[str] = []
    timeline = {"available": False, "points": [], "unanalyzed_regions": [], "notes": []}
    with SessionLocal() as db:
        asset = db.get(VideoAssetRecord, state["video_id"])
        if asset is None:
            return {"errors": ["Video asset missing during detection."], "detection_result": None}
        registry = get_video_model_registry(settings)
        model_id = state.get("selected_model") or registry.default_model_id()
        detector = registry.get(model_id) or registry.get(registry.default_model_id())
        video_path = get_video_file_path(asset, settings)
        fps = asset.fps
        detection = run_video_detection(
            video_path,
            detector,
            settings,
            frame_count=state.get("processing_configuration", {}).get("frame_count"),
            frame_stride=state.get("processing_configuration", {}).get("frame_stride"),
            max_clips=state.get("processing_configuration", {}).get("max_clips"),
            fps=fps,
        )

    detection_dict = detection.model_dump(mode="json")
    warnings.extend(detection.warnings or [])
    timeline = _build_timeline(detection_dict)

    dur = int((time.perf_counter() - t0) * 1000)
    status = "completed" if detection.status == "completed" else "failed"
    out_summary = (
        f"Classified as '{detection.predicted_class}' ({detection.final_assessment}) from "
        f"{detection.analyzed_clips} clip(s)."
        if detection.status == "completed"
        else f"Detection unavailable: {detection.error or detection.status}."
    )
    events.emit(
        analysis_id=investigation_id,
        event_type="agent.completed" if status == "completed" else "agent.failed",
        agent_id="detection_agent",
        status=status,
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )
    rec = _agent_record(
        "detection_agent",
        status=status,
        started=started,
        duration_ms=dur,
        task="Run the three-class video authenticity classifier over sampled temporal clips.",
        responsibilities=["Sample temporal clips", "Run deep-learning inference", "Aggregate + apply decision policy"],
        input_summary=f"model={model_id}, clips<= {settings.VIDEO_MAX_CLIPS}",
        tools=["OpenCVFrameSampler", "VideoClassifier", "DecisionPolicy"],
        output_summary=out_summary,
        warnings=list(detection.warnings or []),
        error=detection.error,
    )
    return {
        "detection_result": detection_dict,
        "timeline": timeline,
        "warnings": list(detection.warnings or []),
        "agent_execution_records": {"detection_agent": rec},
    }


def metadata_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    started = _now()
    t0 = time.perf_counter()
    _emit_agent_running(investigation_id, "metadata_agent", "Extracting container and stream metadata...")

    metadata: dict[str, Any] = {}
    with SessionLocal() as db:
        asset = db.get(VideoAssetRecord, state["video_id"])
        if asset is not None:
            video_path = get_video_file_path(asset, settings)
            metadata = extract_video_metadata(video_path, settings, asset.file_format)
            metadata["sha256"] = asset.sha256
            metadata["file_size"] = asset.file_size

    dur = int((time.perf_counter() - t0) * 1000)
    out_summary = (
        f"Extracted container metadata via {metadata.get('extraction_method', 'unavailable')}."
        if metadata
        else "No metadata could be extracted."
    )
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="agent.completed",
        agent_id="metadata_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )
    rec = _agent_record(
        "metadata_agent",
        status="completed",
        started=started,
        duration_ms=dur,
        task="Extract container/stream metadata.",
        responsibilities=["Probe container", "Report codec/fps/duration", "Flag unverifiable claims"],
        input_summary=f"video_id={state['video_id']}",
        tools=["ffprobe" if metadata.get("extraction_method") == "ffprobe" else "OpenCVProbe"],
        output_summary=out_summary,
        warnings=list(metadata.get("warnings") or []),
    )
    return {
        "metadata_result": metadata,
        "warnings": list(metadata.get("warnings") or []),
        "agent_execution_records": {"metadata_agent": rec},
    }


def _sample_frames(state: VideoInvestigationState, settings: Any) -> tuple[list[Any], Any, Optional[str]]:
    """Return (clips, detector, model_id) for downstream nodes."""
    registry = get_video_model_registry(settings)
    model_id = state.get("selected_model") or registry.default_model_id()
    detector = registry.get(model_id) or registry.get(registry.default_model_id())
    with SessionLocal() as db:
        asset = db.get(VideoAssetRecord, state["video_id"])
        if asset is None:
            return [], detector, model_id
        video_path = get_video_file_path(asset, settings)
        cfg = state.get("processing_configuration", {}) or {}
        info = detector.get_model_info()
        clips, _ = sample_video_clips(
            video_path,
            sequence_length=int(cfg.get("frame_count") or info.required_frame_count or settings.VIDEO_DEFAULT_FRAME_COUNT),
            stride=int(cfg.get("frame_stride") or info.frame_stride or settings.VIDEO_FRAME_STRIDE),
            max_frames=settings.VIDEO_MAX_SAMPLED_FRAMES,
            max_clips=int(cfg.get("max_clips") or settings.VIDEO_MAX_CLIPS),
            strategy=info.sampling_strategy or settings.VIDEO_SAMPLING_STRATEGY,
            fps=asset.fps,
        )
    return clips, detector, model_id


def explainability_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    cfg = state.get("processing_configuration", {}) or {}
    started = _now()
    t0 = time.perf_counter()
    _emit_agent_running(investigation_id, "explainability_agent", "Generating frame-level Grad-CAM attributions...")

    if not cfg.get("enable_explainability", True) or not settings.VIDEO_ENABLE_GRADCAM:
        result = {
            "status": "skipped",
            "method": "Grad-CAM",
            "target_layer": None,
            "available_frames": 0,
            "frames": [],
            "artifacts": [],
            "limitations": [],
            "warning_banner": "",
            "error": None,
        }
        dur = int((time.perf_counter() - t0) * 1000)
        rec = _agent_record(
            "explainability_agent",
            status="skipped",
            started=started,
            duration_ms=dur,
            task="Generate Grad-CAM attributions.",
            responsibilities=["Locate influential regions"],
            input_summary="disabled",
            tools=["GradCAM"],
            output_summary="Explainability disabled.",
        )
        return {"explainability_result": result, "frames": [], "agent_execution_records": {"explainability_agent": rec}}

    clips, detector, _ = _sample_frames(state, settings)
    detection = state.get("detection_result") or {}
    target_class = detection.get("predicted_class")
    result = generate_frame_explanations(
        detector,
        clips,
        target_class,
        settings=settings,
        investigation_id=investigation_id,
        max_frames=settings.VIDEO_MAX_EXPLANATION_FRAMES,
        opacity=settings.VIDEO_OVERLAY_OPACITY,
    )
    result["temporal_occlusion"] = _build_temporal_occlusion(detection) if cfg.get("enable_temporal_occlusion") else None

    frames: list[dict[str, Any]] = []
    for fr in result.get("frames") or []:
        frames.append(
            {
                "frame_id": new_id("vframe"),
                "frame_index": fr.get("frame_index", 0),
                "timestamp": fr.get("timestamp"),
                "clip_index": None,
                "url": fr.get("frame_url") or fr.get("overlay_url"),
                "thumbnail_url": fr.get("heatmap_url"),
                "face_detected": False,
                "face_confidence": None,
                "explainability_available": True,
                "explainability": {
                    "frame_index": fr.get("frame_index", 0),
                    "timestamp": fr.get("timestamp"),
                    "target_class": fr.get("target_class"),
                    "target_layer": fr.get("target_layer"),
                    "heatmap_url": fr.get("heatmap_url"),
                    "overlay_url": fr.get("overlay_url"),
                },
            }
        )

    dur = int((time.perf_counter() - t0) * 1000)
    out_summary = f"Generated Grad-CAM for {result.get('available_frames', 0)} frame(s)."
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="agent.completed",
        agent_id="explainability_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )
    rec = _agent_record(
        "explainability_agent",
        status="completed",
        started=started,
        duration_ms=dur,
        task="Generate Grad-CAM frame attributions and temporal occlusion sensitivity.",
        responsibilities=["Compute Grad-CAM", "Map influential regions", "Estimate temporal sensitivity"],
        input_summary=f"target_class={target_class}",
        tools=["GradCAM", "TemporalOcclusion"],
        output_summary=out_summary,
        warnings=list(result.get("limitations") or []),
    )
    return {
        "explainability_result": result,
        "frames": frames,
        "agent_execution_records": {"explainability_agent": rec},
    }


def forensic_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    cfg = state.get("processing_configuration", {}) or {}
    started = _now()
    t0 = time.perf_counter()
    _emit_agent_running(investigation_id, "forensic_agent", "Computing temporal, optical-flow and spectral forensics...")

    clips, _, _ = _sample_frames(state, settings)
    frames_np = [frame for clip in clips for frame in clip.frames]
    forensics = run_video_forensics(
        frames_np,
        enable_optical_flow=settings.VIDEO_ENABLE_OPTICAL_FLOW and cfg.get("enable_forensics", True),
        enable_fft=settings.VIDEO_ENABLE_FFT and cfg.get("enable_forensics", True),
        enable_temporal_consistency=settings.VIDEO_ENABLE_TEMPORAL_CONSISTENCY,
        enable_face_tracking=settings.VIDEO_ENABLE_FACE_TRACKING,
    )

    dur = int((time.perf_counter() - t0) * 1000)
    completed = [k for k, v in forensics.items() if k != "limitations" and isinstance(v, dict) and v.get("status") == "completed"]
    out_summary = f"Computed {len(completed)} forensic section(s) over {len(frames_np)} frame(s)."
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="agent.completed",
        agent_id="forensic_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )
    rec = _agent_record(
        "forensic_agent",
        status="completed",
        started=started,
        duration_ms=dur,
        task="Compute descriptive temporal/spectral forensic measurements.",
        responsibilities=["Temporal consistency", "Optical flow", "Frequency/compression/quality analysis"],
        input_summary=f"frames={len(frames_np)}",
        tools=["FarnebackOpticalFlow", "FFT", "LaplacianVariance"],
        output_summary=out_summary,
        warnings=list(forensics.get("limitations") or []),
    )
    return {"forensic_result": forensics, "agent_execution_records": {"forensic_agent": rec}}


def evidence_aggregation_node(state: VideoInvestigationState) -> dict[str, Any]:
    items = build_video_evidence_items(
        video_info=state.get("video_info") or {},
        detection=state.get("detection_result"),
        explainability=state.get("explainability_result"),
        metadata=state.get("metadata_result"),
        forensics=state.get("forensic_result"),
    )
    return {"evidence_items": items}


def assessment_policy_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    evidence = state.get("evidence_items") or []
    assessment = evaluate_video_assessment(state.get("detection_result"), evidence)
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="assessment.created",
        status="completed",
        message=f"Deterministic assessment: {assessment.get('display_label')}",
        output_summary=assessment.get("rationale"),
    )
    supporting = [e for e in evidence if e["evidence_id"] in {x["evidence_id"] for x in assessment.get("supporting_evidence", [])}]
    conflicting = [e for e in evidence if e["evidence_id"] in {x["evidence_id"] for x in assessment.get("conflicting_evidence", [])}]

    started = _now()
    rec = _agent_record(
        "assessment_agent",
        status="completed",
        started=started,
        duration_ms=0,
        task="Apply the deterministic video assessment policy to aggregated evidence.",
        responsibilities=["Aggregate evidence", "Apply min-score/min-margin policy", "Flag human review"],
        input_summary=f"evidence_count={len(evidence)}",
        tools=["VideoAssessmentPolicy"],
        output_summary=f"Assessment: {assessment.get('display_label')}",
    )
    return {
        "final_assessment": assessment,
        "requires_review": bool(assessment.get("requires_review")),
        "supporting_evidence": supporting,
        "conflicting_evidence": conflicting,
        "agent_execution_records": {"assessment_agent": rec},
    }


def llm_analysis_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    cfg = state.get("processing_configuration", {}) or {}
    started = _now()
    t0 = time.perf_counter()

    assessment = state.get("final_assessment") or {"display_label": "Inconclusive", "rationale": ""}
    evidence = state.get("evidence_items") or []
    enable_llm = cfg.get("enable_llm", True) and settings.ENABLE_LLM_EXPLANATION and settings.LLM_PROVIDER != "disabled"

    if enable_llm:
        _emit_agent_running(investigation_id, "llm_analysis_agent", f"Synthesizing evidence-grounded narrative via {settings.LLM_PROVIDER}...")
        explanation = generate_video_llm_explanation(
            detection=state.get("detection_result"),
            explainability=state.get("explainability_result"),
            metadata=state.get("metadata_result"),
            forensics=state.get("forensic_result"),
            assessment=assessment,
            evidence_items=evidence,
            settings=settings,
        )
    else:
        _emit_agent_running(investigation_id, "llm_analysis_agent", "Generating deterministic rule-based narrative...")
        from app.services.video_llm import build_deterministic_video_explanation

        explanation = build_deterministic_video_explanation(
            detection=state.get("detection_result"),
            explainability=state.get("explainability_result"),
            metadata=state.get("metadata_result"),
            forensics=state.get("forensic_result"),
            assessment=assessment,
            evidence_items=evidence,
            reason="LLM explanation disabled; generated deterministic rule-based narrative.",
        )

    dur = int((time.perf_counter() - t0) * 1000)
    out_summary = (
        f"Generated {explanation.get('generation_method')} narrative referencing "
        f"{len(explanation.get('evidence_references') or [])} evidence item(s)."
    )
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="agent.completed",
        agent_id="llm_analysis_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )
    rec = _agent_record(
        "llm_analysis_agent",
        status="completed",
        started=started,
        duration_ms=dur,
        task="Generate evidence-grounded video narrative.",
        responsibilities=["Validate evidence references", "Explain classifier + forensic findings", "Fallback cleanly"],
        input_summary=f"evidence_count={len(evidence)}, provider={settings.LLM_PROVIDER}",
        tools=["LLMProviderInterface" if explanation.get("generation_method") == "llm" else "DeterministicNarrativeBuilder"],
        output_summary=out_summary,
        evidence_ids=list(explanation.get("evidence_references") or []),
        warnings=list(explanation.get("warnings") or []),
    )
    return {
        "llm_explanation": explanation,
        "warnings": list(explanation.get("warnings") or []),
        "agent_execution_records": {"llm_analysis_agent": rec},
    }


def report_agent_node(state: VideoInvestigationState) -> dict[str, Any]:
    investigation_id = state["investigation_id"]
    settings = get_settings()
    events = get_event_manager()
    started = _now()
    t0 = time.perf_counter()
    _emit_agent_running(investigation_id, "report_agent", "Compiling structured JSON and PDF video report...")

    with SessionLocal() as db:
        rec = db.get(VideoInvestigationRecord, investigation_id)
        if rec is not None and rec.status == "cancelled":
            events.emit(
                analysis_id=investigation_id,
                event_type="analysis.cancelled",
                status="cancelled",
                message="Video investigation cancelled by user; report generation skipped.",
            )
            return {
                "report_artifacts": None,
                "completed_at": _now().isoformat(),
                "warnings": ["Investigation cancelled by user."],
            }

    detection = state.get("detection_result") or {}
    explainability = state.get("explainability_result") or {}
    evidence = state.get("evidence_items") or []
    assessment = state.get("final_assessment")
    explanation = state.get("llm_explanation")
    frames = state.get("frames") or []

    records_map = dict(state.get("agent_execution_records") or {})
    report_rec_prelim = {
        "agent_id": "report_agent",
        "agent_name": VIDEO_AGENT_DISPLAY["report_agent"],
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": _now().isoformat(),
        "duration_ms": 0,
        "task": "Compile JSON & PDF reports and persist investigation state.",
        "responsibilities": [
            "Persist clips, frames, forensic results and artifacts",
            "Generate structured JSON and ReportLab PDF",
            "Finalize investigation record",
        ],
        "input_summary": f"investigation_id={investigation_id}",
        "tools_executed": ["JSONSerializer", "ReportLabPDFBuilder", "SQLiteRepository"],
        "output_summary": "Report artifacts generated.",
        "evidence_ids": [],
        "warnings": [],
        "error": None,
    }
    records_map["report_agent"] = report_rec_prelim
    agent_exec_dicts = [records_map[aid] for aid in ORDERED_VIDEO_AGENTS if aid in records_map]

    overall_status = "completed"
    if detection.get("status") != "completed" or state.get("errors"):
        overall_status = "partial"

    completed_at = _now()
    started_dt = datetime.fromisoformat(state["started_at"])
    total_dur_ms = int((completed_at - started_dt).total_seconds() * 1000)

    report_summary: dict[str, Any] = {
        "report_id": None,
        "pdf_available": False,
        "json_available": False,
        "pdf_url": None,
        "json_url": None,
    }
    report_error: Optional[str] = None

    with SessionLocal() as db:
        asset = db.get(VideoAssetRecord, state["video_id"])
        rec = db.get(VideoInvestigationRecord, investigation_id)
        if asset is not None and rec is not None:
            full_resp = VideoFullInvestigationResponse(
                investigation_id=investigation_id,
                video_id=asset.id,
                media_type="video",
                model_id=detection.get("model_id") or state.get("selected_model", ""),
                model_version=detection.get("model_version"),
                status=overall_status,  # type: ignore[arg-type]
                created_at=started_dt,
                completed_at=completed_at,
                duration_ms=total_dur_ms,
                video_info=state.get("video_info"),
                detection=detection or None,
                timeline=state.get("timeline"),
                frames=frames,
                metadata=state.get("metadata_result"),
                provenance=state.get("provenance_result"),
                forensics=state.get("forensic_result"),
                explainability=explainability or None,
                agent_executions=agent_exec_dicts,
                evidence_items=evidence,
                assessment=assessment,
                explanation=explanation,
                report=None,
                warnings=sorted(set(state.get("warnings") or [])),
                errors=list(state.get("errors") or []),
            )

            try:
                rep = generate_video_investigation_reports(full_resp, asset, db, settings)
                report_summary = {
                    "report_id": rep["report_id"],
                    "pdf_available": rep["pdf_available"],
                    "json_available": rep["json_available"],
                    "pdf_url": rep["pdf_url"],
                    "json_url": rep["json_url"],
                }
                full_resp.report = VideoReportSummarySchema.model_validate(report_summary)
            except Exception as exc:  # noqa: BLE001
                report_error = f"Video report generation failed: {exc}"
                full_resp.warnings.append(report_error)

            # Persist clip predictions
            clip_records = [
                VideoClipPredictionRecord(
                    id=new_id("vclip"),
                    investigation_id=investigation_id,
                    clip_index=int(cp.get("clip_index", 0)),
                    start_timestamp=cp.get("start_timestamp"),
                    end_timestamp=cp.get("end_timestamp"),
                    probabilities_json=json.dumps(cp.get("probabilities") or {}),
                    predicted_class=cp.get("predicted_class"),
                    valid_frame_count=int(cp.get("valid_frame_count", 0)),
                    frame_count=int(cp.get("frame_count", 0)),
                )
                for cp in (detection.get("clip_predictions") or [])
            ]
            if clip_records:
                db.add_all(clip_records)

            # Persist frames
            frame_records = [
                VideoFrameRecord(
                    id=new_id("vfr"),
                    investigation_id=investigation_id,
                    clip_id=None,
                    frame_index=int(fr.get("frame_index", 0)),
                    timestamp=fr.get("timestamp"),
                    artifact_id=None,
                    face_detection_json=json.dumps(
                        {"face_detected": fr.get("face_detected", False), "face_confidence": fr.get("face_confidence")}
                    ),
                    explainability_json=json.dumps(fr.get("explainability") or {}),
                )
                for fr in frames
            ]
            if frame_records:
                db.add_all(frame_records)

            # Persist forensic sections
            forensics = state.get("forensic_result") or {}
            for section_name, section in forensics.items():
                if section_name == "limitations" or not isinstance(section, dict):
                    continue
                db.add(
                    VideoForensicResultRecord(
                        id=new_id("vfx"),
                        investigation_id=investigation_id,
                        analysis_type=section_name,
                        measurements_json=json.dumps(section.get("measurements") or {}),
                        evidence_json=json.dumps(section.get("heuristic_notes") or []),
                    )
                )

            # Persist explainability artifacts
            for art in explainability.get("artifacts") or []:
                path = Path(art.get("storage_path", ""))
                if not art.get("storage_path"):
                    continue
                db.add(
                    VideoArtifactRecord(
                        id=new_id("vart"),
                        investigation_id=investigation_id,
                        video_id=asset.id,
                        artifact_type=art.get("artifact_type", "artifact"),
                        storage_path=art.get("storage_path"),
                        mime_type=art.get("mime_type", "application/octet-stream"),
                        size_bytes=int(art.get("size_bytes") or (path.stat().st_size if path.exists() else 0)),
                        sha256=art.get("sha256", ""),
                    )
                )

            rec.status = overall_status
            rec.model_version = detection.get("model_version")
            rec.predicted_class = detection.get("predicted_class")
            rec.class_probabilities_json = json.dumps(detection.get("class_probabilities") or {})
            rec.final_assessment = (assessment or {}).get("assessment", "inconclusive")
            rec.requires_review = bool((assessment or {}).get("requires_review"))
            rec.completed_at = completed_at
            rec.duration_ms = total_dur_ms
            rec.result_json = full_resp.model_dump_json()
            db.commit()

    dur = int((time.perf_counter() - t0) * 1000)
    if report_error:
        events.emit(
            analysis_id=investigation_id,
            event_type="agent.failed",
            agent_id="report_agent",
            status="failed",
            message=report_error,
            duration_ms=dur,
        )
    else:
        events.emit(
            analysis_id=investigation_id,
            event_type="artifact.created",
            agent_id="report_agent",
            status="completed",
            message=f"Video report {report_summary['report_id']} created.",
            duration_ms=dur,
        )
        events.emit(
            analysis_id=investigation_id,
            event_type="agent.completed",
            agent_id="report_agent",
            status="completed",
            message="Report artifacts generated.",
            duration_ms=dur,
            output_summary=report_rec_prelim["output_summary"],
        )

    terminal_event = "analysis.completed" if overall_status == "completed" else "analysis.partial"
    events.emit(
        analysis_id=investigation_id,
        event_type=terminal_event,
        status=overall_status,
        message=(
            f"Video investigation finished with status '{overall_status}' "
            f"({(assessment or {}).get('display_label', 'Inconclusive')})."
        ),
        duration_ms=total_dur_ms,
    )

    with SessionLocal() as db:
        rec = db.get(VideoInvestigationRecord, investigation_id)
        if rec is not None:
            persisted = [e.model_dump(mode="json") for e in events.get_events(investigation_id)]
            rec.events_json = json.dumps(persisted)
            db.commit()

    report_rec_prelim["duration_ms"] = dur
    report_rec_prelim["completed_at"] = _now().isoformat()
    return {
        "report_artifacts": report_summary,
        "completed_at": completed_at.isoformat(),
        "agent_execution_records": {"report_agent": report_rec_prelim},
    }

