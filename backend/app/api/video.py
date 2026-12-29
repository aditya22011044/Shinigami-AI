from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.agents.video_state import VideoInvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal, get_db
from app.database.entities import VideoAssetRecord, VideoInvestigationRecord, VideoReportRecord
from app.database.repositories import SettingRepository
from app.database.video_repositories import (
    VideoArtifactRepository,
    VideoInvestigationRepository,
    VideoReportRepository,
    VideoRepository,
)
from app.models.video.registry import get_video_model_registry
from app.schemas.video import (
    VideoAnalyzeAcceptedResponse,
    VideoAnalyzeRequest,
    VideoDashboardResponse,
    VideoDetailResponse,
    VideoFullInvestigationResponse,
    VideoHistoryItemSchema,
    VideoHistoryListResponse,
    VideoModelInfoResponse,
    VideoModelsListResponse,
    VideoReportSummarySchema,
    VideoSettingsSchema,
    VideoUploadResponse,
)
from app.services.event_manager import get_event_manager
from app.services.video_job_manager import get_video_job_manager
from app.services.video_report_generator import generate_video_investigation_reports
from app.services.video_storage import (
    get_video_file_path,
    get_video_preview_path,
    save_uploaded_video,
)
from app.utils.security import is_path_within, new_id

router = APIRouter(tags=["Video Analysis"])

VIDEO_SETTINGS_KEY = "video_settings"


def _settings_from_db(db: Session) -> VideoSettingsSchema:
    settings = get_settings()
    defaults = {
        "enabled": settings.VIDEO_ANALYSIS_ENABLED,
        "default_model": settings.VIDEO_DEFAULT_MODEL,
        "max_upload_mb": settings.VIDEO_MAX_UPLOAD_MB,
        "max_duration_seconds": settings.VIDEO_MAX_DURATION_SECONDS,
        "max_pixels": settings.VIDEO_MAX_PIXELS,
        "clip_length": settings.VIDEO_DEFAULT_FRAME_COUNT,
        "frame_stride": settings.VIDEO_FRAME_STRIDE,
        "sampling_strategy": settings.VIDEO_SAMPLING_STRATEGY,
        "max_sampled_frames": settings.VIDEO_MAX_SAMPLED_FRAMES,
        "max_clips": settings.VIDEO_MAX_CLIPS,
        "min_class_score": settings.VIDEO_MIN_CLASS_SCORE,
        "min_class_margin": settings.VIDEO_MIN_CLASS_MARGIN,
        "decisive_class_score": settings.VIDEO_DECISIVE_CLASS_SCORE,
        "min_valid_coverage": settings.VIDEO_MIN_VALID_COVERAGE,
        "enable_optical_flow": settings.VIDEO_ENABLE_OPTICAL_FLOW,
        "enable_face_tracking": settings.VIDEO_ENABLE_FACE_TRACKING,
        "enable_fft": settings.VIDEO_ENABLE_FFT,
        "enable_temporal_consistency": settings.VIDEO_ENABLE_TEMPORAL_CONSISTENCY,
        "enable_gradcam": settings.VIDEO_ENABLE_GRADCAM,
        "max_explanation_frames": settings.VIDEO_MAX_EXPLANATION_FRAMES,
        "overlay_opacity": settings.VIDEO_OVERLAY_OPACITY,
        "enable_temporal_occlusion": settings.VIDEO_ENABLE_TEMPORAL_OCCLUSION,
        "local_only": settings.VIDEO_REQUIRE_LOCAL_ONLY,
        "allow_external_frame_analysis": settings.VIDEO_ALLOW_EXTERNAL_FRAME_ANALYSIS,
    }
    saved = SettingRepository.get_all(db).get(VIDEO_SETTINGS_KEY) or {}
    defaults.update({k: v for k, v in saved.items() if k in defaults})
    return VideoSettingsSchema(**defaults)


def _upload_response(rec: VideoAssetRecord) -> VideoUploadResponse:
    return VideoUploadResponse(
        video_id=rec.id,
        original_filename=rec.original_filename,
        file_format=rec.file_format,
        mime_type=rec.mime_type,
        file_size=rec.file_size,
        width=rec.width,
        height=rec.height,
        duration=rec.duration,
        fps=rec.fps,
        frame_count=rec.frame_count,
        codec=rec.codec,
        sha256=rec.sha256,
        validation_status=rec.validation_status,
        preview_filename=rec.preview_filename,
        thumbnail_filename=rec.thumbnail_filename,
        stream_url=f"/api/video/videos/{rec.id}/stream",
        created_at=rec.created_at,
    )


# ---------------------------------------------------------------------------
# Models / settings / dashboard / history (declared first: no path collisions)
# ---------------------------------------------------------------------------


