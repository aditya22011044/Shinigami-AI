from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from app.agents.video_graph import execute_video_investigation
from app.agents.video_state import VideoInvestigationState
from app.config import Settings, get_settings
from app.database.connection import SessionLocal
from app.database.video_repositories import VideoInvestigationRepository


class VideoJobManager:
    """Bounded thread pool for local non-blocking LangGraph video investigation execution."""

    def __init__(self, max_workers: int = 2) -> None:
        self._max_workers = max_workers
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="aiguard-video")

    def submit_investigation(self, initial_state: VideoInvestigationState) -> None:
        if getattr(self._executor, "_shutdown", False):
            self._executor = ThreadPoolExecutor(max_workers=self._max_workers, thread_name_prefix="aiguard-video")
        self._executor.submit(execute_video_investigation, initial_state)

    def mark_interrupted_on_startup(self) -> int:
        with SessionLocal() as db:
            return VideoInvestigationRepository.mark_interrupted_on_startup(db)

    def shutdown(self) -> None:
        global _video_job_manager
        self._executor.shutdown(wait=False)
        _video_job_manager = None


_video_job_manager: Optional[VideoJobManager] = None


def get_video_job_manager(settings: Optional[Settings] = None) -> VideoJobManager:
    global _video_job_manager
    if _video_job_manager is None:
        settings = settings or get_settings()
        _video_job_manager = VideoJobManager(max_workers=settings.MAX_CONCURRENT_ANALYSES)
    return _video_job_manager
