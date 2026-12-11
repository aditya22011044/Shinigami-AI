from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.repositories import ImageRepository, SettingRepository
from app.schemas.analysis import DetectRequest, DetectionResultSchema
from app.services.inference import run_detection_inference

router = APIRouter(tags=["Detection"])


@router.post("/detect", response_model=DetectionResultSchema)
def detect_image(req: DetectRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    img = ImageRepository.get_by_id(db, req.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    saved = SettingRepository.get_all(db)
    return run_detection_inference(
        image=img,
        model_id=req.model_id or saved.get("default_model") or settings.DEFAULT_MODEL,
        authentic_threshold=float(saved.get("authentic_threshold", settings.AUTHENTIC_THRESHOLD)),
        ai_generated_threshold=float(saved.get("ai_generated_threshold", settings.AI_GENERATED_THRESHOLD)),
        settings=settings,
    )
