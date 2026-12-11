from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.repositories import ImageRepository
from app.schemas.image import ImageDetailResponse, ImageUploadResponse
from app.services.image_storage import (
    compute_aspect_ratio,
    get_image_file_path,
    save_uploaded_image,
)

router = APIRouter(tags=["Images"])


def _to_upload_response(rec) -> ImageUploadResponse:
    return ImageUploadResponse(
        image_id=rec.id,
        filename=rec.original_filename,
        format=rec.file_format,
        mime_type=rec.mime_type,
        size_bytes=rec.size_bytes,
        width=rec.width,
        height=rec.height,
        megapixels=round((rec.width * rec.height) / 1_000_000, 3),
        aspect_ratio=compute_aspect_ratio(rec.width, rec.height),
        sha256=rec.sha256,
        variant_type=rec.variant_type,
        parent_image_id=rec.parent_image_id,
        preview_url=f"/api/images/{rec.id}/original",
        thumbnail_url=f"/api/images/{rec.id}/thumbnail" if rec.thumbnail_filename else None,
        created_at=rec.created_at,
    )


@router.post("/upload", response_model=ImageUploadResponse, status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    rec = await save_uploaded_image(file, db)
    return _to_upload_response(rec)


@router.get("/images/{image_id}", response_model=ImageDetailResponse)
def get_image_info(image_id: str, db: Session = Depends(get_db)):
    rec = ImageRepository.get_by_id(db, image_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    refs = ImageRepository.count_references(db, image_id)
    base = _to_upload_response(rec).model_dump()
    return ImageDetailResponse(
        **base,
        analyses_count=refs["analyses"],
        child_images_count=refs["child_images"],
    )


@router.get("/images/{image_id}/original")
def get_original_image(image_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = ImageRepository.get_by_id(db, image_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    path = get_image_file_path(rec, settings)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file missing from storage.")
    return FileResponse(
        path=str(path),
        media_type=rec.mime_type,
        filename=rec.original_filename,
    )


@router.get("/images/{image_id}/thumbnail")
def get_image_thumbnail(image_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rec = ImageRepository.get_by_id(db, image_id)
    if rec is None or not rec.thumbnail_filename:
        raise HTTPException(status_code=404, detail="Thumbnail not found.")
    path = settings.thumbnails_dir / rec.thumbnail_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail file missing.")
    return FileResponse(path=str(path), media_type="image/jpeg")


@router.delete("/images/{image_id}")
def delete_image(image_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    ok, msg = ImageRepository.delete_if_unreferenced(db, image_id, settings.storage_path)
    if not ok:
        status = 404 if "not found" in msg.lower() else 409
        raise HTTPException(status_code=status, detail=msg)
    return {"deleted": True, "image_id": image_id, "message": msg}
