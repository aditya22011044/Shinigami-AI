from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import ImageRecord
from app.services.event_manager import get_event_manager
from app.services.forensic_analysis import run_forensic_suite


def forensic_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    cfg = state.get("analysis_configuration") or {}
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()

    if not cfg.get("enable_forensics", True):
        reason = "Forensic analysis disabled in analysis configuration."
        events.emit(
            analysis_id=analysis_id,
            event_type="agent.skipped",
            agent_id="forensic_agent",
            status="skipped",
            message=reason,
            duration_ms=0,
        )
        return {
            "forensic_result": None,
            "agent_execution_records": {
                "forensic_agent": {
                    "agent_id": "forensic_agent",
                    "agent_name": "Forensic Agent",
                    "status": "skipped",
                    "started_at": started.isoformat(),
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "duration_ms": 0,
                    "task": "Compute FFT, compression, and statistical measurements",
                    "responsibilities": [],
                    "tools_executed": [],
                    "output_summary": reason,
                    "evidence_ids": [],
                    "warnings": [],
                }
            },
        }

    events.emit(
        analysis_id=analysis_id,
        event_type="agent.started",
        agent_id="forensic_agent",
        status="running",
        message="Computing 2D FFT spectrum, compression cues, and pixel statistics...",
    )

    with SessionLocal() as db:
        image = db.get(ImageRecord, image_id)
        if image is None:
            dur = int((time.perf_counter() - t0) * 1000)
            events.emit(
                analysis_id=analysis_id,
                event_type="agent.failed",
                agent_id="forensic_agent",
                status="failed",
                message="Forensic Agent failed: image not found.",
                duration_ms=dur,
            )
            return {
                "forensic_result": None,
                "errors": ["Forensic Agent: Image record not found."],
            }

        forensic_payload = run_forensic_suite(
            image=image,
            db=db,
            analysis_id=analysis_id,
            requested_methods=["fft", "compression", "statistics", "ela"],
            settings=settings,
        )

    dur = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)
    f_stats = forensic_payload.get("frequency_statistics") or {}
    i_stats = forensic_payload.get("image_statistics") or {}

    out_summary = (
        f"FFT high-freq ratio={f_stats.get('high_frequency_energy_ratio', 'N/A')}, "
        f"Laplacian var={i_stats.get('laplacian_variance', 'N/A')}, "
        f"Entropy={i_stats.get('shannon_entropy', 'N/A')}."
    )
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.completed",
        agent_id="forensic_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )

    rec = {
        "agent_id": "forensic_agent",
        "agent_name": "Forensic Agent",
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": completed.isoformat(),
        "duration_ms": dur,
        "task": "Measure frequency-domain spectrum, compression structure, and pixel statistics",
        "responsibilities": [
            "Compute 2D FFT magnitude spectrum and radial energy bands",
            "Inspect JPEG quantization tables and 8x8 block boundaries",
            "Calculate RGB histograms, Shannon entropy, edge density, and Laplacian variance",
        ],
        "input_summary": f"image_id={image_id}",
        "tools_executed": ["NumPyFFT", "CompressionAnalyzer", "OpenCVImageStats"],
        "output_summary": out_summary,
        "evidence_ids": [],
        "warnings": [],
        "error": None,
    }

    return {
        "forensic_result": forensic_payload,
        "agent_execution_records": {"forensic_agent": rec},
    }
