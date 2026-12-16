from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

VIDEO_ASSESSMENT_LIMITATIONS = [
    "Video authenticity findings are probabilistic/descriptive indicators and never absolute proof of real-world authenticity.",
    "Classifier generalization to unseen generators, codecs, and heavy re-compression is limited.",
    "Temporal heuristics can be affected by motion, camera shake, and platform transcoding.",
]

_CLASS_TO_ASSESSMENT = {
    "authentic": ("likely_authentic", "Likely Authentic"),
    "deepfake": ("likely_deepfake", "Likely Deepfake"),
    "ai_generated": ("likely_ai_generated", "Likely AI-Generated"),
}


def build_video_evidence_items(
    *,
    video_info: dict[str, Any],
    detection: Optional[dict[str, Any]],
    explainability: Optional[dict[str, Any]],
    metadata: Optional[dict[str, Any]],
    forensics: Optional[dict[str, Any]],
) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    items: list[dict[str, Any]] = []
    counter = {"n": 1}

    def eid() -> str:
        value = f"VEV-{counter['n']:03d}"
        counter["n"] += 1
        return value

    items.append(
        {
            "evidence_id": eid(),
            "source_agent": "Metadata Agent",
            "evidence_type": "file_information",
            "observation": (
                f"Uploaded video {video_info.get('original_filename', 'unknown')} "
                f"({video_info.get('file_format', '?')}, {video_info.get('width', '?')}x"
                f"{video_info.get('height', '?')}, {video_info.get('duration', '?')}s)."
            ),
            "measured_value": f"sha256:{str(video_info.get('sha256', ''))[:16]}...",
            "verification_status": "verified_file_hash",
            "interpretation": "Original bytes preserved immutably with a cryptographic SHA-256 digest.",
            "limitations": "File hashes verify byte integrity after upload, not prior editing history.",
            "timestamp": now.isoformat(),
        }
    )

    # Detection finding
    if detection and detection.get("status") == "completed" and detection.get("class_probabilities"):
        probs = detection.get("class_probabilities", {})
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Detection Agent",
                "evidence_type": "model_prediction",
                "observation": (
                    f"{detection.get('model_name')} ({detection.get('model_version')}) classified the video as "
                    f"'{detection.get('predicted_class')}' with class probabilities "
                    + ", ".join(f"{k}={v:.1%}" for k, v in probs.items())
                    + f"; analyzed {detection.get('analyzed_clips', 0)} clips."
                ),
                "measured_value": (
                    f"predicted={detection.get('predicted_class')}, "
                    f"top_score={detection.get('top_class_score')}, margin={detection.get('class_margin')}"
                ),
                "verification_status": detection.get("calibration_status", "not_fitted"),
                "interpretation": (
                    "Aggregated across sampled temporal clips using the configured min-score/min-margin policy."
                ),
                "limitations": "Classifier probabilities reflect learned patterns and are not definitive proof.",
                "timestamp": now.isoformat(),
            }
        )
    else:
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Detection Agent",
                "evidence_type": "missing_evidence",
                "observation": (
                    f"Model detection unavailable ({(detection or {}).get('status', 'unavailable')}): "
                    f"{(detection or {}).get('error') or 'checkpoint not configured'}."
                ),
                "measured_value": (detection or {}).get("status", "unavailable"),
                "verification_status": "unavailable",
                "interpretation": "No classifier probability could be produced; assessment defaults to inconclusive.",
                "limitations": "A trained video checkpoint is required for deep-learning classification.",
                "timestamp": now.isoformat(),
            }
        )

    # Explainability finding
    if explainability and explainability.get("status") == "completed":
        first_frame = (explainability.get("frames") or [{}])[0]
        target_class = first_frame.get("target_class")
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Explainability Agent",
                "evidence_type": "explainability",
                "observation": (
                    f"{explainability.get('method', 'Grad-CAM')} attribution generated for "
                    f"{explainability.get('available_frames', 0)} frame(s) targeting class "
                    f"'{target_class}'."
                ),
                "measured_value": f"frames={explainability.get('available_frames', 0)}",
                "verification_status": "computed",
                "interpretation": "Highlights spatial regions that most influenced the classifier decision in sampled frames.",
                "limitations": "Attribution maps do not prove highlighted pixels are forged or synthetic.",
                "artifact_reference": first_frame.get("overlay_url"),
                "timestamp": now.isoformat(),
            }
        )
    elif explainability is not None:
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Explainability Agent",
                "evidence_type": "missing_evidence",
                "observation": f"Explainability status: {explainability.get('status')}.",
                "measured_value": explainability.get("status"),
                "verification_status": "unavailable",
                "interpretation": "No visual attribution map was produced for this investigation.",
                "timestamp": now.isoformat(),
            }
        )

    # Metadata claims
    if metadata:
        codec = metadata.get("video_codec")
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Metadata Agent",
                "evidence_type": "metadata_claim",
                "observation": (
                    f"Container metadata: codec={codec or 'unknown'}, "
                    f"fps={metadata.get('frame_rate') or '?'}, "
                    f"frame_count={metadata.get('frame_count') or '?'}, "
                    f"extraction={metadata.get('extraction_method')}."
                ),
                "measured_value": f"bitrate={metadata.get('bitrate') or 'n/a'}",
                "verification_status": "unverified_claim",
                "interpretation": "Container/stream metadata describes declared encoding properties.",
                "limitations": "Container metadata is not cryptographically signed and can be edited or stripped.",
                "timestamp": now.isoformat(),
            }
        )

    # Forensic measurements
    if forensics:
        tc = (forensics.get("temporal_consistency") or {}).get("measurements") or {}
        of = (forensics.get("optical_flow") or {}).get("measurements") or {}
        fd = (forensics.get("frequency_domain") or {}).get("measurements") or {}
        items.append(
            {
                "evidence_id": eid(),
                "source_agent": "Forensic Agent",
                "evidence_type": "forensic_measurement",
                "observation": (
                    f"Temporal diff mean={tc.get('mean_abs_frame_difference', 'N/A')}, "
                    f"optical-flow magnitude={of.get('mean_flow_magnitude', 'N/A')}, "
                    f"high-freq energy ratio={fd.get('high_frequency_energy_ratio', 'N/A')}."
                ),
                "measured_value": f"sections={len([k for k in forensics if k != 'limitations'])}",
                "verification_status": "measured",
                "interpretation": "Descriptive temporal/spectral statistics computed from decoded frames.",
                "limitations": "Temporal statistics vary with motion, noise, and compression and do not prove authenticity.",
                "timestamp": now.isoformat(),
            }
        )

    return items


