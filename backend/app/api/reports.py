from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.database.entities import AnalysisRecord, ArtifactRecord, ImageRecord, ReportRecord
from app.database.repositories import ArtifactRepository
from app.schemas.analysis import FullAnalysisResponse
from app.services.report_generator import generate_investigation_reports
from app.utils.security import is_path_within

router = APIRouter(tags=["Reports & Artifacts"])


@router.get("/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db)):
    rep = db.get(ReportRecord, report_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    return {
        "report_id": rep.id,
        "analysis_id": rep.analysis_id,
        "pdf_available": bool(rep.pdf_artifact_id),
        "json_available": bool(rep.json_artifact_id),
        "pdf_url": f"/api/reports/{rep.id}/pdf" if rep.pdf_artifact_id else None,
        "json_url": f"/api/reports/{rep.id}/json" if rep.json_artifact_id else None,
        "created_at": rep.created_at,
        "structured_report": json.loads(rep.structured_report_json),
    }


@router.get("/reports/{report_id}/pdf")
def download_report_pdf(report_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rep = db.get(ReportRecord, report_id)
    if rep is None or not rep.pdf_artifact_id:
        raise HTTPException(status_code=404, detail="PDF report not available.")
    art = ArtifactRepository.get_by_id(db, rep.pdf_artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail="PDF artifact record missing.")
    path = Path(art.storage_path)
    if not path.exists() or not is_path_within(path, settings.storage_path):
        raise HTTPException(status_code=404, detail="PDF file not found.")
    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=f"Shinigami_Report_{rep.analysis_id}.pdf",
    )


@router.get("/reports/{report_id}/json")
def download_report_json(report_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    rep = db.get(ReportRecord, report_id)
    if rep is None or not rep.json_artifact_id:
        raise HTTPException(status_code=404, detail="JSON report not available.")
    art = ArtifactRepository.get_by_id(db, rep.json_artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail="JSON artifact record missing.")
    path = Path(art.storage_path)
    if not path.exists() or not is_path_within(path, settings.storage_path):
        raise HTTPException(status_code=404, detail="JSON file not found.")
    return FileResponse(
        path=str(path),
        media_type="application/json",
        filename=f"Shinigami_Report_{rep.analysis_id}.json",
    )


@router.post("/analyses/{analysis_id}/report")
def regenerate_report(analysis_id: str, db: Session = Depends(get_db)):
    analysis = db.get(AnalysisRecord, analysis_id)
    if analysis is None or not analysis.result_json:
        raise HTTPException(status_code=404, detail="Completed analysis results not found.")
    img = db.get(ImageRecord, analysis.image_id)
    if img is None:
        raise HTTPException(status_code=404, detail="Associated image not found.")
    full_resp = FullAnalysisResponse.model_validate_json(analysis.result_json)
    summary = generate_investigation_reports(full_resp, img, db)
    full_resp.report = {
        "report_id": summary["report_id"],
        "pdf_available": summary["pdf_available"],
        "json_available": summary["json_available"],
        "pdf_url": summary["pdf_url"],
        "json_url": summary["json_url"],
    }  # type: ignore[assignment]
    analysis.result_json = full_resp.model_dump_json()
    db.commit()
    return summary


@router.get("/artifacts/{artifact_id}")
def get_artifact(artifact_id: str, db: Session = Depends(get_db)):
    settings = get_settings()
    art: ArtifactRecord | None = ArtifactRepository.get_by_id(db, artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail="Artifact not found.")
    path = Path(art.storage_path)
    if not path.exists() or not is_path_within(path, settings.storage_path):
        raise HTTPException(status_code=404, detail="Artifact file unavailable.")
    return FileResponse(path=str(path), media_type=art.mime_type, filename=path.name)
