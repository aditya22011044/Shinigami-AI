from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.entities import MetadataResultRecord
from app.database.repositories import ImageRepository
from app.schemas.forensics import MetadataRequest, MetadataResponse
from app.services.metadata_extractor import extract_all_metadata
from app.utils.security import new_id

router = APIRouter(tags=["Metadata & Provenance"])


@router.post("/metadata", response_model=MetadataResponse)
def extract_metadata_endpoint(req: MetadataRequest, db: Session = Depends(get_db)):
    img = ImageRepository.get_by_id(db, req.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    res = extract_all_metadata(img)
    db.add(
        MetadataResultRecord(
            id=new_id("meta"),
            image_id=img.id,
            analysis_id=None,
            exif_json=json.dumps(res.exif),
            iptc_json=json.dumps(res.iptc),
            xmp_json=json.dumps(res.xmp),
            provenance_json=res.provenance.model_dump_json(),
            extraction_status=res.extraction_status,
        )
    )
    db.commit()
    return res


@router.get("/images/{image_id}/metadata", response_model=MetadataResponse)
def get_image_metadata(image_id: str, db: Session = Depends(get_db)):
    img = ImageRepository.get_by_id(db, image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    # Always return fresh structured response including file info and C2PA status
    _ = db.scalar(
        select(MetadataResultRecord)
        .where(MetadataResultRecord.image_id == image_id)
        .order_by(desc(MetadataResultRecord.created_at))
    )
    return extract_all_metadata(img)
