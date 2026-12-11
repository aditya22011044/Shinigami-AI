from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.entities import ReportRecord
from app.database.repositories import AnalysisRepository
from app.schemas.settings import HistoryItemSchema, HistoryListResponse

router = APIRouter(tags=["History"])


@router.get("/history", response_model=HistoryListResponse)
def list_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    classification: Optional[str] = None,
    model_id: Optional[str] = None,
    status: Optional[str] = None,
    image_variant: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort_by: str = Query(default="started_at"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
):
    rows, total = AnalysisRepository.list_history(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        classification=classification,
        model_id=model_id,
        status=status,
        image_variant=image_variant,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        include_demo=False,
    )

    items: list[HistoryItemSchema] = []
    for ana, img in rows:
        rep = db.scalar(
            select(ReportRecord)
            .where(ReportRecord.analysis_id == ana.id)
            .order_by(desc(ReportRecord.created_at))
        )
        items.append(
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

    total_pages = max(1, math.ceil(total / page_size))
    return HistoryListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.delete("/history/{analysis_id}")
def delete_history_item(analysis_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    res = AnalysisRepository.delete_with_unreferenced_artifacts(db, analysis_id, settings.storage_path)
    if not res["deleted"]:
        raise HTTPException(status_code=404, detail=res["message"])
    return res
