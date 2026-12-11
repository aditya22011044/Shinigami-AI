from __future__ import annotations

from tests.conftest import make_png_bytes


def test_enhancement_preview_apply_and_parent_relationship(client):
    raw = make_png_bytes(200, 150)
    up = client.post("/api/upload", files={"file": ("orig.png", raw, "image/png")}).json()

    prev = client.post(
        "/api/enhance/preview",
        json={
            "image_id": up["image_id"],
            "sharpening_algorithm": "unsharp_mask",
            "sharpening_amount": 120,
            "radius": 1.5,
            "threshold": 3,
            "brightness": 110,
            "contrast": 105,
            "noise_reduction": 10,
        },
    )
    assert prev.status_code == 200
    assert prev.json()["preview_data_url"].startswith("data:image/png;base64,")

    applied = client.post(
        "/api/enhance",
        json={
            "image_id": up["image_id"],
            "sharpening_algorithm": "gaussian",
            "sharpening_amount": 80,
            "radius": 1.2,
            "threshold": 2,
            "brightness": 100,
            "contrast": 100,
            "noise_reduction": 0,
            "resize_width": 100,
            "preserve_aspect_ratio": True,
        },
    )
    assert applied.status_code == 200
    data = applied.json()
    assert data["parent_image_id"] == up["image_id"]
    assert data["width"] == 100
    assert data["height"] == 75

    # Original image cannot be deleted while referenced by enhancement
    del_orig = client.delete(f"/api/images/{up['image_id']}")
    assert del_orig.status_code == 409
