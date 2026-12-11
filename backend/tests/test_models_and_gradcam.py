from __future__ import annotations

import json

from PIL import Image

from tests.conftest import create_test_efficientnet_checkpoint, make_png_bytes


def test_model_registry_missing_and_invalid_checkpoint(client, test_env):
    models_resp = client.get("/api/models")
    assert models_resp.status_code == 200
    models = models_resp.json()
    assert len(models) == 3
    assert all(m["status"] == "model_not_configured" for m in models)

    # Create invalid class mapping manifest
    eff_dir = create_test_efficientnet_checkpoint(test_env["ckpt_dir"])
    manifest_p = eff_dir / "manifest.json"
    m = json.loads(manifest_p.read_text())
    m["class_to_idx"] = {"authentic": 1, "ai_generated": 0}
    manifest_p.write_text(json.dumps(m))

    refreshed = client.post("/api/models/refresh").json()
    eff = next(x for x in refreshed if x["model_id"] == "efficientnet_b0")
    assert eff["status"] == "invalid_checkpoint"


def test_inference_thresholds_and_gradcam_alignment(client, test_env):
    create_test_efficientnet_checkpoint(test_env["ckpt_dir"], bias_ai=4.0)
    client.post("/api/models/refresh")

    raw = make_png_bytes(160, 110)
    up = client.post("/api/upload", files={"file": ("probe.png", raw, "image/png")}).json()

    det_resp = client.post("/api/detect", json={"image_id": up["image_id"], "model_id": "efficientnet_b0"})
    assert det_resp.status_code == 200
    det = det_resp.json()
    assert det["status"] == "completed"
    assert det["prediction"] == "likely_ai_generated"
    assert abs((det["ai_probability"] + det["authentic_probability"]) - 1.0) < 1e-4

    # Direct Grad-CAM check for spatial alignment
    from app.database.connection import SessionLocal
    from app.database.entities import ImageRecord
    from app.services.gradcam import generate_gradcam_artifacts

    with SessionLocal() as db:
        img_rec = db.get(ImageRecord, up["image_id"])
        gcam = generate_gradcam_artifacts(
            image=img_rec,
            model_id="efficientnet_b0",
            analysis_id=None,
            db=db,
            settings=test_env["settings"],
        )
    assert gcam.status == "completed", gcam.error
    assert gcam.original_dimensions == [160, 110]

    hm_bytes = client.get(gcam.heatmap_url).content
    import io

    with Image.open(io.BytesIO(hm_bytes)) as hm_img:
        assert hm_img.size == (160, 110)


def test_convnext_vit_architectures_and_temperature_calibration(tmp_path):
    import hashlib
    import torch
    import torch.nn as nn
    from safetensors.torch import save_file
    from torchvision.models import convnext_tiny, vit_b_16
    from app.models.convnext import ConvNeXtTinyDetector
    from app.models.vit import ViTB16Detector

    # 1. ConvNeXt-Tiny with temperature calibration
    cnx_dir = tmp_path / "convnext"
    cnx_dir.mkdir(parents=True)
    cnx = convnext_tiny(weights=None)
    cnx.classifier[2] = nn.Linear(cnx.classifier[2].in_features, 2)
    cnx_ckpt = cnx_dir / "cnx.safetensors"
    save_file({k: v.contiguous() for k, v in cnx.state_dict().items()}, str(cnx_ckpt))
    (cnx_dir / "manifest.json").write_text(
        json.dumps(
            {
                "model_id": "convnext_tiny",
                "display_name": "ConvNeXt Test",
                "architecture": "convnext_tiny",
                "model_version": "1.0",
                "class_to_idx": {"authentic": 0, "ai_generated": 1},
                "checkpoint_filename": "cnx.safetensors",
                "sha256": hashlib.sha256(cnx_ckpt.read_bytes()).hexdigest(),
                "calibration_temperature": 1.8,
            }
        )
    )
    cnx_det = ConvNeXtTinyDetector(cnx_dir, torch.device("cpu"))
    assert cnx_det.status == "ready"
    x = torch.randn(1, 3, 224, 224)
    preds = cnx_det.predict(x)
    assert "temperature_scaled" in preds["calibration_status"]
    cam_cnx = cnx_det.generate_explanation_map(x, target_class_idx=1)
    assert cam_cnx is not None and cam_cnx.ndim == 2

    # 2. ViT-B/16 with spatial token reshape Grad-CAM
    vit_dir = tmp_path / "vit"
    vit_dir.mkdir(parents=True)
    vit = vit_b_16(weights=None)
    vit.heads.head = nn.Linear(vit.heads.head.in_features, 2)
    vit_ckpt = vit_dir / "vit.safetensors"
    save_file({k: v.contiguous() for k, v in vit.state_dict().items()}, str(vit_ckpt))
    (vit_dir / "manifest.json").write_text(
        json.dumps(
            {
                "model_id": "vit_b_16",
                "display_name": "ViT Test",
                "architecture": "vit_b_16",
                "model_version": "1.0",
                "class_to_idx": {"authentic": 0, "ai_generated": 1},
                "checkpoint_filename": "vit.safetensors",
                "sha256": hashlib.sha256(vit_ckpt.read_bytes()).hexdigest(),
            }
        )
    )
    vit_det = ViTB16Detector(vit_dir, torch.device("cpu"))
    assert vit_det.status == "ready"
    cam_vit = vit_det.generate_explanation_map(x, target_class_idx=1)
    assert cam_vit is not None and cam_vit.shape == (14, 14)
