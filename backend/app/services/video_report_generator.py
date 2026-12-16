from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import VideoArtifactRecord, VideoAssetRecord, VideoReportRecord
from app.schemas.video import VideoFullInvestigationResponse
from app.utils.security import compute_sha256_file, new_id


def _safe_p(text: Any, style: ParagraphStyle) -> Paragraph:
    s = str(text if text is not None else "N/A")
    s = (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("→", "-&gt;")
        .replace("≤", "&lt;=")
        .replace("≥", "&gt;=")
    )
    return Paragraph(s, style)


def _scaled_rl_image(path: Path, max_w: float, max_h: float) -> Optional[RLImage]:
    if not path or not path.exists():
        return None
    try:
        from PIL import Image as PILImage

        with PILImage.open(path) as im:
            w, h = im.size
        if w <= 0 or h <= 0:
            return None
        ratio = min(max_w / w, max_h / h)
        return RLImage(str(path), width=w * ratio, height=h * ratio)
    except Exception:
        return None


def _draw_header_footer(canvas, doc, report_id: str, investigation_id: str) -> None:
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.5)
    canvas.line(1.8 * cm, h - 1.4 * cm, w - 1.8 * cm, h - 1.4 * cm)
    canvas.setFont("Helvetica-Bold", 8.5)
    canvas.setFillColor(colors.HexColor("#2E1065"))
    canvas.drawString(1.8 * cm, h - 1.2 * cm, "Shinigami — Video Deepfake Forensic Investigation Report")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawRightString(w - 1.8 * cm, h - 1.2 * cm, f"Report {report_id} | {investigation_id}")

    canvas.line(1.8 * cm, 1.3 * cm, w - 1.8 * cm, 1.3 * cm)
    canvas.drawString(1.8 * cm, 0.9 * cm, "AI-Assisted Video Investigation — Probabilistic & Heuristic Findings Only")
    canvas.drawRightString(w - 1.8 * cm, 0.9 * cm, f"Page {doc.page}")
    canvas.restoreState()


