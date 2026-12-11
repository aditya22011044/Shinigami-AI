from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from typing import Any

from app.agents.state import InvestigationState
from app.config import get_settings
from app.database.connection import SessionLocal
from app.database.entities import ImageRecord, MetadataResultRecord
from app.services.event_manager import get_event_manager
from app.services.metadata_extractor import extract_all_metadata
from app.utils.security import new_id


def metadata_agent_node(state: InvestigationState) -> dict[str, Any]:
    analysis_id = state["analysis_id"]
    image_id = state["image_id"]
    events = get_event_manager()
    settings = get_settings()

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.started",
        agent_id="metadata_agent",
        status="running",
        message="Extracting EXIF/IPTC/XMP metadata and verifying C2PA Content Credentials...",
    )

    with SessionLocal() as db:
        image = db.get(ImageRecord, image_id)
        if image is None:
            dur = int((time.perf_counter() - t0) * 1000)
            rec = {
                "agent_id": "metadata_agent",
                "agent_name": "Metadata Agent",
                "status": "failed",
                "started_at": started.isoformat(),
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "duration_ms": dur,
                "task": "Extract metadata and verify C2PA provenance",
                "responsibilities": [
                    "Extract EXIF, IPTC, and XMP tags",
                    "Verify C2PA Content Credentials",
                    "Compute file integrity summary",
                ],
                "input_summary": f"image_id={image_id}",
                "tools_executed": ["PillowEXIF", "ExifTool", "C2PAVerifier"],
                "output_summary": "Image not found.",
                "evidence_ids": [],
                "warnings": [],
                "error": "Image record missing.",
            }
            events.emit(
                analysis_id=analysis_id,
                event_type="agent.failed",
                agent_id="metadata_agent",
                status="failed",
                message="Metadata Agent failed: image not found.",
                duration_ms=dur,
            )
            return {
                "metadata_result": None,
                "provenance_result": None,
                "errors": ["Metadata Agent: Image record not found."],
                "agent_execution_records": {"metadata_agent": rec},
            }

        meta = extract_all_metadata(image, settings=settings)
        db.add(
            MetadataResultRecord(
                id=new_id("meta"),
                image_id=image.id,
                analysis_id=analysis_id,
                exif_json=json.dumps(meta.exif),
                iptc_json=json.dumps(meta.iptc),
                xmp_json=json.dumps(meta.xmp),
                provenance_json=meta.provenance.model_dump_json(),
                extraction_status=meta.extraction_status,
            )
        )
        db.commit()

    dur = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)
    meta_dict = meta.model_dump(mode="json")
    prov_dict = meta.provenance.model_dump(mode="json")

    out_summary = (
        f"EXIF={len(meta.exif)} tags, IPTC={len(meta.iptc)}, XMP={len(meta.xmp)}; "
        f"C2PA status={meta.provenance.manifest_status}."
    )
    events.emit(
        analysis_id=analysis_id,
        event_type="agent.completed",
        agent_id="metadata_agent",
        status="completed",
        message=out_summary,
        duration_ms=dur,
        output_summary=out_summary,
    )

    tools = ["PillowMetadataParser", "FileHashService", "C2PAVerifier"]
    if meta.exiftool_used:
        tools.append("ExifTool")

    rec = {
        "agent_id": "metadata_agent",
        "agent_name": "Metadata Agent",
        "status": "completed",
        "started_at": started.isoformat(),
        "completed_at": completed.isoformat(),
        "duration_ms": dur,
        "task": "Extract EXIF/IPTC/XMP headers and validate C2PA provenance",
        "responsibilities": [
            "Extract file dimensions and SHA-256 digest",
            "Parse EXIF, IPTC, and XMP claims safely",
            "Run C2PA manifest and signature verification",
        ],
        "input_summary": f"image_id={image_id}",
        "tools_executed": tools,
        "output_summary": out_summary,
        "evidence_ids": [],
        "warnings": list(meta.warnings),
        "error": None,
    }

    return {
        "metadata_result": meta_dict,
        "provenance_result": prov_dict,
        "warnings": list(meta.warnings),
        "agent_execution_records": {"metadata_agent": rec},
    }
