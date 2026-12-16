from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np

FORENSIC_LIMITATIONS = [
    "Forensic measurements below are descriptive heuristic indicators, not proof of manipulation.",
    "Heavy re-compression, resizing and platform processing can mask or mimic these indicators.",
]


def _sample(frames: list[np.ndarray], limit: int = 24) -> list[np.ndarray]:
    if len(frames) <= limit:
        return frames
    idx = np.linspace(0, len(frames) - 1, limit).astype(int)
    return [frames[i] for i in idx]


def _to_gray(frame: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)


def _section(
    status: str,
    summary: str,
    measurements: Optional[dict[str, Any]] = None,
    notes: Optional[list[str]] = None,
) -> dict[str, Any]:
    return {
        "status": status,
        "summary": summary,
        "measurements": measurements or {},
        "artifacts": {},
        "heuristic_notes": notes or [],
        "limitations": list(FORENSIC_LIMITATIONS),
    }


def temporal_consistency(frames: list[np.ndarray]) -> dict[str, Any]:
    if len(frames) < 2:
        return _section("insufficient_data", "Fewer than two frames were available.")
    grays = [_to_gray(f) for f in _sample(frames)]
    diffs = [
        float(np.mean(np.abs(grays[i].astype(np.float32) - grays[i - 1].astype(np.float32))))
        for i in range(1, len(grays))
    ]
    arr = np.array(diffs, dtype=np.float32)
    mean_diff = float(arr.mean())
    std_diff = float(arr.std())
    # A low coefficient of variation across frame-to-frame differences can indicate
    # unnaturally uniform temporal statistics (common in some synthetic videos).
    cv = float(std_diff / mean_diff) if mean_diff > 1e-6 else 0.0
    notes = []
    if mean_diff < 0.5:
        notes.append("Very low average inter-frame change; video may be near-static or temporally smoothed.")
    if cv < 0.1 and mean_diff > 1e-6:
        notes.append("Unusually uniform temporal differences across frames (possible regularity artifact).")
    return _section(
        "completed",
        f"Mean inter-frame difference {mean_diff:.3f} (std {std_diff:.3f}, CoV {cv:.3f}).",
        {
            "frame_count_analyzed": len(grays),
            "mean_abs_frame_difference": round(mean_diff, 4),
            "std_abs_frame_difference": round(std_diff, 4),
            "coefficient_of_variation": round(cv, 4),
        },
        notes,
    )


def optical_flow(frames: list[np.ndarray]) -> dict[str, Any]:
    if len(frames) < 2:
        return _section("insufficient_data", "Fewer than two frames were available.")
    grays = [_to_gray(f) for f in _sample(frames)]
    magnitudes: list[float] = []
    for i in range(1, len(grays)):
        flow = cv2.calcOpticalFlowFarneback(
            grays[i - 1], grays[i], None, 0.5, 3, 15, 3, 5, 1.2, 0
        )
        mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        magnitudes.append(float(mag.mean()))
    arr = np.array(magnitudes, dtype=np.float32)
    mean_mag = float(arr.mean())
    std_mag = float(arr.std())
    notes = []
    if mean_mag < 0.05:
        notes.append("Very low optical-flow magnitude; motion is minimal or highly regular.")
    return _section(
        "completed",
        f"Mean optical-flow magnitude {mean_mag:.3f} (std {std_mag:.3f}).",
        {
            "pairs_analyzed": len(magnitudes),
            "mean_flow_magnitude": round(mean_mag, 4),
            "std_flow_magnitude": round(std_mag, 4),
        },
        notes,
    )


def facial_consistency(
    frames: list[np.ndarray],
    enable_face_tracking: bool,
    face_model_path: Optional[str] = None,
) -> dict[str, Any]:
    if not enable_face_tracking:
        return _section(
            "skipped",
            "Face tracking is disabled; facial-consistency analysis was not performed.",
        )

    sampled = _sample(frames)
    detector = _build_face_detector(face_model_path)
    if detector is None:
        return _section(
            "unavailable",
            "No local face detector is available (this OpenCV build has no Haar cascade and no YuNet model "
            "was provided). Facial-consistency analysis was skipped.",
        )

    detections = 0
    areas: list[float] = []
    for frame in sampled:
        boxes = _detect_faces(detector, frame)
        if boxes:
            detections += 1
            x, y, w, h = max(boxes, key=lambda b: b[2] * b[3])
            areas.append(float(w * h))
    ratio = detections / max(1, len(sampled))
    notes = []
    if detections == 0:
        notes.append("No frontal faces were detected; facial-consistency checks are inconclusive.")
    area_std = float(np.std(areas)) if areas else 0.0
    return _section(
        "completed",
        f"Faces detected in {detections}/{len(sampled)} sampled frames.",
        {
            "frames_analyzed": len(sampled),
            "frames_with_face": detections,
            "face_detection_ratio": round(ratio, 4),
            "face_area_std": round(area_std, 2),
        },
        notes,
    )


