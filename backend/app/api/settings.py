from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.entities import AnalysisRecord, ArtifactRecord, ImageRecord
from app.database.repositories import SettingRepository
from app.models.registry import get_model_registry
from app.schemas.settings import LLMTestResponse, SettingsResponse, SettingsUpdateRequest
from app.services.llm_provider import is_provider_configured, test_llm_connection

router = APIRouter(tags=["Settings"])


def _compute_storage_summary(db: Session, storage_dir: Path) -> dict:
    images_count = int(db.scalar(select(func.count(ImageRecord.id))) or 0)
    analyses_count = int(db.scalar(select(func.count(AnalysisRecord.id))) or 0)
    total_bytes = 0
    if storage_dir.exists():
        for p in storage_dir.rglob("*"):
            if p.is_file():
                try:
                    total_bytes += p.stat().st_size
                except OSError:
                    pass
    return {
        "stored_images": images_count,
        "stored_investigations": analyses_count,
        "storage_bytes": total_bytes,
        "storage_mb": round(total_bytes / (1024 * 1024), 2),
    }


def _build_settings_response(db: Session) -> SettingsResponse:
    settings = get_settings()
    saved = SettingRepository.get_all(db)
    registry = get_model_registry(settings)

    default_model = str(saved.get("default_model", settings.DEFAULT_MODEL))
    auth_th = float(saved.get("authentic_threshold", settings.AUTHENTIC_THRESHOLD))
    ai_th = float(saved.get("ai_generated_threshold", settings.AI_GENERATED_THRESHOLD))
    llm_provider = str(saved.get("llm_provider", settings.LLM_PROVIDER))
    llm_providers = str(saved.get("llm_providers", settings.LLM_PROVIDERS))
    llm_model = str(saved.get("llm_model", settings.LLM_MODEL))

    active_info = registry.get_model_info(default_model)
    llm_available = is_provider_configured(llm_provider, settings)

    ext_share = bool(
        saved.get("enable_external_image_sharing", settings.ENABLE_EXTERNAL_IMAGE_SHARING)
    )
    return SettingsResponse(
        default_model=default_model,
        authentic_threshold=auth_th,
        ai_generated_threshold=ai_th,
        calibration_status=active_info.calibration_status if active_info else "uncalibrated",
        llm_provider=llm_provider,  # type: ignore[arg-type]
        llm_providers=llm_providers,
        llm_model=llm_model,
        llm_available=llm_available,
        llm_multimodal_supported=bool(ext_share and llm_provider != "disabled"),
        enable_external_image_sharing=ext_share,
        enable_llm_explanation=bool(saved.get("enable_llm_explanation", settings.ENABLE_LLM_EXPLANATION)),
        enable_forensic_visualizations=bool(
            saved.get("enable_forensic_visualizations", settings.ENABLE_FORENSIC_VISUALIZATIONS)
        ),
        enable_c2pa_verification=bool(saved.get("enable_c2pa_verification", settings.ENABLE_C2PA_VERIFICATION)),
        enable_gradcam=bool(saved.get("enable_gradcam", settings.ENABLE_GRADCAM)),
        agent_timeout_seconds=int(saved.get("agent_timeout_seconds", settings.AGENT_TIMEOUT_SECONDS)),
        agent_max_retries=int(saved.get("agent_max_retries", settings.AGENT_MAX_RETRIES)),
        enable_demo_mode=bool(saved.get("enable_demo_mode", settings.ENABLE_DEMO_MODE)),
        storage_summary=_compute_storage_summary(db, settings.storage_path),
    )


@router.get("/settings", response_model=SettingsResponse)
def get_app_settings(db: Session = Depends(get_db)):
    return _build_settings_response(db)


