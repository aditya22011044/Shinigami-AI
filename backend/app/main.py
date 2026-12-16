from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    analysis,
    dashboard,
    detection,
    enhancement,
    forensics,
    health,
    history,
    metadata,
    reports,
    settings as settings_router,
    upload,
    video,
)
from app.config import get_settings
from app.database.connection import init_db
from app.models.registry import get_model_registry
from app.models.video.registry import get_video_model_registry
from app.services.job_manager import get_job_manager
from app.services.video_job_manager import get_video_job_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = get_settings()
    cfg.ensure_directories()
    init_db()
    get_model_registry(cfg)
    get_video_model_registry(cfg)
    jm = get_job_manager(cfg)
    jm.mark_interrupted_on_startup()
    vjm = get_video_job_manager(cfg)
    vjm.mark_interrupted_on_startup()
    yield
    jm.shutdown()
    vjm.shutdown()


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="Shinigami API",
        description="Agentic AI-Powered Multimodal Image & Video Authenticity Detection, Enhancement and Digital Forensics System",
        version="1.0.0",
        lifespan=lifespan,
    )

    allowed_origins = [
        cfg.FRONTEND_ORIGIN,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(dict.fromkeys(allowed_origins)),
        # The Vite dev server may bind to any free port (5173, 5174, ...), so
        # always accept any localhost/127.0.0.1 origin regardless of port.
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        # Never leak stack traces or secrets in API responses
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "detail": "An unexpected internal error occurred while processing the request.",
            },
        )

    for router_mod in [
        health,
        upload,
        analysis,
        detection,
        metadata,
        forensics,
        enhancement,
        reports,
        history,
        dashboard,
        settings_router,
        video,
    ]:
        app.include_router(router_mod.router, prefix="/api")

    return app


app = create_app()