@router.get("/video/models", response_model=VideoModelsListResponse)
def list_video_models():
    settings = get_settings()
    registry = get_video_model_registry(settings)
    return VideoModelsListResponse(
        models=registry.list_models(),
        default_model=registry.default_model_id(),
        registry_status=registry.summary_status(),
    )


@router.get("/video/models/{model_id}", response_model=VideoModelInfoResponse)
def get_video_model(model_id: str):
    registry = get_video_model_registry(get_settings())
    info = registry.get_model_info(model_id)
    if info is None:
        raise HTTPException(status_code=404, detail=f"Video model '{model_id}' not found.")
    return info


@router.get("/video/settings", response_model=VideoSettingsSchema)
def get_video_settings(db: Session = Depends(get_db)):
    return _settings_from_db(db)


@router.put("/video/settings", response_model=VideoSettingsSchema)
def update_video_settings(payload: VideoSettingsSchema, db: Session = Depends(get_db)):
    SettingRepository.set_many(db, {VIDEO_SETTINGS_KEY: payload.model_dump(mode="json")})
    return _settings_from_db(db)


@router.get("/video/dashboard", response_model=VideoDashboardResponse)
def get_video_dashboard(db: Session = Depends(get_db)):
    settings = get_settings()
    registry = get_video_model_registry(settings)
    counts = VideoInvestigationRepository.dashboard_counts(db)
    distribution = counts.get("distribution", {})

    rows, _ = VideoInvestigationRepository.list_history(db, page=1, page_size=8)
    recent = [
        VideoHistoryItemSchema(
            investigation_id=inv.id,
            video_id=asset.id,
            original_filename=asset.original_filename,
            duration=asset.duration,
            width=asset.width,
            height=asset.height,
            predicted_class=inv.predicted_class,
            final_assessment=inv.final_assessment,
            model_id=inv.model_id,
            status=inv.status,
            created_at=inv.started_at,
            thumbnail_filename=asset.thumbnail_filename,
        )
        for inv, asset in rows
    ]

    return VideoDashboardResponse(
        total_videos_analyzed=counts.get("total", 0),
        videos_analyzed=counts.get("total", 0),
        likely_authentic=distribution.get("likely_authentic", 0),
        likely_deepfake=distribution.get("likely_deepfake", 0),
        likely_ai_generated=distribution.get("likely_ai_generated", 0),
        inconclusive=(
            distribution.get("inconclusive", 0)
            + distribution.get("inconclusive_review_recommended", 0)
        ),
        recent_investigations=recent,
        model_status=registry.list_models(),
        classification_distribution=distribution,
    )


