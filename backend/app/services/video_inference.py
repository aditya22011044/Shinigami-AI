from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

import numpy as np
import torch

from app.config import Settings, get_settings
from app.models.video.base import BaseVideoDetector
from app.schemas.video import (
    VideoClipPredictionSchema,
    VideoDetectionResultSchema,
)
from app.services.video_frames import SampledClip, sample_video_clips

CLASS_TO_ASSESSMENT = {
    "authentic": "likely_authentic",
    "deepfake": "likely_deepfake",
    "ai_generated": "likely_ai_generated",
}


def aggregate_clip_probabilities(
    clip_predictions: list[dict[str, float]],
    ordered_classes: list[str],
) -> dict[str, float]:
    """Average per-clip class probabilities into a single video-level distribution."""
    if not clip_predictions:
        return {}
    sums = {c: 0.0 for c in ordered_classes}
    count = 0
    for probs in clip_predictions:
        for c in ordered_classes:
            sums[c] += float(probs.get(c, 0.0))
        count += 1
    if count == 0:
        return {}
    avg = {c: sums[c] / count for c in ordered_classes}
    # Re-normalize defensively so probabilities sum to 1.
    total = sum(avg.values()) or 1.0
    return {c: avg[c] / total for c in ordered_classes}


def apply_video_decision_policy(
    class_probabilities: dict[str, float],
    thresholds: dict[str, float],
) -> dict[str, Any]:
    """Deterministic decision policy: min class score + min class margin.

    A single class whose probability clears the decisive floor (>70% by default)
    is always reported as that class and never downgraded to "inconclusive",
    even when the top-two margin is small.
    """
    if not class_probabilities:
        return {
            "predicted_class": None,
            "final_assessment": "inconclusive",
            "top_class_score": None,
            "class_margin": None,
        }
    ordered = sorted(class_probabilities.items(), key=lambda kv: kv[1], reverse=True)
    top_class, top_score = ordered[0]
    second_score = ordered[1][1] if len(ordered) > 1 else 0.0
    margin = float(top_score - second_score)

    min_score = float(thresholds.get("min_class_score", 0.75))
    min_margin = float(thresholds.get("min_class_margin", 0.15))
    decisive_score = float(thresholds.get("decisive_class_score", 0.70))

    if (top_score >= min_score and margin >= min_margin) or top_score > decisive_score:
        assessment = CLASS_TO_ASSESSMENT.get(top_class, "inconclusive")
    else:
        assessment = "inconclusive_review_recommended"

    return {
        "predicted_class": top_class,
        "final_assessment": assessment,
        "top_class_score": float(top_score),
        "class_margin": float(margin),
    }


def _not_configured_result(detector: BaseVideoDetector) -> VideoDetectionResultSchema:
    info = detector.get_model_info()
    return VideoDetectionResultSchema(
        status="model_not_configured" if detector.status == "model_not_configured" else "failed",
        model_id=detector.model_id,
        model_name=info.display_name,
        model_version=info.model_version,
        architecture=info.architecture,
        media_type="video",
        calibration_status="not_fitted",
        thresholds=info.decision_thresholds,
        inference_device=str(detector.device),
        final_assessment="inconclusive",
        limitations=info.limitations,
        warnings=[detector.error_message or "Video model checkpoint is not configured."],
        error=detector.error_message,
    )


