from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.repositories import ImageRepository
from app.schemas.forensics import ForensicsRequest, ForensicsResponse
from app.services.forensic_analysis import run_forensic_suite

router = APIRouter(tags=["Digital Forensics"])


@router.post("/forensics", response_model=ForensicsResponse)
def run_forensics_endpoint(req: ForensicsRequest, db: Session = Depends(get_db)):
    img = ImageRepository.get_by_id(db, req.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    payload = run_forensic_suite(
        image=img,
        db=db,
        analysis_id=None,
        requested_methods=req.requested_methods,
    )
    return ForensicsResponse(**payload)
