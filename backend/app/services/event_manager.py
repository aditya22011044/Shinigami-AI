from __future__ import annotations

import asyncio
import json
import threading
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Optional

from app.schemas.analysis import WorkflowEventSchema
from app.utils.security import new_id


class EventManager:
    """In-memory + DB-persisted SSE event stream manager with reconnection replay."""

    def __init__(self) -> None:
        self._events: dict[str, list[WorkflowEventSchema]] = defaultdict(list)
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = defaultdict(list)
        self._lock = threading.Lock()

    def emit(
        self,
        analysis_id: str,
        event_type: str,
        status: str,
        message: str,
        agent_id: Optional[str] = None,
        duration_ms: Optional[int] = None,
        output_summary: Optional[str] = None,
    ) -> WorkflowEventSchema:
        ev = WorkflowEventSchema(
            event_id=new_id("evt"),
            analysis_id=analysis_id,
            event_type=event_type,
            agent_id=agent_id,
            status=status,
            timestamp=datetime.now(timezone.utc),
            message=message,
            duration_ms=duration_ms,
            output_summary=output_summary,
        )
        with self._lock:
            self._events[analysis_id].append(ev)
            subs = list(self._subscribers.get(analysis_id, []))

        for loop, queue in subs:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, ev)
            except RuntimeError:
                pass
        return ev

    def get_events(self, analysis_id: str) -> list[WorkflowEventSchema]:
        with self._lock:
            return list(self._events.get(analysis_id, []))

    def load_persisted_events(self, analysis_id: str, raw_events_json: Optional[str]) -> list[WorkflowEventSchema]:
        if not raw_events_json:
            return []
        try:
            items = json.loads(raw_events_json)
            return [WorkflowEventSchema.model_validate(item) for item in items]
        except Exception:
            return []

    async def subscribe(
        self,
        analysis_id: str,
        last_event_id: Optional[str] = None,
        persisted_events: Optional[list[WorkflowEventSchema]] = None,
    ) -> AsyncGenerator[str, None]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()

        with self._lock:
            existing = list(self._events.get(analysis_id, [])) or list(persisted_events or [])
            self._subscribers[analysis_id].append((loop, queue))

        try:
            # Replay missed events on initial connect / reconnect
            replay = existing
            if last_event_id:
                idx = next((i for i, e in enumerate(existing) if e.event_id == last_event_id), -1)
                if idx >= 0:
                    replay = existing[idx + 1 :]

            terminal_types = {"analysis.completed", "analysis.partial", "analysis.failed"}
            already_finished = False
            for ev in replay:
                yield f"id: {ev.event_id}\nevent: {ev.event_type}\ndata: {ev.model_dump_json()}\n\n"
                if ev.event_type in terminal_types:
                    already_finished = True

            if already_finished:
                return

            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"id: {ev.event_id}\nevent: {ev.event_type}\ndata: {ev.model_dump_json()}\n\n"
                    if ev.event_type in terminal_types:
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            with self._lock:
                subs = self._subscribers.get(analysis_id, [])
                self._subscribers[analysis_id] = [s for s in subs if s[1] is not queue]


_event_manager = EventManager()


def get_event_manager() -> EventManager:
    return _event_manager
