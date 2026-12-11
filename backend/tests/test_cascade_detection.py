from __future__ import annotations

from types import SimpleNamespace

from app.schemas.analysis import DetectionResultSchema
import app.services.inference as inference


class _FakeDetector:
    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self.device = "cpu"


class _FakeRegistry:
    device = "cpu"

    def __init__(self, available: set[str]) -> None:
        self._available = available

    def get(self, model_id: str):
        return _FakeDetector(model_id) if model_id in self._available else None


def _result(model_id: str, prediction: str, ai_prob: float) -> DetectionResultSchema:
    return DetectionResultSchema(
        status="completed",
        model_id=model_id,
        model_name=f"{model_id} display",
        prediction=prediction,
        detection_mode="single_model",
        ai_probability=ai_prob,
        authentic_probability=round(1.0 - ai_prob, 6),
    )


def _settings(gate_id: str = "convnext_tiny", modern_id: str = "modern_ai") -> SimpleNamespace:
    return SimpleNamespace(
        GAN_GATE_MODEL=gate_id,
        MODERN_AI_MODEL=modern_id,
        AUTHENTIC_THRESHOLD=0.25,
        AI_GENERATED_THRESHOLD=0.75,
        ENABLE_CASCADE_DETECTION=True,
    )


def test_cascade_gan_gate_hit_reports_gan_and_skips_modern(monkeypatch):
    calls: list[str] = []

    def fake_single(image, detector, auth_th, ai_th, settings):
        calls.append(detector.model_id)
        if detector.model_id == "convnext_tiny":
            return _result("convnext_tiny", "likely_ai_generated", 0.99)
        return _result(detector.model_id, "likely_authentic", 0.01)

    monkeypatch.setattr(inference, "_run_single_detector", fake_single)

    out = inference.run_detection_inference(
        image=None,
        registry=_FakeRegistry({"convnext_tiny", "modern_ai"}),
        settings=_settings(),
        use_cascade=True,
    )

    assert out.status == "completed"
    assert out.detection_mode == "cascade"
    assert out.generator_family == "gan"
    assert out.model_id == "convnext_tiny"
    assert "GAN" in (out.generator_attribution or "")
    assert calls == ["convnext_tiny"]  # modern stage must be skipped
    assert len(out.cascade_stages) == 1
    assert out.cascade_stages[0]["stage"] == "gan_gate"


def test_cascade_gate_authentic_then_modern_detector_hit(monkeypatch):
    calls: list[str] = []

    def fake_single(image, detector, auth_th, ai_th, settings):
        calls.append(detector.model_id)
        if detector.model_id == "modern_ai":
            return _result("modern_ai", "likely_ai_generated", 0.98)
        return _result(detector.model_id, "likely_authentic", 0.01)

    monkeypatch.setattr(inference, "_run_single_detector", fake_single)
    monkeypatch.setattr(
        inference, "_attribute_generator", lambda image, settings: ("Midjourney", [])
    )

    out = inference.run_detection_inference(
        image=None,
        registry=_FakeRegistry({"convnext_tiny", "modern_ai"}),
        settings=_settings(),
        use_cascade=True,
    )

    assert out.detection_mode == "cascade"
    assert out.generator_family == "modern_ai"
    assert out.model_id == "modern_ai"
    assert out.prediction == "likely_ai_generated"
    assert "Midjourney" in (out.generator_attribution or "")
    assert calls == ["convnext_tiny", "modern_ai"]
    assert len(out.cascade_stages) == 2
    assert [s["stage"] for s in out.cascade_stages] == ["gan_gate", "modern_ai"]


def test_cascade_both_authentic_reports_real(monkeypatch):
    monkeypatch.setattr(
        inference,
        "_run_single_detector",
        lambda image, detector, auth_th, ai_th, settings: _result(
            detector.model_id, "likely_authentic", 0.02
        ),
    )

    out = inference.run_detection_inference(
        image=None,
        registry=_FakeRegistry({"convnext_tiny", "modern_ai"}),
        settings=_settings(),
        use_cascade=True,
    )

    assert out.detection_mode == "cascade"
    assert out.generator_family == "real"
    assert out.prediction == "likely_authentic"
    assert len(out.cascade_stages) == 2


def test_cascade_gate_unavailable_falls_through_to_modern(monkeypatch):
    monkeypatch.setattr(
        inference,
        "_run_single_detector",
        lambda image, detector, auth_th, ai_th, settings: _result(
            detector.model_id, "likely_ai_generated", 0.9
        ),
    )
    monkeypatch.setattr(
        inference, "_attribute_generator", lambda image, settings: (None, ["no metadata"])
    )

    out = inference.run_detection_inference(
        image=None,
        registry=_FakeRegistry({"modern_ai"}),  # GAN gate not configured
        settings=_settings(),
        use_cascade=True,
    )

    assert out.detection_mode == "cascade"
    assert out.generator_family == "modern_ai"
    assert out.model_id == "modern_ai"


def test_single_model_mode_is_used_when_cascade_disabled(monkeypatch):
    monkeypatch.setattr(
        inference,
        "_run_single_detector",
        lambda image, detector, auth_th, ai_th, settings: _result(
            detector.model_id, "likely_ai_generated", 0.9
        ),
    )

    out = inference.run_detection_inference(
        image=None,
        model_id="efficientnet_b0",
        registry=_FakeRegistry({"efficientnet_b0"}),
        settings=_settings(),
        use_cascade=False,
    )

    assert out.detection_mode == "single_model"
    assert out.model_id == "efficientnet_b0"
    assert out.cascade_stages == []
