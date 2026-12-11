from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.entities import AnalysisRecord, ImageRecord, ReportRecord
from app.models.registry import get_model_registry
from app.schemas.settings import DashboardResponse, HistoryItemSchema
from app.services.c2pa_verifier import check_c2pa_availability
from app.services.metadata_extractor import check_exiftool_availability

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(
    range_filter: Literal["7d", "30d", "all"] = Query(default="30d"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    registry = get_model_registry(settings)
    now = datetime.now(timezone.utc)

    cutoff = None
    prev_cutoff = None
    if range_filter == "7d":
        cutoff = now - timedelta(days=7)
        prev_cutoff = now - timedelta(days=14)
    elif range_filter == "30d":
        cutoff = now - timedelta(days=30)
        prev_cutoff = now - timedelta(days=60)

    base_stmt = (
        select(AnalysisRecord, ImageRecord)
        .join(ImageRecord, AnalysisRecord.image_id == ImageRecord.id)
        .where(
            AnalysisRecord.is_demo.is_(False),
            AnalysisRecord.status.in_(["completed", "partial"]),
        )
    )
    if cutoff is not None:
        current_rows = list(
            db.execute(
                base_stmt.where(AnalysisRecord.started_at >= cutoff).order_by(desc(AnalysisRecord.started_at))
            ).all()
        )
    else:
        current_rows = list(db.execute(base_stmt.order_by(desc(AnalysisRecord.started_at))).all())

    total_completed = len(current_rows)
    likely_ai = sum(1 for ana, _ in current_rows if ana.final_assessment == "likely_ai_generated")
    likely_auth = sum(1 for ana, _ in current_rows if ana.final_assessment == "likely_authentic")
    inconclusive = total_completed - likely_ai - likely_auth

    def pct(val: int) -> float:
        return round((val / total_completed) * 100.0, 1) if total_completed > 0 else 0.0

    period_comparison = None
    if cutoff is not None and prev_cutoff is not None:
        prev_rows = list(
            db.execute(
                base_stmt.where(
                    AnalysisRecord.started_at >= prev_cutoff,
                    AnalysisRecord.started_at < cutoff,
                )
            ).all()
        )
        prev_count = len(prev_rows)
        if prev_count > 0:
            delta_pct = round(((total_completed - prev_count) / prev_count) * 100.0, 1)
            period_comparison = {
                "previous_count": prev_count,
                "current_count": total_completed,
                "change_percent": delta_pct,
            }

    # Activity series grouped by UTC date
    buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "likely_authentic": 0, "likely_ai_generated": 0, "inconclusive": 0}
    )
    for ana, _ in current_rows:
        day_key = ana.started_at.strftime("%Y-%m-%d")
        buckets[day_key]["total"] += 1
        key = ana.final_assessment or "inconclusive"
        if key in buckets[day_key]:
            buckets[day_key][key] += 1
        else:
            buckets[day_key]["inconclusive"] += 1

    activity_series = [
        {"date": day, **counts} for day, counts in sorted(buckets.items(), key=lambda x: x[0])
    ]

    recent_investigations: list[HistoryItemSchema] = []
    for ana, img in current_rows[:8]:
        rep = db.scalar(
            select(ReportRecord)
            .where(ReportRecord.analysis_id == ana.id)
            .order_by(desc(ReportRecord.created_at))
        )
        recent_investigations.append(
            HistoryItemSchema(
                analysis_id=ana.id,
                image_id=img.id,
                filename=img.original_filename,
                thumbnail_url=f"/api/images/{img.id}/thumbnail" if img.thumbnail_filename else None,
                image_variant=ana.image_variant,
                final_assessment=ana.final_assessment,
                classifier_prediction=ana.classifier_prediction,
                ai_probability=ana.ai_probability,
                authentic_probability=ana.authentic_probability,
                model_id=ana.model_id,
                model_version=ana.model_version,
                status=ana.status,
                requires_review=ana.requires_review,
                started_at=ana.started_at,
                completed_at=ana.completed_at,
                duration_ms=ana.duration_ms,
                report_id=rep.id if rep else None,
                pdf_available=bool(rep and rep.pdf_artifact_id),
                json_available=bool(rep and rep.json_artifact_id),
            )
        )

    exif_ok, exif_ver = check_exiftool_availability(settings)
    c2pa_ok, c2pa_ver = check_c2pa_availability(settings)
    active_model_info = registry.get_model_info(settings.DEFAULT_MODEL)

    return DashboardResponse(
        total_completed=total_completed,
        likely_ai_generated=likely_ai,
        likely_authentic=likely_auth,
        inconclusive=inconclusive,
        percentages={
            "likely_ai_generated": pct(likely_ai),
            "likely_authentic": pct(likely_auth),
            "inconclusive": pct(inconclusive),
        },
        period_comparison=period_comparison,
        activity_series=activity_series,
        recent_investigations=recent_investigations,
        system_summary={
            "backend_status": "connected",
            "active_model": active_model_info.display_name if active_model_info else settings.DEFAULT_MODEL,
            "model_status": active_model_info.status if active_model_info else "model_not_configured",
            "llm_provider": settings.LLM_PROVIDER,
            "exiftool_available": exif_ok,
            "exiftool_version": exif_ver,
            "c2pa_available": c2pa_ok,
            "c2pa_verifier": c2pa_ver,
            "device": str(registry.device),
        },
    )
