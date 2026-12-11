from __future__ import annotations

from datetime import datetime, timezone

import torch
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.models.registry import get_model_registry
from app.schemas.common import HealthResponse, ModelInfoResponse
from app.services.c2pa_verifier import check_c2pa_availability
from app.services.metadata_extractor import check_exiftool_availability

router = APIRouter(tags=["System & Models"])


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)):
    settings = get_settings()
    registry = get_model_registry(settings)

    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    exiftool_ok, exiftool_ver = check_exiftool_availability(settings)
    c2pa_ok, c2pa_ver = check_c2pa_availability(settings)

    llm_status = "disabled"
    if settings.LLM_PROVIDER != "disabled":
        if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            llm_status = "configured"
        elif settings.LLM_PROVIDER == "azure_openai" and settings.AZURE_OPENAI_API_KEY:
            llm_status = "configured"
        elif settings.LLM_PROVIDER == "ollama":
            llm_status = "configured"
        elif settings.LLM_PROVIDER == "nvidia" and settings.NVIDIA_API_KEY:
            llm_status = "configured"
        else:
            llm_status = "missing_credentials"

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        backend_status="running",
        database_status=db_status,
        available_device="cuda" if torch.cuda.is_available() and registry.device.type == "cuda" else str(registry.device),
        cuda_available=torch.cuda.is_available(),
        model_registry_status=registry.summary_status(),
        active_default_model=settings.DEFAULT_MODEL,
        configured_models_count=registry.configured_count(),
        llm_provider=settings.LLM_PROVIDER,
        llm_status=llm_status,
        exiftool_available=exiftool_ok,
        exiftool_version=exiftool_ver,
        c2pa_available=c2pa_ok,
        c2pa_verifier=c2pa_ver,
        demo_mode_enabled=settings.ENABLE_DEMO_MODE,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/models", response_model=list[ModelInfoResponse])
def list_models():
    registry = get_model_registry()
    return registry.list_models()


@router.post("/models/refresh", response_model=list[ModelInfoResponse])
def refresh_models():
    registry = get_model_registry()
    registry.refresh()
    return registry.list_models()


@router.get("/models/{model_id}", response_model=ModelInfoResponse)
def get_model(model_id: str):
    registry = get_model_registry()
    info = registry.get_model_info(model_id)
    if info is None:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' not found in registry.")
    return info
