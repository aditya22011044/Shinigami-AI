from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.schemas.analysis import (
    DetectionResultSchema,
    EvidenceItemSchema,
    ExplainabilityResultSchema,
)


def build_evidence_items(
    image_info: dict[str, Any],
    detection: Optional[DetectionResultSchema],
    explainability: Optional[ExplainabilityResultSchema],
    metadata: Optional[dict[str, Any]],
    provenance: Optional[dict[str, Any]],
    forensics: Optional[dict[str, Any]],
) -> list[EvidenceItemSchema]:
    now = datetime.now(timezone.utc)
    items: list[EvidenceItemSchema] = []
    counter = 1

    def next_id() -> str:
        nonlocal counter
        eid = f"EV-{counter:03d}"
        counter += 1
        return eid

    # 1. File integrity information
    items.append(
        EvidenceItemSchema(
            evidence_id=next_id(),
            source_agent="Metadata Agent",
            evidence_type="file_information",
            observation=(
                f"Uploaded {image_info.get('variant_type', 'original')} image "
                f"{image_info.get('filename', 'unknown')} ({image_info.get('format', 'unknown')}, "
                f"{image_info.get('width', '?')}x{image_info.get('height', '?')})."
            ),
            measured_value=f"sha256:{str(image_info.get('sha256', ''))[:16]}...",
            verification_status="verified_file_hash",
            interpretation="Original bytes preserved immutably with cryptographic SHA-256 digest.",
            limitations="File hashes verify byte integrity after upload, not prior editing history.",
            timestamp=now,
        )
    )

    if image_info.get("variant_type") == "enhanced":
        items.append(
            EvidenceItemSchema(
                evidence_id=next_id(),
                source_agent="Metadata Agent",
                evidence_type="system_warning",
                observation="Analyzed image is an enhanced derivative rather than the original upload.",
                measured_value=image_info.get("parent_image_id"),
                verification_status="recorded",
                interpretation="Sharpening, denoising, or contrast changes can alter high-frequency features used by detectors.",
                limitations="Enhancement results must be compared alongside original-image findings.",
                timestamp=now,
            )
        )

    # 2. Detection findings
    if detection is not None:
        if detection.status == "completed" and detection.ai_probability is not None:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Detection Agent",
                    evidence_type="model_prediction",
                    observation=(
                        f"{detection.model_name} ({detection.model_version}) estimated "
                        f"AI-generated probability {detection.ai_probability:.1%} and "
                        f"authentic probability {detection.authentic_probability:.1%}."
                    ),
                    measured_value=(
                        f"ai={detection.ai_probability:.4f}, authentic={detection.authentic_probability:.4f}, "
                        f"prediction={detection.prediction}"
                    ),
                    verification_status=detection.calibration_status,
                    interpretation=(
                        f"Mapped to '{detection.prediction}' using thresholds "
                        f"<= {detection.thresholds.get('authentic')} (authentic) and "
                        f">= {detection.thresholds.get('ai_generated')} (AI-generated)."
                    ),
                    limitations=(
                        "Classifier probabilities reflect patterns learned on training datasets and are not definitive proof."
                    ),
                    timestamp=now,
                )
            )
        else:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Detection Agent",
                    evidence_type="missing_evidence",
                    observation=f"Model detection unavailable ({detection.status}): {detection.error or 'checkpoint not configured'}.",
                    measured_value=detection.status,
                    verification_status="unavailable",
                    interpretation="No classifier probability could be produced; assessment defaults to inconclusive.",
                    limitations="Trained checkpoint required for deep learning classification.",
                    timestamp=now,
                )
            )

    # 3. Explainability findings
    if explainability is not None:
        if explainability.status == "completed":
            regions_str = "; ".join(explainability.influential_regions) if explainability.influential_regions else "N/A"
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Explainability Agent",
                    evidence_type="explainability",
                    observation=(
                        f"Grad-CAM ({explainability.target_layer}) generated for target class "
                        f"'{explainability.target_class}'. Top activation concentration: {regions_str}."
                    ),
                    measured_value=f"duration={explainability.generation_duration_ms}ms",
                    verification_status="computed",
                    interpretation="Highlights spatial regions that most influenced the selected classifier logit.",
                    limitations="Grad-CAM does not prove highlighted pixels are forged or synthetic.",
                    artifact_reference=explainability.overlay_artifact_id or explainability.heatmap_artifact_id,
                    timestamp=now,
                )
            )
        else:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Explainability Agent",
                    evidence_type="missing_evidence",
                    observation=f"Explainability status: {explainability.status}.",
                    measured_value=explainability.status,
                    verification_status="unavailable",
                    interpretation="Visual attribution map was not produced for this investigation.",
                    limitations="; ".join(explainability.limitations) if explainability.limitations else None,
                    timestamp=now,
                )
            )

    # 4. Metadata claims
    if metadata is not None:
        exif = metadata.get("exif") or {}
        iptc = metadata.get("iptc") or {}
        xmp = metadata.get("xmp") or {}
        if exif or iptc or xmp:
            cam = " ".join(str(x) for x in [exif.get("Make"), exif.get("Model")] if x)
            sw = exif.get("Software") or xmp.get("CreatorTool")
            dt = exif.get("DateTimeOriginal") or exif.get("CreateDate")
            summary_parts = []
            if cam:
                summary_parts.append(f"camera='{cam}'")
            if sw:
                summary_parts.append(f"software='{sw}'")
            if dt:
                summary_parts.append(f"capture_date='{dt}'")
            if not summary_parts:
                summary_parts.append(f"EXIF={len(exif)} fields, IPTC={len(iptc)}, XMP={len(xmp)}")
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Metadata Agent",
                    evidence_type="metadata_claim",
                    observation=f"Extracted embedded metadata claims: {', '.join(summary_parts)}.",
                    measured_value=f"exif_count={len(exif)}, iptc_count={len(iptc)}, xmp_count={len(xmp)}",
                    verification_status="unverified_claim",
                    interpretation="Embedded metadata describes declared device/software tags.",
                    limitations="EXIF/IPTC/XMP fields are not cryptographically signed and can be stripped or edited.",
                    timestamp=now,
                )
            )
        else:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Metadata Agent",
                    evidence_type="missing_evidence",
                    observation="No EXIF, IPTC, or XMP metadata tags were found in the image.",
                    measured_value="0 tags",
                    verification_status="not_available",
                    interpretation="Metadata absence is common on web-exported images and is not evidence of AI generation.",
                    limitations="Cannot corroborate camera hardware or capture timestamp from file headers.",
                    timestamp=now,
                )
            )

    # 5. C2PA Provenance
    if provenance is not None:
        m_status = provenance.get("manifest_status", "verification_unavailable")
        if m_status in ("valid_trusted", "valid_unestablished_trust"):
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Metadata Agent",
                    evidence_type="verified_provenance",
                    observation=f"C2PA manifest signature verified (status: {m_status}).",
                    measured_value=f"signature={provenance.get('signature_status')}, trust={provenance.get('trust_status')}",
                    verification_status="cryptographically_verified",
                    interpretation="Manifest integrity and asset binding passed cryptographic verification.",
                    limitations="Valid C2PA credentials do not verify real-world truth of depicted content or rule out AI edits declared in assertions.",
                    timestamp=now,
                )
            )
        elif m_status == "invalid_credentials":
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Metadata Agent",
                    evidence_type="verified_provenance",
                    observation="C2PA manifest was detected but failed cryptographic/binding validation.",
                    measured_value="; ".join(provenance.get("validation_errors") or ["invalid"]),
                    verification_status="invalid",
                    interpretation="Manifest signature or asset hash binding does not match current file bytes.",
                    limitations="Invalid credentials may result from post-signing re-encoding or tampering.",
                    timestamp=now,
                )
            )
        else:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Metadata Agent",
                    evidence_type="missing_evidence",
                    observation=f"C2PA provenance status: {m_status}.",
                    measured_value=m_status,
                    verification_status=provenance.get("signature_status", "unavailable"),
                    interpretation="Original source could not be cryptographically verified via C2PA.",
                    limitations="Absence or unavailability of C2PA verification is not proof of synthetic generation.",
                    timestamp=now,
                )
            )

    # 6. Forensic measurements
    if forensics is not None:
        f_stats = forensics.get("frequency_statistics") or {}
        comp = forensics.get("compression_analysis") or {}
        img_stats = forensics.get("image_statistics") or {}
        if f_stats or img_stats:
            items.append(
                EvidenceItemSchema(
                    evidence_id=next_id(),
                    source_agent="Forensic Agent",
                    evidence_type="forensic_measurement",
                    observation=(
                        f"FFT band ratios (low/mid/high): "
                        f"{f_stats.get('low_frequency_energy_ratio', 'N/A')} / "
                        f"{f_stats.get('mid_frequency_energy_ratio', 'N/A')} / "
                        f"{f_stats.get('high_frequency_energy_ratio', 'N/A')}; "
                        f"Laplacian variance={img_stats.get('laplacian_variance', 'N/A')}; "
                        f"Entropy={img_stats.get('shannon_entropy', 'N/A')}."
                    ),
                    measured_value=f"block_boundary_ratio={comp.get('block_boundary_ratio', 'N/A')}",
                    verification_status="measured",
                    interpretation="Descriptive spectral and spatial image statistics computed directly from pixel values.",
                    limitations="Signal statistics vary widely with content, ISO noise, resizing, and compression and do not prove authenticity.",
                    artifact_reference=(forensics.get("artifacts") or {}).get("fft_artifact_id"),
                    timestamp=now,
                )
            )

    return items
