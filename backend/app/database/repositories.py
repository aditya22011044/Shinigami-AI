from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.database.entities import (
    AgentExecutionRecord,
    AnalysisRecord,
    ArtifactRecord,
    EnhancementRecord,
    EvidenceRecord,
    ForensicResultRecord,
    ImageRecord,
    MetadataResultRecord,
    ReportRecord,
    SettingRecord,
)


def _safe_unlink(path_str: Optional[str]) -> None:
    if not path_str:
        return
    try:
        p = Path(path_str)
        if p.exists() and p.is_file():
            p.unlink()
    except OSError:
        pass


class ImageRepository:
    @staticmethod
    def create(db: Session, record: ImageRecord) -> ImageRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, image_id: str) -> Optional[ImageRecord]:
        return db.get(ImageRecord, image_id)

    @staticmethod
    def list_all(db: Session, limit: int = 100) -> list[ImageRecord]:
        stmt = select(ImageRecord).order_by(desc(ImageRecord.created_at)).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def count_references(db: Session, image_id: str) -> dict[str, int]:
        analyses_count = db.scalar(
            select(func.count(AnalysisRecord.id)).where(AnalysisRecord.image_id == image_id)
        ) or 0
        child_images_count = db.scalar(
            select(func.count(ImageRecord.id)).where(ImageRecord.parent_image_id == image_id)
        ) or 0
        enhancements_count = db.scalar(
            select(func.count(EnhancementRecord.id)).where(
                or_(
                    EnhancementRecord.original_image_id == image_id,
                    EnhancementRecord.enhanced_image_id == image_id,
                )
            )
        ) or 0
        return {
            "analyses": int(analyses_count),
            "child_images": int(child_images_count),
            "enhancements": int(enhancements_count),
        }

    @staticmethod
    def delete_if_unreferenced(db: Session, image_id: str, storage_dir: Path) -> tuple[bool, str]:
        img = db.get(ImageRecord, image_id)
        if not img:
            return False, "Image not found."
        refs = ImageRepository.count_references(db, image_id)
        if refs["analyses"] > 0 or refs["child_images"] > 0:
            return False, (
                f"Image is still referenced by {refs['analyses']} analyses and "
                f"{refs['child_images']} derived images."
            )

        folder = storage_dir / ("enhanced" if img.variant_type == "enhanced" else "originals")
        file_path = folder / img.storage_filename
        thumb_path = (storage_dir / "thumbnails" / img.thumbnail_filename) if img.thumbnail_filename else None

        db.delete(img)
        db.commit()
        _safe_unlink(str(file_path))
        if thumb_path:
            _safe_unlink(str(thumb_path))
        return True, "Image deleted."


class AnalysisRepository:
    @staticmethod
    def create(db: Session, record: AnalysisRecord) -> AnalysisRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, analysis_id: str) -> Optional[AnalysisRecord]:
        return db.get(AnalysisRecord, analysis_id)

    @staticmethod
    def update(db: Session, record: AnalysisRecord) -> AnalysisRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def list_history(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        classification: Optional[str] = None,
        model_id: Optional[str] = None,
        status: Optional[str] = None,
        image_variant: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "started_at",
        sort_order: str = "desc",
        include_demo: bool = False,
    ) -> tuple[list[tuple[AnalysisRecord, ImageRecord]], int]:
        stmt = select(AnalysisRecord, ImageRecord).join(ImageRecord, AnalysisRecord.image_id == ImageRecord.id)
        count_stmt = select(func.count(AnalysisRecord.id)).join(ImageRecord, AnalysisRecord.image_id == ImageRecord.id)

        filters = []
        if not include_demo:
            filters.append(AnalysisRecord.is_demo.is_(False))
        if search:
            like = f"%{search.strip()}%"
            filters.append(
                or_(
                    ImageRecord.original_filename.ilike(like),
                    AnalysisRecord.id.ilike(like),
                    AnalysisRecord.model_id.ilike(like),
                )
            )
        if classification and classification != "all":
            filters.append(AnalysisRecord.final_assessment == classification)
        if model_id and model_id != "all":
            filters.append(AnalysisRecord.model_id == model_id)
        if status and status != "all":
            filters.append(AnalysisRecord.status == status)
        if image_variant and image_variant != "all":
            filters.append(AnalysisRecord.image_variant == image_variant)
        if date_from:
            filters.append(AnalysisRecord.started_at >= date_from)
        if date_to:
            filters.append(AnalysisRecord.started_at <= date_to)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)

        sort_col = {
            "started_at": AnalysisRecord.started_at,
            "ai_probability": AnalysisRecord.ai_probability,
            "duration_ms": AnalysisRecord.duration_ms,
            "filename": ImageRecord.original_filename,
        }.get(sort_by, AnalysisRecord.started_at)

        stmt = stmt.order_by(desc(sort_col) if sort_order == "desc" else sort_col)
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = list(db.execute(stmt).all())
        return [(r[0], r[1]) for r in rows], total

    @staticmethod
    def delete_with_unreferenced_artifacts(
        db: Session, analysis_id: str, storage_dir: Path
    ) -> dict[str, Any]:
        analysis = db.get(AnalysisRecord, analysis_id)
        if not analysis:
            return {"deleted": False, "message": "Investigation not found."}

        image_id = analysis.image_id
        artifacts = list(db.scalars(select(ArtifactRecord).where(ArtifactRecord.analysis_id == analysis_id)).all())
        artifact_paths = [a.storage_path for a in artifacts]

        # Check if any other analysis references the same artifact path (rare, since artifacts belong to analysis_id)
        paths_to_remove: list[str] = []
        for p in artifact_paths:
            other_refs = db.scalar(
                select(func.count(ArtifactRecord.id)).where(
                    ArtifactRecord.storage_path == p,
                    ArtifactRecord.analysis_id != analysis_id,
                )
            ) or 0
            if other_refs == 0:
                paths_to_remove.append(p)

        db.delete(analysis)
        db.commit()

        for p in paths_to_remove:
            _safe_unlink(p)

        # Clean up image only if no other analyses or child images reference it
        refs = ImageRepository.count_references(db, image_id)
        image_deleted = False
        if refs["analyses"] == 0 and refs["child_images"] == 0 and refs["enhancements"] == 0:
            ok, _ = ImageRepository.delete_if_unreferenced(db, image_id, storage_dir)
            image_deleted = ok

        return {
            "deleted": True,
            "analysis_id": analysis_id,
            "artifacts_deleted": len(paths_to_remove),
            "image_deleted": image_deleted,
            "message": "Investigation deleted safely.",
        }


class ArtifactRepository:
    @staticmethod
    def create(db: Session, record: ArtifactRecord) -> ArtifactRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, artifact_id: str) -> Optional[ArtifactRecord]:
        return db.get(ArtifactRecord, artifact_id)


class SettingRepository:
    @staticmethod
    def get_all(db: Session) -> dict[str, Any]:
        rows = db.scalars(select(SettingRecord)).all()
        out: dict[str, Any] = {}
        for row in rows:
            try:
                out[row.key] = json.loads(row.value)
            except json.JSONDecodeError:
                out[row.key] = row.value
        return out

    @staticmethod
    def set_many(db: Session, updates: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc)
        for k, v in updates.items():
            existing = db.get(SettingRecord, k)
            serialized = json.dumps(v)
            if existing:
                existing.value = serialized
                existing.updated_at = now
            else:
                db.add(SettingRecord(key=k, value=serialized, updated_at=now))
        db.commit()
