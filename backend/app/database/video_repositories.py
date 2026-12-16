from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.database.entities import (
    VideoArtifactRecord,
    VideoAssetRecord,
    VideoClipPredictionRecord,
    VideoForensicResultRecord,
    VideoFrameRecord,
    VideoInvestigationRecord,
    VideoReportRecord,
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


class VideoRepository:
    """CRUD for uploaded video assets."""

    @staticmethod
    def create(db: Session, record: VideoAssetRecord) -> VideoAssetRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, video_id: str) -> Optional[VideoAssetRecord]:
        return db.get(VideoAssetRecord, video_id)

    @staticmethod
    def list_all(db: Session, limit: int = 100) -> list[VideoAssetRecord]:
        stmt = select(VideoAssetRecord).order_by(desc(VideoAssetRecord.created_at)).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def count_investigations(db: Session, video_id: str) -> int:
        return int(
            db.scalar(
                select(func.count(VideoInvestigationRecord.id)).where(
                    VideoInvestigationRecord.video_id == video_id
                )
            )
            or 0
        )

    @staticmethod
    def delete_if_unreferenced(
        db: Session, video_id: str, settings: Any
    ) -> tuple[bool, str]:
        record = db.get(VideoAssetRecord, video_id)
        if not record:
            return False, "Video not found."
        refs = VideoRepository.count_investigations(db, video_id)
        if refs > 0:
            return False, f"Video is still referenced by {refs} investigations."

        path = settings.video_originals_dir / record.storage_filename
        thumb = (
            settings.video_thumbnails_dir / record.thumbnail_filename
            if record.thumbnail_filename
            else None
        )
        preview = (
            settings.video_previews_dir / record.preview_filename
            if record.preview_filename
            else None
        )
        db.delete(record)
        db.commit()
        _safe_unlink(str(path))
        if thumb:
            _safe_unlink(str(thumb))
        if preview:
            _safe_unlink(str(preview))
        return True, "Video deleted."


class VideoInvestigationRepository:
    """CRUD for video investigations (jobs)."""

    TERMINAL_STATUSES = {"completed", "partial", "failed", "cancelled"}

    @staticmethod
    def create(db: Session, record: VideoInvestigationRecord) -> VideoInvestigationRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, investigation_id: str) -> Optional[VideoInvestigationRecord]:
        return db.get(VideoInvestigationRecord, investigation_id)

    @staticmethod
    def update(db: Session, record: VideoInvestigationRecord) -> VideoInvestigationRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def set_status(
        db: Session,
        investigation_id: str,
        status: str,
        *,
        error_summary: Optional[str] = None,
    ) -> Optional[VideoInvestigationRecord]:
        record = db.get(VideoInvestigationRecord, investigation_id)
        if not record:
            return None
        record.status = status
        if error_summary is not None:
            record.error_summary = error_summary
        if status in VideoInvestigationRepository.TERMINAL_STATUSES:
            record.completed_at = datetime.now(timezone.utc)
            if record.started_at is not None:
                started = record.started_at
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                record.duration_ms = int((record.completed_at - started).total_seconds() * 1000)
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def request_cancel(db: Session, investigation_id: str) -> Optional[VideoInvestigationRecord]:
        """Best-effort cancel: mark a pending/running investigation terminal as 'cancelled'.

        Investigations already in a terminal state are left untouched.
        """
        record = db.get(VideoInvestigationRecord, investigation_id)
        if not record:
            return None
        if record.status not in VideoInvestigationRepository.TERMINAL_STATUSES:
            record.status = "cancelled"
            record.error_summary = record.error_summary or "Cancelled by user."
            record.completed_at = datetime.now(timezone.utc)
            if record.started_at is not None:
                started = record.started_at
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                record.duration_ms = int((record.completed_at - started).total_seconds() * 1000)
            db.add(record)
            db.commit()
            db.refresh(record)
        return record

    @staticmethod
    def mark_interrupted_on_startup(db: Session) -> int:
        """Any investigation left pending/running at boot was interrupted by a restart."""
        rows = list(
            db.scalars(
                select(VideoInvestigationRecord).where(
                    VideoInvestigationRecord.status.in_(["pending", "running"])
                )
            ).all()
        )
        for record in rows:
            record.status = "failed"
            record.error_summary = "Interrupted by application restart."
            record.completed_at = datetime.now(timezone.utc)
        if rows:
            db.commit()
        return len(rows)

    @staticmethod
    def list_history(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        classification: Optional[str] = None,
        model_id: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "started_at",
        sort_order: str = "desc",
    ) -> tuple[list[tuple[VideoInvestigationRecord, VideoAssetRecord]], int]:
        stmt = select(VideoInvestigationRecord, VideoAssetRecord).join(
            VideoAssetRecord, VideoInvestigationRecord.video_id == VideoAssetRecord.id
        )
        count_stmt = select(func.count(VideoInvestigationRecord.id)).join(
            VideoAssetRecord, VideoInvestigationRecord.video_id == VideoAssetRecord.id
        )

        filters = []
        if search:
            like = f"%{search.strip()}%"
            filters.append(
                or_(
                    VideoAssetRecord.original_filename.ilike(like),
                    VideoInvestigationRecord.id.ilike(like),
                    VideoInvestigationRecord.model_id.ilike(like),
                )
            )
        if classification and classification != "all":
            filters.append(VideoInvestigationRecord.final_assessment == classification)
        if model_id and model_id != "all":
            filters.append(VideoInvestigationRecord.model_id == model_id)
        if status and status != "all":
            filters.append(VideoInvestigationRecord.status == status)
        if date_from:
            filters.append(VideoInvestigationRecord.started_at >= date_from)
        if date_to:
            filters.append(VideoInvestigationRecord.started_at <= date_to)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)

        sort_col = {
            "started_at": VideoInvestigationRecord.started_at,
            "duration_ms": VideoInvestigationRecord.duration_ms,
            "filename": VideoAssetRecord.original_filename,
            "assessment": VideoInvestigationRecord.final_assessment,
        }.get(sort_by, VideoInvestigationRecord.started_at)

        stmt = stmt.order_by(desc(sort_col) if sort_order == "desc" else sort_col)
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = list(db.execute(stmt).all())
        return [(r[0], r[1]) for r in rows], total

    @staticmethod
    def dashboard_counts(db: Session) -> dict[str, int]:
        total = int(
            db.scalar(
                select(func.count(VideoInvestigationRecord.id)).where(
                    VideoInvestigationRecord.status.in_(["completed", "partial"])
                )
            )
            or 0
        )
        distribution: dict[str, int] = {}
        rows = db.execute(
            select(VideoInvestigationRecord.final_assessment, func.count(VideoInvestigationRecord.id))
            .where(VideoInvestigationRecord.status.in_(["completed", "partial"]))
            .group_by(VideoInvestigationRecord.final_assessment)
        ).all()
        for assessment, count in rows:
            distribution[str(assessment or "unknown")] = int(count)
        return {"total": total, "distribution": distribution}

    @staticmethod
    def delete_cascade(
        db: Session, investigation_id: str, settings: Any
    ) -> dict[str, Any]:
        record = db.get(VideoInvestigationRecord, investigation_id)
        if not record:
            return {"deleted": False, "message": "Investigation not found."}

        video_id = record.video_id
        artifacts = list(
            db.scalars(
                select(VideoArtifactRecord).where(
                    VideoArtifactRecord.investigation_id == investigation_id
                )
            ).all()
        )
        paths = [a.storage_path for a in artifacts]

        db.delete(record)
        db.commit()

        for p in paths:
            _safe_unlink(p)

        video_deleted = False
        if VideoRepository.count_investigations(db, video_id) == 0:
            ok, _ = VideoRepository.delete_if_unreferenced(db, video_id, settings)
            video_deleted = ok

        return {
            "deleted": True,
            "investigation_id": investigation_id,
            "artifacts_deleted": len(paths),
            "video_deleted": video_deleted,
            "message": "Video investigation deleted safely.",
        }

    @staticmethod
    def reconstruct_events(db: Session, investigation_id: str) -> list[dict[str, Any]]:
        record = db.get(VideoInvestigationRecord, investigation_id)
        if not record or not record.events_json:
            return []
        try:
            parsed = json.loads(record.events_json)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []


