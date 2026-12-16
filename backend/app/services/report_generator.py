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
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.entities import ArtifactRecord, EnhancementRecord, ImageRecord, ReportRecord
from app.schemas.analysis import FullAnalysisResponse
from app.services.image_storage import get_image_file_path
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


def _draw_header_footer(canvas, doc, report_id: str, analysis_id: str) -> None:
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.5)
    canvas.line(1.8 * cm, h - 1.4 * cm, w - 1.8 * cm, h - 1.4 * cm)
    canvas.setFont("Helvetica-Bold", 8.5)
    canvas.setFillColor(colors.HexColor("#0F172A"))
    canvas.drawString(1.8 * cm, h - 1.2 * cm, "Shinigami — Image Forensic Investigation Report")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawRightString(w - 1.8 * cm, h - 1.2 * cm, f"Report {report_id} | {analysis_id}")

    canvas.line(1.8 * cm, 1.3 * cm, w - 1.8 * cm, 1.3 * cm)
    canvas.drawString(1.8 * cm, 0.9 * cm, "AI-Assisted Investigation Report — Probabilistic & Heuristic Findings Only")
    canvas.drawRightString(w - 1.8 * cm, 0.9 * cm, f"Page {doc.page}")
    canvas.restoreState()


def generate_investigation_reports(
    analysis_response: FullAnalysisResponse,
    image: ImageRecord,
    db: Session,
    settings: Optional[Settings] = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    report_id = new_id("rep")
    now = datetime.now(timezone.utc)

    # 1. Save JSON Report
    json_path = settings.reports_dir / f"{analysis_response.analysis_id}_{report_id}.json"
    report_dict = analysis_response.model_dump(mode="json")
    report_dict["report_metadata"] = {
        "report_id": report_id,
        "generated_at": now.isoformat(),
        "is_demo": analysis_response.is_demo,
        "disclaimer": (
            "Shinigami provides AI-assisted forensic indicators. Outputs do not constitute "
            "definitive proof of real-world authenticity or provenance."
        ),
    }
    json_path.write_text(json.dumps(report_dict, indent=2), encoding="utf-8")

    json_art_id = new_id("art")
    db.add(
        ArtifactRecord(
            id=json_art_id,
            analysis_id=analysis_response.analysis_id,
            image_id=image.id,
            artifact_type="report_json",
            storage_path=str(json_path),
            mime_type="application/json",
            size_bytes=json_path.stat().st_size,
            sha256=compute_sha256_file(json_path),
        )
    )

    # 2. Generate PDF Report
    pdf_path = settings.reports_dir / f"{analysis_response.analysis_id}_{report_id}.pdf"
    _build_pdf(pdf_path, report_id, analysis_response, image, db, settings)

    pdf_art_id = new_id("art")
    db.add(
        ArtifactRecord(
            id=pdf_art_id,
            analysis_id=analysis_response.analysis_id,
            image_id=image.id,
            artifact_type="report_pdf",
            storage_path=str(pdf_path),
            mime_type="application/pdf",
            size_bytes=pdf_path.stat().st_size,
            sha256=compute_sha256_file(pdf_path),
        )
    )

    rep_rec = ReportRecord(
        id=report_id,
        analysis_id=analysis_response.analysis_id,
        structured_report_json=json.dumps(report_dict),
        pdf_artifact_id=pdf_art_id,
        json_artifact_id=json_art_id,
    )
    db.add(rep_rec)
    db.commit()

    return {
        "report_id": report_id,
        "pdf_available": True,
        "json_available": True,
        "pdf_url": f"/api/reports/{report_id}/pdf",
        "json_url": f"/api/reports/{report_id}/json",
        "pdf_artifact_id": pdf_art_id,
        "json_artifact_id": json_art_id,
    }


def _build_pdf(
    pdf_path: Path,
    report_id: str,
    res: FullAnalysisResponse,
    image: ImageRecord,
    db: Session,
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
        "AIGTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
        alignment=0,
    )
    h2_style = ParagraphStyle(
        "AIGH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=colors.HexColor("#0369A1"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "AIGBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "AIGSmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )

    story: list[Any] = []

    if res.is_demo:
        story.append(
            Paragraph(
                "<b>DEMONSTRATION MODE WATERMARK — ILLUSTRATIVE FIXTURE DATA ONLY</b>",
                ParagraphStyle("DemoWarn", parent=body_style, textColor=colors.HexColor("#B91C1C")),
            )
        )
        story.append(Spacer(1, 6))

    story.append(Paragraph("Shinigami — Image Forensic Investigation Report", title_style))
    story.append(
        Paragraph(
            f"Report ID: <b>{report_id}</b> | Investigation ID: <b>{res.analysis_id}</b> | "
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
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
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

    # Section 1 — Executive Summary
    story.append(Paragraph("1. Executive Summary", h2_style))
    assess = res.assessment
    det = res.detection
    story.append(
        styled_table(
            [
                ["Field", "Investigation Output"],
                ["Final Assessment", _safe_p(assess.display_label if assess else "Inconclusive", body_style)],
                ["Human Review Recommended", _safe_p("Yes" if (assess and assess.requires_review) else "No", body_style)],
                ["Classifier Prediction", _safe_p(det.prediction if (det and det.prediction) else "Unavailable", body_style)],
                ["Model", _safe_p(f"{det.model_name} ({det.model_version})" if det else "N/A", body_style)],
                ["Rationale", _safe_p(assess.rationale if assess else "N/A", body_style)],
            ],
            col_widths=[4.8 * cm, 12.6 * cm],
        )
    )

    # Section 2 — Image Information
    story.append(Paragraph("2. Image Information", h2_style))
    orig_path = get_image_file_path(image, settings)
    preview = _scaled_rl_image(orig_path, 5.5 * cm, 4.2 * cm)
    info_rows = [
        ["Property", "Value"],
        ["Filename", _safe_p(image.original_filename, body_style)],
        ["Format / MIME", _safe_p(f"{image.file_format} ({image.mime_type})", body_style)],
        ["Dimensions", _safe_p(f"{image.width} x {image.height} px", body_style)],
        ["File Size", _safe_p(f"{image.size_bytes:,} bytes", body_style)],
        ["SHA-256", _safe_p(image.sha256, small_style)],
        ["Variant / Parent", _safe_p(f"{image.variant_type} (parent: {image.parent_image_id or 'none'})", body_style)],
    ]
    story.append(styled_table(info_rows, col_widths=[4.8 * cm, 12.6 * cm]))
    if preview:
        story.append(Spacer(1, 6))
        story.append(preview)

    # Section 3 — Detection Results
    story.append(Paragraph("3. Detection Results", h2_style))
    if det and det.status == "completed" and det.ai_probability is not None:
        story.append(
            styled_table(
                [
                    ["Metric", "Value"],
                    ["Authentic Probability", f"{det.authentic_probability:.2%}"],
                    ["AI-Generated Probability", f"{det.ai_probability:.2%}"],
                    ["Architecture / Version", f"{det.architecture} ({det.model_version})"],
                    ["Calibration Status", det.calibration_status],
                    ["Decision Thresholds", f"Authentic <= {det.thresholds.get('authentic')} | AI >= {det.thresholds.get('ai_generated')}"],
                    ["Inference Duration / Device", f"{det.inference_duration_ms} ms on {det.device}"],
                ],
                col_widths=[5.5 * cm, 11.9 * cm],
            )
        )
    else:
        story.append(
            Paragraph(
                f"Detection unavailable ({det.status if det else 'not run'}): {det.error if det and det.error else 'No trained checkpoint configured.'}",
                body_style,
            )
        )

    # Section 4 — Explainability
    story.append(Paragraph("4. Explainability (Grad-CAM)", h2_style))
    exp = res.explainability
    if exp and exp.status == "completed":
        story.append(
            Paragraph(
                f"Method: {exp.method} | Target Class: {exp.target_class} | Target Layer: {exp.target_layer} | "
                f"Duration: {exp.generation_duration_ms} ms",
                body_style,
            )
        )
        story.append(
            Paragraph(
                "<i>Limitation: The heatmap highlights regions influencing the model logit and does not independently prove pixel-level forgery.</i>",
                small_style,
            )
        )
        hm_art = db.get(ArtifactRecord, exp.heatmap_artifact_id) if exp.heatmap_artifact_id else None
        ov_art = db.get(ArtifactRecord, exp.overlay_artifact_id) if exp.overlay_artifact_id else None
        img_cells = []
        if orig_path.exists():
            im1 = _scaled_rl_image(orig_path, 5.2 * cm, 4.0 * cm)
            if im1:
                img_cells.append(im1)
        if hm_art:
            im2 = _scaled_rl_image(Path(hm_art.storage_path), 5.2 * cm, 4.0 * cm)
            if im2:
                img_cells.append(im2)
        if ov_art:
            im3 = _scaled_rl_image(Path(ov_art.storage_path), 5.2 * cm, 4.0 * cm)
            if im3:
                img_cells.append(im3)
        if img_cells:
            story.append(Spacer(1, 4))
            story.append(Table([img_cells]))
    else:
        story.append(Paragraph(f"Explainability status: {exp.status if exp else 'skipped'}.", body_style))

    # Section 5 — Metadata
    story.append(Paragraph("5. Metadata Summary", h2_style))
    meta = res.metadata or {}
    exif = meta.get("exif") or {}
    if exif:
        top_exif = [["EXIF Field", "Extracted Value"]] + [
            [_safe_p(k, small_style), _safe_p(v, small_style)] for k, v in list(exif.items())[:12]
        ]
        story.append(styled_table(top_exif, col_widths=[5.0 * cm, 12.4 * cm]))
    else:
        story.append(
            Paragraph(
                "No usable EXIF, IPTC, or XMP metadata found. Embedded metadata absence does not establish AI generation.",
                body_style,
            )
        )

    # Section 6 — Provenance
    story.append(Paragraph("6. Digital Provenance (C2PA)", h2_style))
    prov = res.provenance or {}
    story.append(
        styled_table(
            [
                ["Provenance Field", "Status"],
                ["Manifest Status", _safe_p(prov.get("manifest_status", "unavailable"), body_style)],
                ["Signature Status", _safe_p(prov.get("signature_status", "unavailable"), body_style)],
                ["Asset Binding", _safe_p(prov.get("asset_binding_status", "unavailable"), body_style)],
                ["Trust Evaluation", _safe_p(prov.get("trust_status", "unavailable"), body_style)],
                ["Verifier", _safe_p(prov.get("verifier_version") or "Not installed", body_style)],
            ],
            col_widths=[5.0 * cm, 12.4 * cm],
        )
    )

    # Section 7 — Forensic Analysis
    story.append(Paragraph("7. Forensic Measurements", h2_style))
    foren = res.forensics or {}
    f_stats = foren.get("frequency_statistics") or {}
    i_stats = foren.get("image_statistics") or {}
    comp = foren.get("compression_analysis") or {}
    story.append(
        styled_table(
            [
                ["Measurement", "Value"],
                ["FFT Low / Mid / High Energy", f"{f_stats.get('low_frequency_energy_ratio', 'N/A')} / {f_stats.get('mid_frequency_energy_ratio', 'N/A')} / {f_stats.get('high_frequency_energy_ratio', 'N/A')}"],
                ["8x8 Block Boundary Ratio", str(comp.get("block_boundary_ratio", "N/A"))],
                ["Mean Intensity / Entropy", f"{i_stats.get('mean_intensity', 'N/A')} / {i_stats.get('shannon_entropy', 'N/A')}"],
                ["Laplacian Variance / Edge Density", f"{i_stats.get('laplacian_variance', 'N/A')} / {i_stats.get('edge_density', 'N/A')}"],
            ],
            col_widths=[5.8 * cm, 11.6 * cm],
        )
    )
    fft_id = (foren.get("artifacts") or {}).get("fft_artifact_id")
    if fft_id:
        fft_art = db.get(ArtifactRecord, fft_id)
        if fft_art:
            fft_im = _scaled_rl_image(Path(fft_art.storage_path), 5.5 * cm, 4.2 * cm)
            if fft_im:
                story.append(Spacer(1, 4))
                story.append(fft_im)

    # Section 8 — Agentic AI Investigation
    story.append(Paragraph("8. Agentic AI Workflow Execution", h2_style))
    agent_rows = [["Agent", "Status", "Duration (ms)", "Output Summary"]]
    for ag in res.agent_executions:
        agent_rows.append(
            [
                _safe_p(ag.agent_name, small_style),
                _safe_p(ag.status, small_style),
                _safe_p(ag.duration_ms if ag.duration_ms is not None else "N/A", small_style),
                _safe_p(ag.output_summary or ag.error or "", small_style),
            ]
        )
    story.append(styled_table(agent_rows, col_widths=[3.6 * cm, 2.3 * cm, 2.5 * cm, 9.0 * cm]))

    # Section 9 — Evidence Analysis
    story.append(Paragraph("9. Structured Evidence Items", h2_style))
    ev_rows = [["ID", "Source", "Status", "Observation"]]
    for ev in res.evidence_items[:20]:
        ev_rows.append(
            [
                _safe_p(ev.evidence_id, small_style),
                _safe_p(ev.source_agent, small_style),
                _safe_p(ev.verification_status, small_style),
                _safe_p(ev.observation, small_style),
            ]
        )
    story.append(styled_table(ev_rows, col_widths=[1.8 * cm, 3.0 * cm, 3.2 * cm, 9.4 * cm]))

    # Section 10 — LLM Explanation
    story.append(Paragraph("10. Investigation Narrative & Explanation", h2_style))
    expl = res.explanation
    if expl:
        story.append(
            Paragraph(
                f"Generation Method: <b>{expl.generation_method}</b> ({expl.provider or 'N/A'})",
                small_style,
            )
        )
        story.append(_safe_p(expl.executive_summary, body_style))
        if expl.detailed_sections:
            story.append(Spacer(1, 4))
            story.append(_safe_p(expl.detailed_sections.final_interpretation, body_style))

    # Section 11 — Enhancement History
    story.append(Paragraph("11. Enhancement History", h2_style))
    enhs = list(
        db.scalars(
            select(EnhancementRecord).where(
                (EnhancementRecord.enhanced_image_id == image.id)
                | (EnhancementRecord.original_image_id == image.id)
            )
        ).all()
    )
    if enhs:
        for e in enhs[:5]:
            story.append(
                _safe_p(
                    f"Enhancement {e.id}: orig={e.original_image_id} -> enhanced={e.enhanced_image_id} | params={e.parameters_json}",
                    small_style,
                )
            )
    else:
        story.append(Paragraph("No enhancement derivatives recorded for this image.", body_style))

    # Section 12 — Limitations & Disclaimer
    story.append(Paragraph("12. Limitations and Final Disclaimer", h2_style))
    for lim in (assess.limitations if assess else []):
        story.append(_safe_p(f"• {lim}", body_style))
    story.append(
        Paragraph(
            "This report presents an AI-assisted digital forensic investigation and is not definitive proof of image authenticity or provenance.",
            small_style,
        )
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_header_footer(c, d, report_id, res.analysis_id),
        onLaterPages=lambda c, d: _draw_header_footer(c, d, report_id, res.analysis_id),
    )
