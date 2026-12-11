from __future__ import annotations

from typing import Any, Optional

from app.schemas.analysis import (
    AssessmentResultSchema,
    DetectionResultSchema,
    EvidenceItemSchema,
)


def evaluate_assessment_policy(
    image_info: dict[str, Any],
    detection: Optional[DetectionResultSchema],
    provenance: Optional[dict[str, Any]],
    evidence_items: list[EvidenceItemSchema],
) -> AssessmentResultSchema:
    """
    Deterministic forensic assessment policy.
    Never converts arbitrary forensic measurements into fake confidence scores,
    never downgrades a usable detection solely due to missing metadata,
    and flags material conflicts for human review.
    """
    supporting: list[EvidenceItemSchema] = []
    conflicting: list[EvidenceItemSchema] = []
    limitations: list[str] = [
        "AI-assisted forensic investigations provide probabilistic and descriptive indicators, never absolute proof of real-world authenticity.",
        "Model generalization across unseen generators, heavy compression, resizing, or post-processing is limited.",
    ]

    if detection is None or detection.status != "completed" or detection.prediction is None:
        return AssessmentResultSchema(
            classification="inconclusive",
            display_label="Inconclusive",
            requires_review=True,
            rationale=(
                "Deep learning classification could not be completed "
                f"(status: {detection.status if detection else 'unavailable'}). "
                "Metadata and forensic measurements alone do not establish authenticity or AI generation."
            ),
            supporting_evidence=supporting,
            conflicting_evidence=conflicting,
            limitations=limitations,
        )

    pred = detection.prediction
    manifest_status = (provenance or {}).get("manifest_status", "verification_unavailable")
    declared_actions = (provenance or {}).get("declared_actions") or []
    is_enhanced = image_info.get("variant_type") == "enhanced"

    # Identify detection evidence item
    det_ev = [e for e in evidence_items if e.evidence_type == "model_prediction"]
    prov_ev = [e for e in evidence_items if e.evidence_type == "verified_provenance"]
    warn_ev = [e for e in evidence_items if e.evidence_type == "system_warning"]

    if pred == "inconclusive":
        supporting.extend(det_ev)
        if warn_ev:
            conflicting.extend(warn_ev)
        return AssessmentResultSchema(
            classification="inconclusive",
            display_label="Inconclusive — Review Recommended",
            requires_review=True,
            rationale=(
                f"Classifier AI-generated probability ({detection.ai_probability:.1%}) falls inside the configured "
                f"uncertainty band ({detection.thresholds.get('authentic'):.0%} to "
                f"{detection.thresholds.get('ai_generated'):.0%})."
            ),
            supporting_evidence=supporting,
            conflicting_evidence=conflicting,
            limitations=limitations,
        )

    # Check for material verified provenance conflict
    has_ai_c2pa_action = any("ai" in str(a).lower() or "generative" in str(a).lower() for a in declared_actions)

    if pred == "likely_ai_generated" and manifest_status == "valid_trusted" and not has_ai_c2pa_action:
        supporting.extend(det_ev)
        conflicting.extend(prov_ev)
        return AssessmentResultSchema(
            classification="inconclusive",
            display_label="Inconclusive — Review Recommended",
            requires_review=True,
            rationale=(
                "Material conflict: the classifier predicted Likely AI-Generated, whereas a trusted C2PA manifest "
                "was cryptographically verified without declared generative AI actions. Human review is recommended."
            ),
            supporting_evidence=supporting,
            conflicting_evidence=conflicting,
            limitations=limitations,
        )

    if pred == "likely_authentic" and manifest_status == "invalid_credentials":
        supporting.extend(det_ev)
        conflicting.extend(prov_ev)
        return AssessmentResultSchema(
            classification="inconclusive",
            display_label="Inconclusive — Review Recommended",
            requires_review=True,
            rationale=(
                "Material conflict: the classifier predicted Likely Authentic, but embedded C2PA credentials "
                "failed cryptographic validation. Human review is recommended."
            ),
            supporting_evidence=supporting,
            conflicting_evidence=conflicting,
            limitations=limitations,
        )

    if pred == "likely_authentic" and has_ai_c2pa_action:
        supporting.extend(det_ev)
        conflicting.extend(prov_ev)
        return AssessmentResultSchema(
            classification="inconclusive",
            display_label="Inconclusive — Review Recommended",
            requires_review=True,
            rationale=(
                "Material conflict: the classifier predicted Likely Authentic, while C2PA assertions declare "
                "AI/generative actions."
            ),
            supporting_evidence=supporting,
            conflicting_evidence=conflicting,
            limitations=limitations,
        )

    # Otherwise, follow strong detector prediction while keeping missing metadata neutral
    supporting.extend(det_ev)
    if manifest_status in ("valid_trusted", "valid_unestablished_trust") and pred == "likely_authentic":
        supporting.extend(prov_ev)
    if is_enhanced:
        conflicting.extend(warn_ev)
        limitations.append(
            "Analyzed image is an enhanced derivative; enhancement can modify pixel statistics and influence detector outputs."
        )

    display = "Likely AI-Generated" if pred == "likely_ai_generated" else "Likely Authentic"
    rationale = (
        f"{detection.model_name} produced a score of {detection.ai_probability:.1%} AI-generated "
        f"({detection.authentic_probability:.1%} authentic), crossing the configured decision threshold "
        f"with no material verified provenance conflict."
    )
    if is_enhanced:
        rationale += " Note: analysis ran on an enhanced derivative."

    return AssessmentResultSchema(
        classification=pred,  # type: ignore[arg-type]
        display_label=display,
        requires_review=is_enhanced,
        rationale=rationale,
        supporting_evidence=supporting,
        conflicting_evidence=conflicting,
        limitations=limitations,
    )
