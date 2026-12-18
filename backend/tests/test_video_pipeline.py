from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
import torch
from safetensors.torch import save_file


def _make_video_file(tmp_path: Path, frames: int = 16, size: int = 64, fps: int = 8) -> Path:
    """Encode a tiny synthetic MP4 for upload/inference tests."""
    path = tmp_path / "sample.mp4"
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (size, size)
    )
    assert writer.isOpened(), "OpenCV could not open an mp4v writer in this environment."
    rng = np.random.default_rng(1234)
    for _ in range(frames):
        writer.write(rng.integers(0, 255, (size, size, 3), dtype=np.uint8))
    writer.release()
    assert path.exists() and path.stat().st_size > 0
    return path


@pytest.fixture()
def video_env(test_env, tmp_path, monkeypatch):
    """Extend the shared isolated DB/storage env with video-specific bindings."""
    import app.config as cfg_mod
    import app.database.connection as db_conn
    import app.api.video as video_api
    import app.agents.video_graph as vg
    import app.agents.video_agents as va
    import app.services.video_job_manager as vjm
    import app.models.video.registry as vreg

    models_dir = tmp_path / "video_models"
    models_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("VIDEO_MODEL_DIR", str(models_dir))
    monkeypatch.setenv("VIDEO_MAX_UPLOAD_MB", "1")
    monkeypatch.setenv("VIDEO_DEVICE", "cpu")
    cfg_mod.get_settings.cache_clear()
    settings = cfg_mod.get_settings()
    settings.ensure_directories()

    # Video modules import SessionLocal directly; rebind them to the isolated DB.
    for mod in (video_api, vg, va, vjm):
        mod.SessionLocal = db_conn.SessionLocal

    vreg._video_registry_singleton = None
    vjm._video_job_manager = None

    return {
        "video_path": _make_video_file(tmp_path),
        "models_dir": models_dir,
        "settings": settings,
        "session": db_conn.SessionLocal,
    }


@pytest.fixture()
def video_client(video_env):
    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


def _upload(client, path: Path):
    return client.post(
        "/api/video/upload",
        files={"file": (path.name, path.read_bytes(), "video/mp4")},
    )


