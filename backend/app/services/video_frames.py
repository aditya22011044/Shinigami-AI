from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np

SUPPORTED_STRATEGIES = {"temporal_clips", "uniform", "contiguous", "fixed_fps"}


@dataclass
class SampledClip:
    clip_index: int
    frame_indices: list[int]
    frames: list[np.ndarray] = field(default_factory=list)
    valid_mask: list[bool] = field(default_factory=list)
    start_timestamp: Optional[float] = None
    end_timestamp: Optional[float] = None

    @property
    def valid_frame_count(self) -> int:
        return int(sum(1 for v in self.valid_mask if v))


def _linspace_range(start: int, end: int, count: int) -> list[int]:
    """Return ``count`` frame indices spanning [start, end) inclusive of end-1."""
    if count <= 0:
        return []
    if end - start <= 1:
        return [max(0, start)] * count
    lo = start
    hi = end - 1
    idx = np.linspace(lo, hi, count)
    return [int(round(v)) for v in idx]


def _chunk(indices: list[int], size: int) -> list[list[int]]:
    if size <= 0:
        return []
    return [indices[i : i + size] for i in range(0, len(indices), size)]


def _plan_indices(
    total_frames: int,
    *,
    sequence_length: int,
    stride: int,
    max_frames: int,
    max_clips: int,
    strategy: str,
    fps: Optional[float],
    target_fps: Optional[float],
) -> list[list[int]]:
    """Compute deterministic frame-index groups (one list per clip)."""
    if total_frames <= 0 or sequence_length <= 0:
        return []

    seq = min(sequence_length, max(1, total_frames))

    if strategy == "uniform":
        return [_linspace_range(0, total_frames, seq)]

    if strategy == "contiguous":
        step = max(1, stride)
        count = min(seq, total_frames)
        span = (count - 1) * step
        start = max(0, (total_frames - 1 - span) // 2)
        return [[min(total_frames - 1, start + i * step) for i in range(count)]]

    if strategy == "fixed_fps":
        base_fps = fps if (fps and fps > 0) else 25.0
        tgt = target_fps if (target_fps and target_fps > 0) else 5.0
        step = max(1, int(round(base_fps / tgt)))
        indices = list(range(0, total_frames, step))[:max_frames]
        groups = _chunk(indices, seq)[:max_clips]
        # Guarantee at least one full-length group.
        return [g for g in groups if len(g) > 0]

    # default: temporal_clips
    max_useful_clips = max(1, max_frames // seq)
    num_clips = max(1, min(max_clips, max_useful_clips, max(1, total_frames // seq)))
    segment = total_frames / num_clips
    groups: list[list[int]] = []
    for c in range(num_clips):
        seg_start = int(round(c * segment))
        seg_end = int(round((c + 1) * segment))
        if seg_end <= seg_start:
            seg_end = min(total_frames, seg_start + 1)
        groups.append(_linspace_range(seg_start, seg_end, seq))
    return groups


def decode_clips(
    video_path: Path,
    index_groups: list[list[int]],
    *,
    fps: Optional[float],
) -> list[SampledClip]:
    """Decode RGB frames for each planned clip group using OpenCV seeking."""
    clips: list[SampledClip] = []
    if not index_groups:
        return clips
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return clips
    try:
        for clip_index, indices in enumerate(index_groups):
            frames: list[np.ndarray] = []
            mask: list[bool] = []
            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
                ok, frame = cap.read()
                if ok and frame is not None:
                    frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    mask.append(True)
                else:
                    mask.append(False)
            if not frames:
                continue
            start_ts = (indices[0] / fps) if fps else None
            end_ts = (indices[-1] / fps) if fps else None
            clips.append(
                SampledClip(
                    clip_index=clip_index,
                    frame_indices=list(indices),
                    frames=frames,
                    valid_mask=mask,
                    start_timestamp=round(start_ts, 4) if start_ts is not None else None,
                    end_timestamp=round(end_ts, 4) if end_ts is not None else None,
                )
            )
    finally:
        cap.release()
    return clips


def count_frames(video_path: Path) -> int:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0
    try:
        return int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    finally:
        cap.release()


def sample_video_clips(
    video_path: Path,
    *,
    sequence_length: int = 16,
    stride: int = 2,
    max_frames: int = 256,
    max_clips: int = 16,
    strategy: str = "temporal_clips",
    fps: Optional[float] = None,
    target_fps: Optional[float] = None,
) -> tuple[list[SampledClip], dict[str, Any]]:
    """Plan and decode clips from a video according to the sampling strategy."""
    if strategy not in SUPPORTED_STRATEGIES:
        strategy = "temporal_clips"

    total_frames = count_frames(video_path)
    groups = _plan_indices(
        total_frames,
        sequence_length=sequence_length,
        stride=stride,
        max_frames=max_frames,
        max_clips=max_clips,
        strategy=strategy,
        fps=fps,
        target_fps=target_fps,
    )
    clips = decode_clips(video_path, groups, fps=fps)

    sampled_frames = sum(len(c.frames) for c in clips)
    summary = {
        "strategy": strategy,
        "total_frames_in_source": total_frames,
        "planned_clips": len(groups),
        "decoded_clips": len(clips),
        "sampled_frames": sampled_frames,
        "sequence_length": sequence_length,
        "frame_stride": stride,
        "fps": fps,
    }
    return clips, summary
