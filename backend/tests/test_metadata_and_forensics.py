from __future__ import annotations

from datetime import datetime, timezone

from app.services.c2pa_verifier import _parse_c2pa_manifest_store
from tests.conftest import make_jpeg_bytes, make_png_bytes


def test_c2pa_valid_and_invalid_fixtures():
    now = datetime.now(timezone.utc)
    lims = ["test limitation"]

    valid_trusted_store = {
        "active_manifest": "urn:uuid:1",
        "manifests": {
            "urn:uuid:1": {
                "signature_info": {"issuer": "Adobe Inc.", "common_name": "Test Signer", "time": "2026-01-01T00:00:00Z"},
                "assertions": [{"label": "c2pa.actions", "data": {"actions": [{"action": "c2pa.created"}]}}],
                "ingredients": [],
            }
        },
        "validation_status": [],
        "validation_results": {"activeManifest": {"success": ["signingCredential.trusted"]}},
    }
    res_valid = _parse_c2pa_manifest_store(valid_trusted_store, "c2pa-python 0.39.1", now, lims)
    assert res_valid.manifest_status == "valid_trusted"
    assert res_valid.signature_status == "verified"
    assert "c2pa.created" in res_valid.declared_actions

    invalid_store = {
        "active_manifest": "urn:uuid:2",
        "manifests": {"urn:uuid:2": {}},
        "validation_status": [{"code": "assertion.dataHash.mismatch", "explanation": "Hash mismatch", "passed": False}],
    }
    res_invalid = _parse_c2pa_manifest_store(invalid_store, "c2pa-python 0.39.1", now, lims)
    assert res_invalid.manifest_status == "invalid_credentials"
    assert res_invalid.signature_status == "invalid"
    assert len(res_invalid.validation_errors) >= 1


def test_metadata_extraction_with_and_without_exif(client):
    jpg = make_jpeg_bytes(128, 96, with_exif=True)
    up1 = client.post("/api/upload", files={"file": ("cam.jpg", jpg, "image/jpeg")}).json()
    m1 = client.post("/api/metadata", json={"image_id": up1["image_id"]}).json()
    assert m1["exif"]["Make"] == "TestCameraMaker"
    assert m1["exif"]["Model"] == "TestModelX"
    assert m1["provenance"]["manifest_status"] in ("manifest_not_found", "verification_unavailable")

    png = make_png_bytes(100, 100)
    up2 = client.post("/api/upload", files={"file": ("clean.png", png, "image/png")}).json()
    m2 = client.get(f"/api/images/{up2['image_id']}/metadata").json()
    assert m2["exif"] == {}
    assert "does not establish" in (m2["notice"] or "")


def test_forensics_fft_compression_and_statistics(client):
    png = make_png_bytes(128, 128)
    up = client.post("/api/upload", files={"file": ("sample.png", png, "image/png")}).json()
    res = client.post("/api/forensics", json={"image_id": up["image_id"]})
    assert res.status_code == 200
    data = res.json()

    f_stats = data["frequency_statistics"]
    ratio_sum = (
        f_stats["low_frequency_energy_ratio"]
        + f_stats["mid_frequency_energy_ratio"]
        + f_stats["high_frequency_energy_ratio"]
    )
    assert abs(ratio_sum - 1.0) < 0.01
    assert data["compression_analysis"]["supported"] is False
    assert data["image_statistics"]["mean_intensity"] >= 0
    assert data["artifacts"]["fft_artifact_id"] is not None