@router.get("/video/history", response_model=VideoHistoryListResponse)
def list_video_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    classification: Optional[str] = None,
    model_id: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort_by: str = Query(default="started_at"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
):
    rows, total = VideoInvestigationRepository.list_history(
        db,
        page=page,
        page_size=page_size,
        search=search,
        classification=classification,
        model_id=model_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    items = [
        VideoHistoryItemSchema(
            investigation_id=inv.id,
            video_id=asset.id,
            original_filename=asset.original_filename,
            duration=asset.duration,
            width=asset.width,
            height=asset.height,
            predicted_class=inv.predicted_class,
            final_assessment=inv.final_assessment,
            model_id=inv.model_id,
            status=inv.status,
            created_at=inv.started_at,
            thumbnail_filename=asset.thumbnail_filename,
        )
        for inv, asset in rows
    ]
    total_pages = max(1, math.ceil(total / page_size))
    return VideoHistoryListResponse(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.delete("/video/history/{investigation_id}")
def delete_video_history(investigation_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    res = VideoInvestigationRepository.delete_cascade(db, investigation_id, settings)
    if not res["deleted"]:
        raise HTTPException(status_code=404, detail=res["message"])
    return res


# ---------------------------------------------------------------------------
# Artifacts / reports
# ---------------------------------------------------------------------------


@router.get("/video/artifacts/{filename}")
def get_video_artifact(filename: str):
    settings = get_settings()
    safe_name = Path(filename).name
    for directory in [
        settings.video_overlays_dir,
        settings.video_heatmaps_dir,
        settings.video_frames_dir,
        settings.video_forensics_dir,
        settings.video_previews_dir,
        settings.video_thumbnails_dir,
        settings.reports_dir,
    ]:
        candidate = directory / safe_name
        if candidate.exists() and candidate.is_file() and is_path_within(candidate, settings.storage_path):
            mime = "image/png" if candidate.suffix.lower() == ".png" else (
                "image/jpeg" if candidate.suffix.lower() in {".jpg", ".jpeg"} else "application/octet-stream"
            )
            return FileResponse(path=str(candidate), media_type=mime, filename=safe_name)
    raise HTTPException(status_code=404, detail="Artifact not found.")


@router.get("/video/reports/{report_id}")
def get_video_report(report_id: str, db: Session = Depends(get_db)):
    rep = VideoReportRepository.get_by_id(db, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Video report not found.")
    return {
        "report_id": rep.id,
        "investigation_id": rep.investigation_id,
        "pdf_available": bool(rep.pdf_artifact_id),
        "json_available": bool(rep.json_artifact_id),
        "pdf_url": f"/api/video/reports/{rep.id}/pdf" if rep.pdf_artifact_id else None,
        "json_url": f"/api/video/reports/{rep.id}/json" if rep.json_artifact_id else None,
        "created_at": rep.created_at,
        "structured_report": json.loads(rep.structured_report_json),
    }


def _report_artifact_path(db: Session, artifact_id: Optional[str]) -> Optional[Path]:
    if not artifact_id:
        return None
    art = VideoArtifactRepository.get_by_id(db, artifact_id)
    if art is None:
        return None
    path = Path(art.storage_path)
    settings = get_settings()
    if path.exists() and is_path_within(path, settings.storage_path):
        return path
    return None


@router.get("/video/reports/{report_id}/pdf")
def download_video_report_pdf(report_id: str, db: Session = Depends(get_db)):
    rep = VideoReportRepository.get_by_id(db, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Video report not found.")
    path = _report_artifact_path(db, rep.pdf_artifact_id)
    if path is None:
        raise HTTPException(status_code=404, detail="PDF report not available.")
    return FileResponse(path=str(path), media_type="application/pdf", filename=f"Shinigami_VideoReport_{report_id}.pdf")


@router.get("/video/reports/{report_id}/json")
def download_video_report_json(report_id: str, db: Session = Depends(get_db)):
    rep = VideoReportRepository.get_by_id(db, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Video report not found.")
    path = _report_artifact_path(db, rep.json_artifact_id)
    if path is None:
        raise HTTPException(status_code=404, detail="JSON report not available.")
    return FileResponse(path=str(path), media_type="application/json", filename=f"Shinigami_VideoReport_{report_id}.json")


# ---------------------------------------------------------------------------
# Upload / asset access
# ---------------------------------------------------------------------------


@router.post("/video/upload", response_model=VideoUploadResponse, status_code=201)
async def upload_video(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rec, warnings = await save_uploaded_video(file, db, settings)
    resp = _upload_response(rec)
    resp.warnings = warnings
    return resp


@router.get("/video/videos/{video_id}", response_model=VideoDetailResponse)
def get_video_detail(video_id: str, db: Session = Depends(get_db)):
    rec = VideoRepository.get_by_id(db, video_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    base = _upload_response(rec).model_dump()
    try:
        metadata = json.loads(rec.metadata_json)
    except json.JSONDecodeError:
        metadata = None
    return VideoDetailResponse(**base, metadata=metadata)


@router.get("/video/videos/{video_id}/stream")
def stream_video(video_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = VideoRepository.get_by_id(db, video_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    path = get_video_preview_path(rec, settings) or get_video_file_path(rec, settings)
    if path is None or not path.exists() or not is_path_within(path, settings.storage_path):
        raise HTTPException(status_code=404, detail="Video file missing from storage.")
    media_type = rec.mime_type if path.suffix.lower() == f".{rec.file_format.lower()}" else "video/mp4"
    return FileResponse(path=str(path), media_type=media_type, filename=rec.original_filename)


@router.get("/video/videos/{video_id}/thumbnail")
def get_video_thumbnail(video_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = VideoRepository.get_by_id(db, video_id)
    if rec is None or not rec.thumbnail_filename:
        raise HTTPException(status_code=404, detail="Thumbnail not found.")
    path = settings.video_thumbnails_dir / rec.thumbnail_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail file missing.")
    return FileResponse(path=str(path), media_type="image/jpeg")


@router.get("/video/videos/{video_id}/preview")
def get_video_preview(video_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = VideoRepository.get_by_id(db, video_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    path = get_video_preview_path(rec, settings)
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="No browser-playable preview is available.")
    return FileResponse(path=str(path), media_type="video/mp4")


# ---------------------------------------------------------------------------
# Analysis / investigation
# ---------------------------------------------------------------------------


@router.post("/video/analyze", response_model=VideoAnalyzeAcceptedResponse, status_code=202)
def start_video_analysis(req: VideoAnalyzeRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    asset = VideoRepository.get_by_id(db, req.video_id)
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Video '{req.video_id}' not found.")

    video_settings = _settings_from_db(db)
    if not video_settings.enabled:
        raise HTTPException(status_code=403, detail="Video Analysis is disabled in settings.")

    registry = get_video_model_registry(settings)
    model_id = req.model_id or video_settings.default_model or settings.VIDEO_DEFAULT_MODEL

    processing_config = {
        "frame_count": req.frame_count or video_settings.clip_length,
        "frame_stride": video_settings.frame_stride,
        "max_clips": req.max_clips or video_settings.max_clips,
        "enable_explainability": req.enable_explainability and video_settings.enable_gradcam,
        "enable_forensics": req.enable_forensics,
        "enable_llm": req.enable_llm,
        "enable_temporal_occlusion": video_settings.enable_temporal_occlusion,
        "min_class_score": video_settings.min_class_score,
        "min_class_margin": video_settings.min_class_margin,
        "decisive_class_score": video_settings.decisive_class_score,
    }

    investigation_id = new_id("vinv")
    now = datetime.now(timezone.utc)
    rec = VideoInvestigationRecord(
        id=investigation_id,
        video_id=asset.id,
        model_id=model_id,
        media_type="video",
        status="pending",
        processing_configuration_json=json.dumps(processing_config),
        started_at=now,
    )
    VideoInvestigationRepository.create(db, rec)

    initial_state: VideoInvestigationState = {
        "investigation_id": investigation_id,
        "video_id": asset.id,
        "selected_model": model_id,
        "model_configuration_snapshot": {"model_id": model_id},
        "processing_configuration": processing_config,
        "evidence_items": [],
        "warnings": [],
        "errors": [],
        "agent_execution_records": {},
        "started_at": now.isoformat(),
    }
    get_video_job_manager(settings).submit_investigation(initial_state)

    return VideoAnalyzeAcceptedResponse(
        investigation_id=investigation_id,
        status="accepted",
        events_url=f"/api/video/investigations/{investigation_id}/events",
        result_url=f"/api/video/investigations/{investigation_id}",
    )


@router.post("/video/investigations/{investigation_id}/cancel")
def cancel_video_investigation(investigation_id: str, db: Session = Depends(get_db)):
    rec = VideoInvestigationRepository.get_by_id(db, investigation_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Video investigation not found.")
    updated = VideoInvestigationRepository.request_cancel(db, investigation_id)
    get_event_manager().emit(
        analysis_id=investigation_id,
        event_type="analysis.cancelled",
        status="cancelled",
        message="Cancellation requested by user.",
    )
    return {
        "investigation_id": investigation_id,
        "status": updated.status if updated is not None else rec.status,
    }


@router.get("/video/investigations/{investigation_id}", response_model=VideoFullInvestigationResponse)
def get_video_investigation(investigation_id: str, db: Session = Depends(get_db)):
    rec = VideoInvestigationRepository.get_by_id(db, investigation_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Video investigation not found.")

    if rec.result_json:
        return VideoFullInvestigationResponse.model_validate_json(rec.result_json)

    asset = db.get(VideoAssetRecord, rec.video_id)
    return VideoFullInvestigationResponse(
        investigation_id=rec.id,
        video_id=rec.video_id,
        media_type="video",
        model_id=rec.model_id,
        model_version=rec.model_version,
        status=rec.status,  # type: ignore[arg-type]
        created_at=rec.started_at,
        completed_at=rec.completed_at,
        duration_ms=rec.duration_ms,
        video_info={
            "video_id": asset.id,
            "original_filename": asset.original_filename,
            "file_format": asset.file_format,
            "width": asset.width,
            "height": asset.height,
            "duration": asset.duration,
            "sha256": asset.sha256,
            "thumbnail_filename": asset.thumbnail_filename,
        }
        if asset
        else None,
        errors=[rec.error_summary] if rec.error_summary else [],
    )


@router.get("/video/investigations/{investigation_id}/events")
async def stream_video_events(
    investigation_id: str,
    request: Request,
    last_event_id: Optional[str] = None,
):
    with SessionLocal() as db:
        rec = VideoInvestigationRepository.get_by_id(db, investigation_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Video investigation not found.")
        raw_events = rec.events_json

    events_mgr = get_event_manager()
    persisted = events_mgr.load_persisted_events(investigation_id, raw_events)
    hdr_last_id = last_event_id or request.headers.get("last-event-id")

    return StreamingResponse(
        events_mgr.subscribe(investigation_id, last_event_id=hdr_last_id, persisted_events=persisted),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/video/investigations/{investigation_id}/report")
def regenerate_video_report(investigation_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = VideoInvestigationRepository.get_by_id(db, investigation_id)
    if rec is None or not rec.result_json:
        raise HTTPException(status_code=404, detail="Completed video investigation results not found.")
    asset = db.get(VideoAssetRecord, rec.video_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Associated video not found.")
    full = VideoFullInvestigationResponse.model_validate_json(rec.result_json)
    summary = generate_video_investigation_reports(full, asset, db, settings)
    full.report = VideoReportSummarySchema.model_validate(summary)
    rec.result_json = full.model_dump_json()
    db.commit()
    return summary