def evaluate_video_assessment(
    detection: Optional[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deterministic video assessment policy (no fabricated confidence)."""
    if not detection or detection.get("status") != "completed" or not detection.get("class_probabilities"):
        return {
            "assessment": "inconclusive",
            "display_label": "Inconclusive",
            "requires_review": True,
            "rationale": (
                "Video classification could not be completed "
                f"(status: {(detection or {}).get('status', 'unavailable')}). "
                "Forensic measurements alone do not establish authenticity or manipulation."
            ),
            "supporting_evidence": [],
            "conflicting_evidence": [],
            "limitations": list(VIDEO_ASSESSMENT_LIMITATIONS),
        }

    final = detection.get("final_assessment")
    det_ev = [e for e in evidence_items if e["evidence_type"] == "model_prediction"]

    if final == "inconclusive_review_recommended":
        return {
            "assessment": "inconclusive_review_recommended",
            "display_label": "Inconclusive — Review Recommended",
            "requires_review": True,
            "rationale": (
                f"Aggregated class probabilities did not satisfy the configured decision policy "
                f"(top score {detection.get('top_class_score')}, margin {detection.get('class_margin')}, "
                f"thresholds {detection.get('thresholds')})."
            ),
            "supporting_evidence": det_ev,
            "conflicting_evidence": [],
            "limitations": list(VIDEO_ASSESSMENT_LIMITATIONS),
        }

    assessment, display = _CLASS_TO_ASSESSMENT.get(str(final), ("inconclusive", "Inconclusive"))
    return {
        "assessment": assessment,
        "display_label": display,
        "requires_review": False,
        "rationale": (
            f"{detection.get('model_name')} aggregated to '{detection.get('predicted_class')}' "
            f"(top score {detection.get('top_class_score')}, margin {detection.get('class_margin')}) "
            "across sampled clips, satisfying the configured decision thresholds."
        ),
        "supporting_evidence": det_ev,
        "conflicting_evidence": [],
        "limitations": list(VIDEO_ASSESSMENT_LIMITATIONS),
    }
