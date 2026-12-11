from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.entities import EnhancementRecord
from app.database.repositories import ImageRepository
from app.schemas.enhancement import (
    EnhancementParameters,
    EnhancementPreviewResponse,
    EnhancementResponse,
)
from app.services.enhancement import (
    apply_and_save_enhancement,
    generate_enhancement_preview,
)

router = APIRouter(tags=["Enhancement"])


@router.post("/enhance/preview", response_model=EnhancementPreviewResponse)
def preview_enhancement(params: EnhancementParameters, db: Session = Depends(get_db)):
    img = ImageRepository.get_by_id(db, params.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    return generate_enhancement_preview(img, params)


@router.post("/enhance", response_model=EnhancementResponse)
def apply_enhancement(params: EnhancementParameters, db: Session = Depends(get_db)):
    img = ImageRepository.get_by_id(db, params.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    return apply_and_save_enhancement(img, params, db)


@router.get("/enhancements/{enhancement_id}")
def get_enhancement_info(enhancement_id: str, db: Session = Depends(get_db)):
    rec = db.get(EnhancementRecord, enhancement_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Enhancement record not found.")
    return {
        "enhancement_id": rec.id,
        "original_image_id": rec.original_image_id,
        "enhanced_image_id": rec.enhanced_image_id,
        "parameters": json.loads(rec.parameters_json),
        "processing_duration": rec.processing_duration,
        "created_at": rec.created_at,
    }


@router.get("/images/{image_id}/enhancements")
def list_image_enhancements(image_id: str, db: Session = Depends(get_db)):
    rows = list(
        db.scalars(
            select(EnhancementRecord)
            .where(EnhancementRecord.original_image_id == image_id)
            .order_by(desc(EnhancementRecord.created_at))
        ).all()
    )
    return [
        {
            "enhancement_id": r.id,
            "original_image_id": r.original_image_id,
            "enhanced_image_id": r.enhanced_image_id,
            "parameters": json.loads(r.parameters_json),
            "processing_duration": r.processing_duration,
            "created_at": r.created_at,
        }
        for r in rows
    ]