def generate_video_investigation_reports(
    investigation: VideoFullInvestigationResponse,
    asset: VideoAssetRecord,
    db: Session,
    settings: Optional[Settings] = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    report_id = new_id("vrep")
    now = datetime.now(timezone.utc)

    json_path = settings.reports_dir / f"{investigation.investigation_id}_{report_id}.json"
    report_dict = investigation.model_dump(mode="json")
    report_dict["report_metadata"] = {
        "report_id": report_id,
        "media_type": "video",
        "generated_at": now.isoformat(),
        "disclaimer": (
            "Shinigami provides AI-assisted video forensic indicators. Outputs do not constitute "
            "definitive proof of real-world authenticity or provenance."
        ),
    }
    json_path.write_text(json.dumps(report_dict, indent=2), encoding="utf-8")

    json_art_id = new_id("vart")
    db.add(
        VideoArtifactRecord(
            id=json_art_id,
            investigation_id=investigation.investigation_id,
            video_id=asset.id,
            artifact_type="report_json",
            storage_path=str(json_path),
            mime_type="application/json",
            size_bytes=json_path.stat().st_size,
            sha256=compute_sha256_file(json_path),
        )
    )

    pdf_path = settings.reports_dir / f"{investigation.investigation_id}_{report_id}.pdf"
    _build_pdf(pdf_path, report_id, investigation, asset, settings)

    pdf_art_id = new_id("vart")
    db.add(
        VideoArtifactRecord(
            id=pdf_art_id,
            investigation_id=investigation.investigation_id,
            video_id=asset.id,
            artifact_type="report_pdf",
            storage_path=str(pdf_path),
            mime_type="application/pdf",
            size_bytes=pdf_path.stat().st_size,
            sha256=compute_sha256_file(pdf_path),
        )
    )

    db.add(
        VideoReportRecord(
            id=report_id,
            investigation_id=investigation.investigation_id,
            structured_report_json=json.dumps(report_dict),
            pdf_artifact_id=pdf_art_id,
            json_artifact_id=json_art_id,
        )
    )
    db.commit()

    return {
        "report_id": report_id,
        "pdf_available": True,
        "json_available": True,
        "pdf_url": f"/api/video/reports/{report_id}/pdf",
        "json_url": f"/api/video/reports/{report_id}/json",
        "pdf_artifact_id": pdf_art_id,
        "json_artifact_id": json_art_id,
    }


def _build_pdf(
    pdf_path: Path,
    report_id: str,
    res: VideoFullInvestigationResponse,
    asset: VideoAssetRecord,
    settings: Settings,
) -> None:
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=1.9 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=17,
        textColor=colors.HexColor("#2E1065"), spaceAfter=6, alignment=0,
    )
    h2_style = ParagraphStyle(
        "VH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12,
        textColor=colors.HexColor("#6D28D9"), spaceBefore=12, spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "VBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.2,
        leading=13, textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "VSmall", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.2,
        leading=11, textColor=colors.HexColor("#475569"),
    )

    story: list[Any] = []
    story.append(Paragraph("Shinigami — Video Deepfake Forensic Investigation Report", title_style))
    story.append(
        Paragraph(
            f"Report ID: <b>{report_id}</b> | Investigation ID: <b>{res.investigation_id}</b> | "
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"Status: <b>{res.status.upper()}</b>",
            small_style,
        )
    )
    story.append(Spacer(1, 10))

    def styled_table(rows: list[list[Any]], col_widths=None) -> Table:
        t = Table(rows, colWidths=col_widths)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F5F3FF")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2E1065")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return t

    assess = res.assessment
    det = res.detection

    story.append(Paragraph("1. Executive Summary", h2_style))
    story.append(
        styled_table(
            [
                ["Field", "Investigation Output"],
                ["Final Assessment", _safe_p(assess.display_label if assess else "Inconclusive", body_style)],
                ["Human Review Recommended", _safe_p("Yes" if (assess and assess.requires_review) else "No", body_style)],
                ["Classifier Prediction", _safe_p(det.predicted_class if (det and det.predicted_class) else "Unavailable", body_style)],
                ["Model", _safe_p(f"{det.model_name} ({det.model_version})" if det else "N/A", body_style)],
                ["Rationale", _safe_p(assess.rationale if assess else "N/A", body_style)],
            ],
            col_widths=[4.8 * cm, 12.6 * cm],
        )
    )

    story.append(Paragraph("2. Video Information", h2_style))
    story.append(
        styled_table(
            [
                ["Property", "Value"],
                ["Filename", _safe_p(asset.original_filename, body_style)],
                ["Format / MIME", _safe_p(f"{asset.file_format} ({asset.mime_type})", body_style)],
                ["Dimensions", _safe_p(f"{asset.width} x {asset.height} px", body_style)],
                ["Duration / FPS", _safe_p(f"{asset.duration}s @ {asset.fps} fps", body_style)],
                ["Frame Count", _safe_p(asset.frame_count, body_style)],
                ["File Size", _safe_p(f"{asset.file_size:,} bytes", body_style)],
                ["SHA-256", _safe_p(asset.sha256, small_style)],
            ],
            col_widths=[4.8 * cm, 12.6 * cm],
        )
    )
    thumb_path = (
        settings.video_thumbnails_dir / asset.thumbnail_filename if asset.thumbnail_filename else None
    )
    if thumb_path:
        thumb = _scaled_rl_image(thumb_path, 6.0 * cm, 4.5 * cm)
        if thumb:
            story.append(Spacer(1, 6))
            story.append(thumb)

    story.append(Paragraph("3. Detection Results", h2_style))
    if det and det.status == "completed" and det.class_probabilities:
        rows = [["Class", "Aggregated Probability"]]
        for k, v in det.class_probabilities.items():
            rows.append([_safe_p(k, small_style), f"{v:.2%}"])
        story.append(styled_table(rows, col_widths=[7.0 * cm, 10.4 * cm]))
        story.append(
            styled_table(
                [
                    ["Metric", "Value"],
                    ["Analyzed Clips", _safe_p(f"{det.analyzed_clips} clip(s) over {det.sampled_frames} frame(s)", small_style)],
                    ["Top Score / Margin", _safe_p(f"{det.top_class_score} / {det.class_margin}", small_style)],
                    ["Min Score / Min Margin", _safe_p(f"{det.thresholds.get('min_class_score')} / {det.thresholds.get('min_class_margin')}", small_style)],
                    ["Valid Coverage", _safe_p(f"{det.valid_coverage:.0%}", small_style)],
                    ["Inference", _safe_p(f"{det.inference_duration_ms} ms on {det.inference_device}", small_style)],
                ],
                col_widths=[5.5 * cm, 11.9 * cm],
            )
        )
    else:
        story.append(
            Paragraph(
                f"Detection unavailable ({det.status if det else 'not run'}): "
                f"{det.error if det and det.error else 'no trained checkpoint configured.'}",
                body_style,
            )
        )

    story.append(Paragraph("4. Temporal Prediction Timeline", h2_style))
    timeline = res.timeline
    if timeline and timeline.available and timeline.points:
        rows = [["Clip", "Start (s)", "End (s)", "Probabilities"]]
        for p in timeline.points[:20]:
            prob_str = ", ".join(f"{k}={v:.2f}" for k, v in p.probabilities.items())
            rows.append([str(p.clip_index), f"{p.timestamp:.2f}", f"{p.end_timestamp:.2f}", _safe_p(prob_str, small_style)])
        story.append(styled_table(rows, col_widths=[1.6 * cm, 2.4 * cm, 2.4 * cm, 11.0 * cm]))
    else:
        story.append(Paragraph("No temporal timeline available.", body_style))

    story.append(Paragraph("5. Explainability (Grad-CAM)", h2_style))
    exp = res.explainability
    if exp and exp.status == "completed":
        story.append(
            Paragraph(
                f"Method: {exp.method} | Target Layer: {exp.target_layer} | Frames: {exp.available_frames}",
                body_style,
            )
        )
        story.append(_safe_p(f"<i>{exp.warning_banner}</i>", small_style))
        imgs = []
        for fr in (exp.frames or [])[:3]:
            if fr.overlay_url:
                name = fr.overlay_url.rsplit("/", 1)[-1]
                ov = _scaled_rl_image(settings.video_overlays_dir / name, 5.2 * cm, 4.0 * cm)
                if ov:
                    imgs.append(ov)
        if imgs:
            story.append(Spacer(1, 4))
            story.append(Table([imgs]))
    else:
        story.append(Paragraph(f"Explainability status: {exp.status if exp else 'skipped'}.", body_style))

    story.append(Paragraph("6. Metadata Summary", h2_style))
    meta = res.metadata
    if meta:
        story.append(
            styled_table(
                [
                    ["Property", "Value"],
                    ["Video Codec", _safe_p(meta.video_codec or "unknown", small_style)],
                    ["Frame Rate", _safe_p(meta.frame_rate, small_style)],
                    ["Frame Count", _safe_p(meta.frame_count, small_style)],
                    ["Bitrate", _safe_p(meta.bitrate, small_style)],
                    ["Extraction Method", _safe_p(meta.extraction_method, small_style)],
                ],
                col_widths=[5.0 * cm, 12.4 * cm],
            )
        )
    else:
        story.append(Paragraph("No container metadata available.", body_style))

    story.append(Paragraph("7. Forensic Measurements", h2_style))
    foren = res.forensics
    if foren:
        rows = [["Section", "Status", "Summary"]]
        for section_name in [
            "temporal_consistency",
            "optical_flow",
            "facial_consistency",
            "frequency_domain",
            "compression",
            "quality",
        ]:
            sec = getattr(foren, section_name, None)
            if sec:
                rows.append([_safe_p(section_name, small_style), _safe_p(sec.status, small_style), _safe_p(sec.summary, small_style)])
        story.append(styled_table(rows, col_widths=[4.0 * cm, 2.6 * cm, 10.8 * cm]))
    else:
        story.append(Paragraph("No forensic measurements available.", body_style))

    story.append(Paragraph("8. Agentic AI Workflow Execution", h2_style))
    rows = [["Agent", "Status", "Duration (ms)", "Output Summary"]]
    for ag in res.agent_executions:
        rows.append(
            [
                _safe_p(ag.agent_name, small_style),
                _safe_p(ag.status, small_style),
                _safe_p(ag.duration_ms if ag.duration_ms is not None else "N/A", small_style),
                _safe_p(ag.output_summary or ag.error or "", small_style),
            ]
        )
    story.append(styled_table(rows, col_widths=[3.6 * cm, 2.3 * cm, 2.5 * cm, 9.0 * cm]))

    story.append(Paragraph("9. Structured Evidence Items", h2_style))
    rows = [["ID", "Source", "Status", "Observation"]]
    for ev in res.evidence_items[:24]:
        rows.append(
            [
                _safe_p(ev.evidence_id, small_style),
                _safe_p(ev.source_agent, small_style),
                _safe_p(ev.verification_status, small_style),
                _safe_p(ev.observation, small_style),
            ]
        )
    story.append(styled_table(rows, col_widths=[1.8 * cm, 3.0 * cm, 3.2 * cm, 9.4 * cm]))

    story.append(Paragraph("10. Investigation Narrative", h2_style))
    expl = res.explanation
    if expl:
        story.append(
            Paragraph(
                f"Generation Method: <b>{expl.generation_method}</b> ({expl.provider or 'N/A'})",
                small_style,
            )
        )
        story.append(_safe_p(expl.executive_summary, body_style))
        for key, val in (expl.sections or {}).items():
            if val:
                story.append(Spacer(1, 3))
                story.append(_safe_p(f"<b>{key.replace('_', ' ').title()}:</b> {val}", body_style))

    story.append(Paragraph("11. Limitations and Final Disclaimer", h2_style))
    for lim in (assess.limitations if assess else []):
        story.append(_safe_p(f"• {lim}", body_style))
    story.append(
        Paragraph(
            "This report presents an AI-assisted video forensic investigation and is not definitive proof of "
            "content authenticity, manipulation, or provenance.",
            small_style,
        )
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_header_footer(c, d, report_id, res.investigation_id),
        onLaterPages=lambda c, d: _draw_header_footer(c, d, report_id, res.investigation_id),
    )
