from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal, get_db
from app.database.entities import AnalysisRecord, ImageRecord
from app.database.repositories import AnalysisRepository, ImageRepository, SettingRepository
from app.schemas.analysis import (
    AnalyzeAcceptedResponse,
    AnalyzeRequest,
    ExplainabilityResultSchema,
    FullAnalysisResponse,
)
from app.services.demo_service import get_illustrative_demo_investigation
from app.services.event_manager import get_event_manager
from app.services.gradcam import generate_gradcam_artifacts
from app.services.job_manager import get_job_manager
from app.utils.security import new_id

router = APIRouter(tags=["Analysis & Agents"])


def _start_investigation(req: AnalyzeRequest, db: Session) -> AnalyzeAcceptedResponse:
    settings = get_settings()
    img = ImageRepository.get_by_id(db, req.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail=f"Image '{req.image_id}' not found.")

    saved_settings = SettingRepository.get_all(db)
    model_id = req.model_id or saved_settings.get("default_model") or settings.DEFAULT_MODEL
    auth_th = float(saved_settings.get("authentic_threshold", settings.AUTHENTIC_THRESHOLD))
    ai_th = float(saved_settings.get("ai_generated_threshold", settings.AI_GENERATED_THRESHOLD))

    # Idempotency guard: a duplicated submit (e.g. a double-click) must not queue a
    # second investigation for the same image + model while the first is still in flight.
    in_flight = db.scalar(
        select(AnalysisRecord)
        .where(
            AnalysisRecord.image_id == img.id,
            AnalysisRecord.model_id == model_id,
            AnalysisRecord.is_demo.is_(False),
            AnalysisRecord.status.in_(["pending", "running"]),
        )
        .order_by(desc(AnalysisRecord.started_at))
    )
    if in_flight is not None:
        return AnalyzeAcceptedResponse(
            analysis_id=in_flight.id,
            status="accepted",
            events_url=f"/api/analyses/{in_flight.id}/events",
            result_url=f"/api/analyses/{in_flight.id}",
        )

    analysis_id = new_id("ana")
    now = datetime.now(timezone.utc)
    config_snapshot = {
        "model_id": model_id,
        "image_variant": img.variant_type,
        "enable_explainability": req.enable_explainability and bool(saved_settings.get("enable_gradcam", settings.ENABLE_GRADCAM)),
        "enable_forensics": req.enable_forensics,
        "enable_llm": req.enable_llm and bool(saved_settings.get("enable_llm_explanation", settings.ENABLE_LLM_EXPLANATION)),
        "colormap": req.colormap,
        "target_class": req.target_class,
        "authentic_threshold": auth_th,
        "ai_generated_threshold": ai_th,
    }

    rec = AnalysisRecord(
        id=analysis_id,
        image_id=img.id,
        image_variant=img.variant_type,
        model_id=model_id,
        configuration_snapshot=json.dumps(config_snapshot),
        status="pending",
        started_at=now,
        is_demo=False,
    )
    AnalysisRepository.create(db, rec)

    initial_state: InvestigationState = {
        "analysis_id": analysis_id,
        "image_id": img.id,
        "image_variant": img.variant_type,
        "original_image_reference": img.parent_image_id or img.id,
        "selected_model": model_id,
        "model_configuration_snapshot": {"model_id": model_id},
        "analysis_configuration": config_snapshot,
        "evidence_items": [],
        "warnings": [],
        "errors": [],
        "agent_execution_records": {},
        "started_at": now.isoformat(),
    }

    get_job_manager(settings).submit_investigation(initial_state)

    return AnalyzeAcceptedResponse(
        analysis_id=analysis_id,
        status="accepted",
        events_url=f"/api/analyses/{analysis_id}/events",
        result_url=f"/api/analyses/{analysis_id}",
    )


@router.post("/analyze", response_model=AnalyzeAcceptedResponse, status_code=202)
def start_analysis(req: AnalyzeRequest, db: Session = Depends(get_db)):
    return _start_investigation(req, db)


@router.post("/agents/investigate", response_model=AnalyzeAcceptedResponse, status_code=202)
def start_agent_investigation(req: AnalyzeRequest, db: Session = Depends(get_db)):
    return _start_investigation(req, db)


@router.get("/analyses/{analysis_id}", response_model=FullAnalysisResponse)
def get_analysis_result(analysis_id: str, db: Session = Depends(get_db)):
    rec = AnalysisRepository.get_by_id(db, analysis_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    if rec.result_json:
        return FullAnalysisResponse.model_validate_json(rec.result_json)

    img = db.get(ImageRecord, rec.image_id)
    return FullAnalysisResponse(
        analysis_id=rec.id,
        image_id=rec.image_id,
        image_variant=rec.image_variant,
        is_demo=rec.is_demo,
        status=rec.status,  # type: ignore[arg-type]
        created_at=rec.started_at,
        completed_at=rec.completed_at,
        duration_ms=rec.duration_ms,
        image_info={
            "image_id": img.id,
            "filename": img.original_filename,
            "format": img.file_format,
            "width": img.width,
            "height": img.height,
            "sha256": img.sha256,
            "variant_type": img.variant_type,
        }
        if img
        else None,
        errors=[rec.error_summary] if rec.error_summary else [],
    )


@router.get("/analyses/{analysis_id}/events")
async def stream_analysis_events(
    analysis_id: str,
    request: Request,
    last_event_id: Optional[str] = None,
):
    with SessionLocal() as db:
        rec = AnalysisRepository.get_by_id(db, analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Investigation not found.")
        raw_events = rec.events_json

    events_mgr = get_event_manager()
    persisted = events_mgr.load_persisted_events(analysis_id, raw_events)
    hdr_last_id = last_event_id or request.headers.get("last-event-id")

    return StreamingResponse(
        events_mgr.subscribe(analysis_id, last_event_id=hdr_last_id, persisted_events=persisted),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/demo/investigation", response_model=FullAnalysisResponse)
def get_demo_investigation(db: Session = Depends(get_db)):
    settings = get_settings()
    saved = SettingRepository.get_all(db)
    enabled = bool(saved.get("enable_demo_mode", settings.ENABLE_DEMO_MODE))
    if not enabled:
        raise HTTPException(
            status_code=403,
            detail="Demonstration Mode is disabled. Enable it explicitly in Settings to inspect illustrative fixtures.",
        )
    return get_illustrative_demo_investigation()


class ExplainRegenerateRequest(BaseModel):
    colormap: str = "inferno"
    target_class: str = "ai_generated"
    overlay_opacity: float = 0.6


@router.post("/analyses/{analysis_id}/explain", response_model=ExplainabilityResultSchema)
def regenerate_analysis_gradcam(
    analysis_id: str,
    req: ExplainRegenerateRequest,
    db: Session = Depends(get_db),
):
    rec = AnalysisRepository.get_by_id(db, analysis_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    img = ImageRepository.get_by_id(db, rec.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Associated image not found.")
    res = generate_gradcam_artifacts(
        image=img,
        model_id=rec.model_id,
        analysis_id=analysis_id,
        db=db,
        target_class=req.target_class,
        colormap_name=req.colormap,
        overlay_opacity=req.overlay_opacity,
    )
    if rec.result_json:
        full = FullAnalysisResponse.model_validate_json(rec.result_json)
        full.explainability = res
        rec.result_json = full.model_dump_json()
        db.commit()
    return res
