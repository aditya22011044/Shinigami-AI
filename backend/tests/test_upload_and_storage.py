from __future__ import annotations

import hashlib
from pathlib import Path

from tests.conftest import make_jpeg_bytes, make_png_bytes


def test_valid_upload_preserves_original_bytes_and_sha256(client, test_env):
    raw = make_png_bytes(160, 120)
    expected_sha = hashlib.sha256(raw).hexdigest()

    resp = client.post("/api/upload", files={"file": ("../evil_name.png", raw, "image/png")})
    assert resp.status_code == 201
    data = resp.json()
    assert data["sha256"] == expected_sha
    assert data["width"] == 160
    assert data["height"] == 120
    assert data["format"] == "PNG"
    assert ".." not in data["filename"]

    # Verify stored bytes are identical to uploaded bytes
    orig_resp = client.get(f"/api/images/{data['image_id']}/original")
    assert orig_resp.status_code == 200
    assert orig_resp.content == raw

    # Delete unreferenced image succeeds
    del_resp = client.delete(f"/api/images/{data['image_id']}")
    assert del_resp.status_code == 200


def test_reject_invalid_signature_and_corrupted_image(client):
    # Spoofed extension with plain text
    r1 = client.post("/api/upload", files={"file": ("fake.jpg", b"not a real jpeg", "image/jpeg")})
    assert r1.status_code == 400

    # Valid PNG magic bytes but truncated/corrupted payload
    r2 = client.post("/api/upload", files={"file": ("bad.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png")})
    assert r2.status_code == 400


def test_reject_oversized_upload_and_dimensions(client):
    too_big = b"\x89PNG\r\n\x1a\n" + b"0" * (6 * 1024 * 1024)
    r1 = client.post("/api/upload", files={"file": ("big.png", too_big, "image/png")})
    assert r1.status_code == 413

    huge_dims = make_png_bytes(2000, 1500)  # 3 MP > 2 MP test limit
    r2 = client.post("/api/upload", files={"file": ("huge.png", huge_dims, "image/png")})
    assert r2.status_code == 400