def _build_face_detector(face_model_path: Optional[str]):
    """Return (kind, detector) or None. Prefers a local YuNet ONNX model, then Haar."""
    cascade_cls = getattr(cv2, "CascadeClassifier", None)
    if face_model_path and Path(face_model_path).exists() and hasattr(cv2, "FaceDetectorYN_create"):
        try:
            return ("yunet", cv2.FaceDetectorYN_create(str(face_model_path), "", (320, 320), 0.7, 0.3, 5000))
        except Exception:  # noqa: BLE001
            pass
    if cascade_cls is not None:
        try:
            cascade = cascade_cls(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            if not cascade.empty():
                return ("haar", cascade)
        except Exception:  # noqa: BLE001
            pass
    return None


def _detect_faces(detector, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
    kind, model = detector
    gray = _to_gray(frame)
    if kind == "haar":
        faces = model.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        return [(int(x), int(y), int(w), int(h)) for x, y, w, h in faces]
    # YuNet expects BGR and a set input size.
    h, w = frame.shape[:2]
    try:
        model.setInputSize((w, h))
        _, faces = model.detect(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    except Exception:  # noqa: BLE001
        return []
    if faces is None:
        return []
    return [(int(f[0]), int(f[1]), int(f[2]), int(f[3])) for f in faces]


def frequency_domain(frames: list[np.ndarray], enable_fft: bool) -> dict[str, Any]:
    if not enable_fft:
        return _section("skipped", "Frequency-domain analysis is disabled.")
    sampled = _sample(frames, limit=8)
    ratios: list[float] = []
    for frame in sampled:
        gray = _to_gray(frame).astype(np.float32)
        f = np.fft.fftshift(np.fft.fft2(gray))
        mag = np.abs(f)
        h, w = mag.shape
        cy, cx = h // 2, w // 2
        radius = min(h, w) // 8
        yy, xx = np.ogrid[:h, :w]
        center_mask = (yy - cy) ** 2 + (xx - cx) ** 2 <= radius ** 2
        low = mag[center_mask].sum()
        total = mag.sum() or 1.0
        ratios.append(float(1.0 - (low / total)))
    mean_ratio = float(np.mean(ratios)) if ratios else 0.0
    notes = []
    if mean_ratio < 0.6:
        notes.append("Low high-frequency energy ratio; consistent with smoothing/upsampling or re-encoding.")
    return _section(
        "completed",
        f"Mean high-frequency energy ratio {mean_ratio:.3f}.",
        {
            "frames_analyzed": len(sampled),
            "high_frequency_energy_ratio": round(mean_ratio, 4),
        },
        notes,
    )


def compression_analysis(frames: list[np.ndarray]) -> dict[str, Any]:
    sampled = _sample(frames, limit=8)
    blockiness_values: list[float] = []
    for frame in sampled:
        gray = _to_gray(frame).astype(np.float32)
        h, w = gray.shape
        if h < 16 or w < 16:
            continue
        vert = np.abs(np.diff(gray, axis=1))
        horz = np.abs(np.diff(gray, axis=0))
        # Ratio of energy on 8-pixel block boundaries vs. elsewhere (JPEG blockiness proxy).
        v_block = vert[:, 7::8].mean() if vert[:, 7::8].size else 0.0
        v_all = vert.mean() or 1e-6
        h_block = horz[7::8, :].mean() if horz[7::8, :].size else 0.0
        h_all = horz.mean() or 1e-6
        blockiness_values.append(float(((v_block / v_all) + (h_block / h_all)) / 2))
    mean_block = float(np.mean(blockiness_values)) if blockiness_values else 0.0
    notes = []
    if mean_block > 1.35:
        notes.append("Elevated 8x8 block-boundary energy; consistent with strong block-based compression.")
    return _section(
        "completed",
        f"Mean blockiness ratio {mean_block:.3f}.",
        {
            "frames_analyzed": len(blockiness_values),
            "blockiness_ratio": round(mean_block, 4),
        },
        notes,
    )


def quality_analysis(frames: list[np.ndarray]) -> dict[str, Any]:
    sampled = _sample(frames, limit=12)
    sharpness: list[float] = []
    brightness: list[float] = []
    for frame in sampled:
        gray = _to_gray(frame)
        sharpness.append(float(cv2.Laplacian(gray, cv2.CV_64F).var()))
        brightness.append(float(gray.mean()))
    mean_sharp = float(np.mean(sharpness)) if sharpness else 0.0
    mean_bright = float(np.mean(brightness)) if brightness else 0.0
    notes = []
    if mean_sharp < 50:
        notes.append("Low Laplacian variance; frames appear soft or heavily compressed.")
    if mean_bright < 30 or mean_bright > 225:
        notes.append("Extreme average brightness; contrast analysis may be unreliable.")
    return _section(
        "completed",
        f"Mean sharpness (Laplacian variance) {mean_sharp:.1f}, mean brightness {mean_bright:.1f}.",
        {
            "frames_analyzed": len(sampled),
            "mean_laplacian_variance": round(mean_sharp, 3),
            "mean_brightness": round(mean_bright, 3),
        },
        notes,
    )


def run_video_forensics(
    frames: list[np.ndarray],
    *,
    enable_optical_flow: bool = True,
    enable_fft: bool = True,
    enable_temporal_consistency: bool = True,
    enable_face_tracking: bool = False,
) -> dict[str, Any]:
    """Compute the six heuristic video-forensic sections over sampled frames."""
    if enable_temporal_consistency:
        temporal = temporal_consistency(frames)
    else:
        temporal = _section("skipped", "Temporal-consistency analysis is disabled.")

    if enable_optical_flow:
        flow = optical_flow(frames)
    else:
        flow = _section("skipped", "Optical-flow analysis is disabled.")

    return {
        "temporal_consistency": temporal,
        "optical_flow": flow,
        "facial_consistency": facial_consistency(frames, enable_face_tracking),
        "frequency_domain": frequency_domain(frames, enable_fft),
        "compression": compression_analysis(frames),
        "quality": quality_analysis(frames),
        "limitations": list(FORENSIC_LIMITATIONS),
    }
