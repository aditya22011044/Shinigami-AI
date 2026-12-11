from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select

from app.agents.graph import execute_investigation
from app.agents.state import InvestigationState
from app.config import Settings, get_settings
from app.database.connection import SessionLocal
from app.database.entities import AnalysisRecord


class LocalJobManager:
    """Bounded thread pool for local non-blocking LangGraph investigation execution."""

    def __init__(self, max_workers: int = 2) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="aiguard-job")

    def submit_investigation(self, initial_state: InvestigationState) -> None:
        if getattr(self._executor, "_shutdown", False):
            self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="aiguard-job")
        self._executor.submit(execute_investigation, initial_state)

    def mark_interrupted_on_startup(self) -> int:
        with SessionLocal() as db:
            stale = list(
                db.scalars(
                    select(AnalysisRecord).where(AnalysisRecord.status.in_(["pending", "running"]))
                ).all()
            )
            now = datetime.now(timezone.utc)
            for rec in stale:
                rec.status = "failed"
                rec.completed_at = now
                rec.error_summary = "Investigation interrupted by backend restart."
            if stale:
                db.commit()
            return len(stale)

    def shutdown(self) -> None:
        global _job_manager
        self._executor.shutdown(wait=False)
        _job_manager = None


_job_manager: Optional[LocalJobManager] = None


def get_job_manager(settings: Optional[Settings] = None) -> LocalJobManager:
    global _job_manager
    if _job_manager is None:
        settings = settings or get_settings()
        _job_manager = LocalJobManager(max_workers=settings.MAX_CONCURRENT_ANALYSES)
    return _job_manager