@router.patch("/settings", response_model=SettingsResponse)
def update_app_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    current = _build_settings_response(db)
    updates = payload.model_dump(exclude_none=True)

    new_auth = updates.get("authentic_threshold", current.authentic_threshold)
    new_ai = updates.get("ai_generated_threshold", current.ai_generated_threshold)
    if new_auth >= new_ai:
        raise HTTPException(
            status_code=422,
            detail="Authentic threshold must be strictly lower than AI-generated threshold.",
        )

    if "default_model" in updates:
        registry = get_model_registry(settings)
        if registry.get(updates["default_model"]) is None:
            raise HTTPException(status_code=400, detail=f"Unknown model '{updates['default_model']}'.")
        settings.DEFAULT_MODEL = updates["default_model"]

    if "llm_provider" in updates:
        settings.LLM_PROVIDER = updates["llm_provider"]
    if "llm_providers" in updates:
        settings.LLM_PROVIDERS = updates["llm_providers"]
    if "llm_model" in updates:
        settings.LLM_MODEL = updates["llm_model"]
    if "authentic_threshold" in updates:
        settings.AUTHENTIC_THRESHOLD = float(updates["authentic_threshold"])
    if "ai_generated_threshold" in updates:
        settings.AI_GENERATED_THRESHOLD = float(updates["ai_generated_threshold"])
    if "enable_external_image_sharing" in updates:
        settings.ENABLE_EXTERNAL_IMAGE_SHARING = bool(updates["enable_external_image_sharing"])
    if "enable_llm_explanation" in updates:
        settings.ENABLE_LLM_EXPLANATION = bool(updates["enable_llm_explanation"])
    if "enable_forensic_visualizations" in updates:
        settings.ENABLE_FORENSIC_VISUALIZATIONS = bool(updates["enable_forensic_visualizations"])
    if "enable_c2pa_verification" in updates:
        settings.ENABLE_C2PA_VERIFICATION = bool(updates["enable_c2pa_verification"])
    if "enable_gradcam" in updates:
        settings.ENABLE_GRADCAM = bool(updates["enable_gradcam"])
    if "agent_timeout_seconds" in updates:
        settings.AGENT_TIMEOUT_SECONDS = int(updates["agent_timeout_seconds"])
    if "agent_max_retries" in updates:
        settings.AGENT_MAX_RETRIES = int(updates["agent_max_retries"])
    if "enable_demo_mode" in updates:
        settings.ENABLE_DEMO_MODE = bool(updates["enable_demo_mode"])

    SettingRepository.set_many(db, updates)
    return _build_settings_response(db)


@router.post("/settings/test-llm", response_model=LLMTestResponse)
def test_llm_endpoint():
    return test_llm_connection(get_settings())


@router.post("/settings/storage/cleanup")
def cleanup_storage(
    scope: Literal["unreferenced_artifacts", "all_data"] = Query(default="unreferenced_artifacts"),
    confirm: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if scope == "unreferenced_artifacts":
        known_paths = {a.storage_path for a in db.scalars(select(ArtifactRecord)).all()}
        removed = 0
        for sub in [
            settings.heatmaps_dir,
            settings.overlays_dir,
            settings.forensic_vis_dir,
            settings.reports_dir,
        ]:
            if sub.exists():
                for f in sub.iterdir():
                    if f.is_file() and f.name != ".gitkeep" and str(f) not in known_paths:
                        f.unlink(missing_ok=True)
                        removed += 1
        return {"scope": scope, "removed_files": removed}

    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation (?confirm=true) is required to delete all local investigation data.",
        )

    db.execute(delete(AnalysisRecord))
    db.execute(delete(ImageRecord))
    db.commit()
    removed = 0
    for sub in [
        settings.originals_dir,
        settings.thumbnails_dir,
        settings.enhanced_dir,
        settings.heatmaps_dir,
        settings.overlays_dir,
        settings.forensic_vis_dir,
        settings.reports_dir,
    ]:
        if sub.exists():
            for f in sub.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    f.unlink(missing_ok=True)
                    removed += 1
    return {"scope": scope, "removed_files": removed, "message": "All local investigation records and files cleared."}