def run_video_detection(
    video_path: Path,
    detector: BaseVideoDetector,
    settings: Optional[Settings] = None,
    *,
    frame_count: Optional[int] = None,
    frame_stride: Optional[int] = None,
    max_clips: Optional[int] = None,
    fps: Optional[float] = None,
) -> VideoDetectionResultSchema:
    """Run the three-class video classifier over sampled clips and apply the decision policy."""
    settings = settings or get_settings()

    if not detector.ready:
        return _not_configured_result(detector)

    info = detector.get_model_info()
    sequence_length = int(frame_count or info.required_frame_count or settings.VIDEO_DEFAULT_FRAME_COUNT)
    stride = int(frame_stride or info.frame_stride or settings.VIDEO_FRAME_STRIDE)
    clips_cap = int(max_clips or settings.VIDEO_MAX_CLIPS)

    started = time.perf_counter()
    clips, sampling_summary = sample_video_clips(
        video_path,
        sequence_length=sequence_length,
        stride=stride,
        max_frames=settings.VIDEO_MAX_SAMPLED_FRAMES,
        max_clips=clips_cap,
        strategy=info.sampling_strategy or settings.VIDEO_SAMPLING_STRATEGY,
        fps=fps,
    )
    warnings: list[str] = list(sampling_summary.get("warnings", []) or [])

    if not clips:
        return VideoDetectionResultSchema(
            status="failed",
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            media_type="video",
            calibration_status=info.calibration_status,
            thresholds=info.decision_thresholds,
            inference_device=str(detector.device),
            final_assessment="inconclusive",
            limitations=info.limitations,
            warnings=warnings + ["No frames could be decoded from the video."],
            error="frame_decoding_failed",
        )

    clip_predictions: list[VideoClipPredictionSchema] = []
    per_clip_probs: list[dict[str, float]] = []
    calibration_status = info.calibration_status
    sampled_frames = 0
    valid_clips = 0

    for clip in clips:
        if not clip.frames:
            continue
        sampled_frames += len(clip.frames)
        clip_tensor, _ = detector.preprocess_frames(clip.frames)
        valid_mask = torch.tensor([clip.valid_mask], dtype=torch.float32)
        try:
            result = detector.predict_clip(clip_tensor, valid_mask)
        except Exception as exc:  # noqa: BLE001 - surface as warning, keep other clips
            warnings.append(f"Clip {clip.clip_index} inference failed: {exc}")
            continue
        probs = result["class_probabilities"]
        calibration_status = result.get("calibration_status", calibration_status)
        per_clip_probs.append(probs)
        valid_clips += 1
        clip_predictions.append(
            VideoClipPredictionSchema(
                clip_index=clip.clip_index,
                start_timestamp=clip.start_timestamp,
                end_timestamp=clip.end_timestamp,
                probabilities={k: float(v) for k, v in probs.items()},
                predicted_class=max(probs.items(), key=lambda kv: kv[1])[0] if probs else None,
                valid_frame_count=clip.valid_frame_count,
                frame_count=len(clip.frames),
            )
        )

    duration_ms = int((time.perf_counter() - started) * 1000)

    if not per_clip_probs:
        return VideoDetectionResultSchema(
            status="failed",
            model_id=detector.model_id,
            model_name=info.display_name,
            model_version=info.model_version,
            architecture=info.architecture,
            media_type="video",
            calibration_status=calibration_status,
            thresholds=info.decision_thresholds,
            sampled_frames=sampled_frames,
            analyzed_clips=0,
            inference_device=str(detector.device),
            inference_duration_ms=duration_ms,
            final_assessment="inconclusive",
            limitations=info.limitations,
            warnings=warnings + ["All clip inferences failed."],
            error="inference_failed",
        )

    ordered_classes = info.supported_classes or ["authentic", "deepfake", "ai_generated"]
    video_probs = aggregate_clip_probabilities(per_clip_probs, ordered_classes)

    thresholds = dict(info.decision_thresholds or {})
    if not thresholds:
        thresholds = {
            "min_class_score": settings.VIDEO_MIN_CLASS_SCORE,
            "min_class_margin": settings.VIDEO_MIN_CLASS_MARGIN,
        }
    thresholds.setdefault("decisive_class_score", settings.VIDEO_DECISIVE_CLASS_SCORE)
    decision = apply_video_decision_policy(video_probs, thresholds)

    valid_coverage = round(valid_clips / max(1, len(clips)), 4)
    if valid_coverage < settings.VIDEO_MIN_VALID_COVERAGE:
        warnings.append(
            f"Only {valid_coverage:.0%} of sampled clips yielded usable frames; "
            "confidence in the aggregated prediction is reduced."
        )

    return VideoDetectionResultSchema(
        status="completed",
        model_id=detector.model_id,
        model_name=info.display_name,
        model_version=info.model_version,
        architecture=info.architecture,
        media_type="video",
        predicted_class=decision["predicted_class"],
        class_probabilities={k: round(float(v), 6) for k, v in video_probs.items()},
        final_assessment=decision["final_assessment"],
        calibration_status=calibration_status,
        thresholds=thresholds,
        sampled_frames=sampled_frames,
        analyzed_clips=valid_clips,
        valid_coverage=valid_coverage,
        inference_device=str(detector.device),
        inference_duration_ms=duration_ms,
        top_class_score=decision["top_class_score"],
        class_margin=decision["class_margin"],
        timeline_available=True,
        explainability_available=info.explainability_supported,
        clip_predictions=clip_predictions,
        dataset_info=info.dataset_info,
        evaluation_metrics=info.evaluation_metrics,
        limitations=info.limitations,
        warnings=warnings,
    )


def select_explanation_frames(
    clips: list[SampledClip],
    class_probabilities: dict[str, float],
    max_frames: int,
) -> list[tuple[SampledClip, int]]:
    """Pick the most influential clips/frames for Grad-CAM (spread across the video)."""
    if not clips:
        return []
    target = clips[0]
    selected: list[tuple[SampledClip, int]] = []
    step = max(1, len(clips) // max(1, max_frames))
    for i, clip in enumerate(clips):
        if len(selected) >= max_frames:
            break
        if i % step != 0:
            continue
        selected.append((clip, 0))
    if not selected:
        selected.append((target, 0))
    return selected


def compute_valid_coverage(clips: list[SampledClip]) -> float:
    if not clips:
        return 0.0
    usable = sum(1 for c in clips if c.valid_frame_count > 0)
    return round(usable / len(clips), 4)


def softmax_np(logits: np.ndarray) -> np.ndarray:
    e = np.exp(logits - np.max(logits))
    return e / (e.sum() or 1.0)