class VideoClipRepository:
    @staticmethod
    def bulk_create(
        db: Session, records: list[VideoClipPredictionRecord]
    ) -> list[VideoClipPredictionRecord]:
        if not records:
            return []
        db.add_all(records)
        db.commit()
        return records

    @staticmethod
    def list_for_investigation(
        db: Session, investigation_id: str
    ) -> list[VideoClipPredictionRecord]:
        stmt = (
            select(VideoClipPredictionRecord)
            .where(VideoClipPredictionRecord.investigation_id == investigation_id)
            .order_by(VideoClipPredictionRecord.clip_index)
        )
        return list(db.scalars(stmt).all())


class VideoFrameRepository:
    @staticmethod
    def bulk_create(db: Session, records: list[VideoFrameRecord]) -> list[VideoFrameRecord]:
        if not records:
            return []
        db.add_all(records)
        db.commit()
        return records

    @staticmethod
    def list_for_investigation(db: Session, investigation_id: str) -> list[VideoFrameRecord]:
        stmt = (
            select(VideoFrameRecord)
            .where(VideoFrameRecord.investigation_id == investigation_id)
            .order_by(VideoFrameRecord.frame_index)
        )
        return list(db.scalars(stmt).all())


class VideoForensicRepository:
    @staticmethod
    def create(db: Session, record: VideoForensicResultRecord) -> VideoForensicResultRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def list_for_investigation(
        db: Session, investigation_id: str
    ) -> list[VideoForensicResultRecord]:
        stmt = select(VideoForensicResultRecord).where(
            VideoForensicResultRecord.investigation_id == investigation_id
        )
        return list(db.scalars(stmt).all())


class VideoArtifactRepository:
    @staticmethod
    def create(db: Session, record: VideoArtifactRecord) -> VideoArtifactRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, artifact_id: str) -> Optional[VideoArtifactRecord]:
        return db.get(VideoArtifactRecord, artifact_id)

    @staticmethod
    def list_for_investigation(db: Session, investigation_id: str) -> list[VideoArtifactRecord]:
        stmt = select(VideoArtifactRecord).where(
            VideoArtifactRecord.investigation_id == investigation_id
        )
        return list(db.scalars(stmt).all())


class VideoReportRepository:
    @staticmethod
    def create(db: Session, record: VideoReportRecord) -> VideoReportRecord:
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, report_id: str) -> Optional[VideoReportRecord]:
        return db.get(VideoReportRecord, report_id)

    @staticmethod
    def get_for_investigation(
        db: Session, investigation_id: str
    ) -> Optional[VideoReportRecord]:
        stmt = (
            select(VideoReportRecord)
            .where(VideoReportRecord.investigation_id == investigation_id)
            .order_by(desc(VideoReportRecord.created_at))
            .limit(1)
        )
        return db.scalars(stmt).first()
