from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image
from safetensors.torch import save_file

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def test_env(tmp_path, monkeypatch):
    storage_dir = tmp_path / "storage"
    ckpt_dir = tmp_path / "checkpoints"
    db_path = tmp_path / "test_aiguard.db"

    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("CHECKPOINT_DIR", str(ckpt_dir))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("MODEL_DEVICE", "cpu")
    monkeypatch.setenv("LLM_PROVIDER", "disabled")
    monkeypatch.setenv("MAX_UPLOAD_MB", "5")
    monkeypatch.setenv("MAX_IMAGE_PIXELS", "2000000")
    # Cascade routing is exercised by its own dedicated unit tests; keep the
    # existing single-model agent/API tests deterministic here.
    monkeypatch.setenv("ENABLE_CASCADE_DETECTION", "false")

    # Reset singletons before importing/creating app
    import app.config as cfg_mod
    import app.database.connection as db_conn
    import app.models.registry as reg_mod

    cfg_mod.get_settings.cache_clear()
    reg_mod._registry_singleton = None

    settings = cfg_mod.get_settings()
    settings.ensure_directories()

    # Rebind SQLAlchemy engine to the isolated test SQLite DB
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker

    eng = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(eng, "connect")
    def _pragma(conn, _):
        c = conn.cursor()
        c.execute("PRAGMA foreign_keys=ON;")
        c.close()

    db_conn.engine = eng
    db_conn.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    # Ensure agent modules rebind SessionLocal as well
    import app.agents.detection_agent as da
    import app.agents.explainability_agent as ea
    import app.agents.forensic_agent as fa
    import app.agents.graph as gr
    import app.agents.metadata_agent as ma
    import app.agents.report_agent as ra
    import app.api.analysis as ana_api

    for mod in (da, ea, fa, gr, ma, ra, ana_api):
        mod.SessionLocal = db_conn.SessionLocal

    db_conn.init_db()
    return {
        "storage_dir": storage_dir,
        "ckpt_dir": ckpt_dir,
        "settings": settings,
    }


@pytest.fixture()
def client(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


def make_png_bytes(width: int = 128, height: int = 96, color=(80, 140, 210)) -> bytes:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_jpeg_bytes(width: int = 128, height: int = 96, with_exif: bool = True) -> bytes:
    img = Image.new("RGB", (width, height), (120, 90, 180))
    buf = io.BytesIO()
    if with_exif:
        exif = img.getexif()
        exif[271] = "TestCameraMaker"
        exif[272] = "TestModelX"
        exif[305] = "AIGuardTest"
        img.save(buf, format="JPEG", quality=90, exif=exif)
    else:
        img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def create_test_efficientnet_checkpoint(ckpt_root: Path, bias_ai: float = 4.0) -> Path:
    """Create a test-only EfficientNet-B0 safetensors checkpoint + manifest in tmp_path."""
    from torchvision.models import efficientnet_b0
    import torch.nn as nn

    target_dir = ckpt_root / "efficientnet"
    target_dir.mkdir(parents=True, exist_ok=True)
    net = efficientnet_b0(weights=None)
    net.classifier[1] = nn.Linear(net.classifier[1].in_features, 2)
    with torch.no_grad():
        net.classifier[1].weight.zero_()
        net.classifier[1].bias[0] = -bias_ai
        net.classifier[1].bias[1] = bias_ai

    ckpt_path = target_dir / "test_effnet.safetensors"
    save_file({k: v.contiguous() for k, v in net.state_dict().items()}, str(ckpt_path))
    sha = hashlib.sha256(ckpt_path.read_bytes()).hexdigest()

    manifest = {
        "model_id": "efficientnet_b0",
        "display_name": "EfficientNet-B0 (Test Fixture)",
        "architecture": "efficientnet_b0",
        "model_version": "test-1.0",
        "class_to_idx": {"authentic": 0, "ai_generated": 1},
        "input_size": [224, 224],
        "resize_strategy": "resize",
        "normalization_mean": [0.485, 0.456, 0.406],
        "normalization_std": [0.229, 0.224, 0.225],
        "checkpoint_filename": "test_effnet.safetensors",
        "sha256": sha,
        "calibration_temperature": None,
        "decision_thresholds": {"authentic": 0.25, "ai_generated": 0.75},
    }
    (target_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return target_dir