def _wait(client, investigation_id: str, timeout_s: float = 90.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        res = client.get(f"/api/video/investigations/{investigation_id}").json()
        if res.get("status") in ("completed", "partial", "failed", "cancelled"):
            return res
        time.sleep(0.3)
    raise TimeoutError(f"video investigation {investigation_id} did not finish")


def test_registry_degrades_gracefully_when_no_checkpoints(video_client):
    res = video_client.get("/api/video/models")
    assert res.status_code == 200
    body = res.json()
    assert len(body["models"]) == 1
    assert all(m["status"] == "model_not_configured" for m in body["models"])
    assert body["registry_status"] == "no_checkpoints_configured"


def test_upload_validation_and_rejections(video_client, video_env):
    ok = _upload(video_client, video_env["video_path"])
    assert ok.status_code == 201
    up = ok.json()
    assert up["file_format"] == "MP4"
    assert up["validation_status"] == "valid"
    assert len(up["sha256"]) == 64
    assert up["video_id"]

    empty = video_client.post(
        "/api/video/upload", files={"file": ("empty.mp4", b"", "video/mp4")}
    )
    assert empty.status_code == 400

    bogus = video_client.post(
        "/api/video/upload",
        files={"file": ("note.gif", b"just text data not a video", "application/octet-stream")},
    )
    assert bogus.status_code == 400

    oversize = video_client.post(
        "/api/video/upload",
        files={
            "file": (
                "big.mp4",
                b"\x00\x00\x00\x18ftypmp42" + b"\x00" * (2 * 1024 * 1024),
                "video/mp4",
            )
        },
    )
    assert oversize.status_code == 413


def test_decision_policy_and_aggregation_units():
    from app.services.video_inference import (
        aggregate_clip_probabilities,
        apply_video_decision_policy,
    )

    r = apply_video_decision_policy(
        {"authentic": 0.9, "deepfake": 0.06, "ai_generated": 0.04},
        {"min_class_score": 0.75, "min_class_margin": 0.15},
    )
    assert r["predicted_class"] == "authentic"
    assert r["final_assessment"] == "likely_authentic"

    r2 = apply_video_decision_policy(
        {"authentic": 0.4, "deepfake": 0.35, "ai_generated": 0.25},
        {"min_class_score": 0.75, "min_class_margin": 0.15},
    )
    assert r2["final_assessment"] == "inconclusive_review_recommended"

    agg = aggregate_clip_probabilities(
        [
            {"authentic": 0.6, "deepfake": 0.2, "ai_generated": 0.2},
            {"authentic": 0.4, "deepfake": 0.3, "ai_generated": 0.3},
        ],
        ["authentic", "deepfake", "ai_generated"],
    )
    assert abs(sum(agg.values()) - 1.0) < 1e-6
    assert abs(agg["authentic"] - 0.5) < 1e-6


def test_frame_sampling_plans_clips(video_env):
    from app.services.video_frames import sample_video_clips

    clips, summary = sample_video_clips(
        video_env["video_path"],
        sequence_length=4,
        stride=1,
        max_frames=64,
        max_clips=4,
        strategy="temporal_clips",
        fps=8.0,
    )
    assert len(clips) >= 1
    assert all(len(c.frames) <= 4 for c in clips)
    assert summary["total_frames_in_source"] >= 8


def test_analysis_degrades_gracefully_without_checkpoint(video_client, video_env):
    up = _upload(video_client, video_env["video_path"]).json()
    acc = video_client.post(
        "/api/video/analyze",
        json={"video_id": up["video_id"], "enable_forensics": False, "enable_llm": False},
    )
    assert acc.status_code == 202

    result = _wait(video_client, acc.json()["investigation_id"])
    assert result["status"] == "partial"
    assert result["detection"]["status"] == "model_not_configured"
    assert result["assessment"]["assessment"] == "inconclusive"
    assert result["explanation"]["generation_method"] in (
        "deterministic_rule_based",
        "unavailable",
    )
    assert result["report"] is not None


def _write_bilstm_checkpoint(models_dir: Path) -> None:
    """Persist a tiny, test-only EfficientNet-BiLSTM checkpoint + manifest."""
    from app.models.video.efficientnet_bilstm import EfficientNetBiLSTMModel

    net = EfficientNetBiLSTMModel(
        num_classes=3,
        feature_dim=1280,
        projection_dim=32,
        lstm_hidden_size=32,
        lstm_layers=1,
        bidirectional=False,
        dropout=0.0,
    )
    with torch.no_grad():
        net.classifier[1].weight.zero_()
        net.classifier[1].bias.copy_(torch.tensor([6.0, 0.0, 0.0]))

    target = models_dir / "efficientnet_bilstm"
    target.mkdir(parents=True, exist_ok=True)
    ckpt = target / "model.safetensors"
    save_file({k: v.contiguous() for k, v in net.state_dict().items()}, str(ckpt))
    sha = hashlib.sha256(ckpt.read_bytes()).hexdigest()

    manifest = {
        "model_id": "efficientnet_bilstm",
        "display_name": "EfficientNet-B0 + BiLSTM (Test)",
        "architecture": "efficientnet_bilstm",
        "model_version": "test-1.0",
        "checkpoint_filename": "model.safetensors",
        "sha256": sha,
        "class_to_index": {"authentic": 0, "deepfake": 1, "ai_generated": 2},
        "input_size": [64, 64],
        "sequence_length": 4,
        "frame_stride": 1,
        "projection_dimension": 32,
        "lstm_hidden_size": 32,
        "lstm_layers": 1,
        "bidirectional": False,
        "feature_dimension": 1280,
        "dropout": 0.0,
        "explainability_supported": True,
        "explainability_target_name": "features[-1]",
        "decision_thresholds": {"min_class_score": 0.5, "min_class_margin": 0.1},
    }
    (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_detection_with_synthetic_checkpoint(video_client, video_env):
    _write_bilstm_checkpoint(video_env["models_dir"])
    import app.models.video.registry as vreg

    vreg._video_registry_singleton = None

    ready = [
        m
        for m in video_client.get("/api/video/models").json()["models"]
        if m["model_id"] == "efficientnet_bilstm"
    ][0]
    assert ready["status"] == "ready"

    up = _upload(video_client, video_env["video_path"]).json()
    acc = video_client.post(
        "/api/video/analyze",
        json={
            "video_id": up["video_id"],
            "model_id": "efficientnet_bilstm",
            "frame_count": 4,
            "max_clips": 1,
            "enable_explainability": False,
            "enable_forensics": False,
            "enable_llm": False,
        },
    )
    assert acc.status_code == 202

    result = _wait(video_client, acc.json()["investigation_id"])
    det = result["detection"]
    assert det["status"] == "completed"
    assert det["predicted_class"] == "authentic"
    assert abs(sum(det["class_probabilities"].values()) - 1.0) < 1e-4
    assert det["analyzed_clips"] >= 1


def test_cancel_video_investigation(video_client, video_env):
    from app.database.entities import VideoInvestigationRecord

    up = _upload(video_client, video_env["video_path"]).json()
    inv_id = "vinv_test_cancel"
    with video_env["session"]() as db:
        db.add(
            VideoInvestigationRecord(
                id=inv_id,
                video_id=up["video_id"],
                model_id="efficientnet_bilstm",
                media_type="video",
                status="running",
            )
        )
        db.commit()

    res = video_client.post(f"/api/video/investigations/{inv_id}/cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    detail = video_client.get(f"/api/video/investigations/{inv_id}").json()
    assert detail["status"] == "cancelled"

    assert video_client.post("/api/video/investigations/vinv_unknown/cancel").status_code == 404
