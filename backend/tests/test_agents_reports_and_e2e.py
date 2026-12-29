from __future__ import annotations

import time

from app.schemas.analysis import DetectionResultSchema
from app.services.assessment_policy import evaluate_assessment_policy
from app.services.evidence_manager import build_evidence_items
from app.services.llm_provider import _validate_and_filter_llm_output
from tests.conftest import create_test_efficientnet_checkpoint, make_png_bytes


def _wait_for_analysis(client, analysis_id: str, timeout_s: float = 25.0):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        res = client.get(f"/api/analyses/{analysis_id}").json()
        if res["status"] in ("completed", "partial", "failed"):
            return res
        time.sleep(0.2)
    raise TimeoutError(f"Analysis {analysis_id} did not finish in {timeout_s}s")


def test_assessment_policy_and_llm_evidence_filtering():
    det = DetectionResultSchema(
        status="completed",
        model_id="efficientnet_b0",
        model_name="EfficientNet-B0",
        model_version="1.0",
        prediction="likely_ai_generated",
        authentic_probability=0.05,
        ai_probability=0.95,
        thresholds={"authentic": 0.25, "ai_generated": 0.75},
    )
    ev = build_evidence_items(
        image_info={"filename": "x.png", "variant_type": "original", "sha256": "abc"},
        detection=det,
        explainability=None,
        metadata=None,
        provenance={"manifest_status": "valid_trusted", "declared_actions": []},
        forensics=None,
    )
    # Conflict between AI prediction and valid trusted provenance -> inconclusive + review recommended
    assessment = evaluate_assessment_policy(
        image_info={"variant_type": "original"},
        detection=det,
        provenance={"manifest_status": "valid_trusted", "declared_actions": []},
        evidence_items=ev,
    )
    assert assessment.classification == "inconclusive"
    assert assessment.requires_review is True

    # LLM evidence reference filtering rejects hallucinated IDs
    valid_ids = {e.evidence_id for e in ev}
    filtered = _validate_and_filter_llm_output(
        {
            "executive_summary": "Summary",
            "classifier_explanation": "Classifier",
            "visual_explanation": "Visual",
            "metadata_summary": "Meta",
            "provenance_summary": "Prov",
            "forensic_summary": "Forensic",
            "supporting_evidence": [],
            "conflicting_evidence": [],
            "limitations": [],
            "final_interpretation": "Interp",
            "recommended_next_steps": [],
            "evidence_references": ["EV-001", "EV-HALLUCINATED-999"],
        },
        valid_ids,
        "openai",
        "gpt-4o-mini",
    )
    assert "EV-001" in filtered.evidence_references
    assert "EV-HALLUCINATED-999" not in filtered.evidence_references


def test_end_to_end_missing_model_partial_investigation(client):
    raw = make_png_bytes(128, 128)
    up = client.post("/api/upload", files={"file": ("nomodel.png", raw, "image/png")}).json()

    acc = client.post("/api/analyze", json={"image_id": up["image_id"]})
    assert acc.status_code == 202
    analysis_id = acc.json()["analysis_id"]

    res = _wait_for_analysis(client, analysis_id)
    assert res["status"] == "partial"
    assert res["detection"]["status"] == "model_not_configured"
    assert res["explainability"]["status"] == "skipped"
    assert res["assessment"]["classification"] == "inconclusive"
    assert res["explanation"]["generation_method"] == "deterministic_rule_based"
    assert res["report"]["pdf_available"] is True
    assert res["report"]["json_available"] is True

    # Download PDF and JSON reports
    pdf_resp = client.get(res["report"]["pdf_url"])
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    json_resp = client.get(res["report"]["json_url"])
    assert json_resp.status_code == 200

    # History & Dashboard reflect real database record
    hist = client.get("/api/history").json()
    assert hist["total"] == 1
    dash = client.get("/api/dashboard").json()
    assert dash["total_completed"] == 1
    assert dash["inconclusive"] == 1


def test_end_to_end_configured_model_full_workflow_and_delete(client, test_env):
    create_test_efficientnet_checkpoint(test_env["ckpt_dir"], bias_ai=4.0)
    client.post("/api/models/refresh")

    raw = make_png_bytes(128, 96)
    up = client.post("/api/upload", files={"file": ("fullflow.png", raw, "image/png")}).json()

    acc = client.post("/api/agents/investigate", json={"image_id": up["image_id"], "model_id": "efficientnet_b0"})
    assert acc.status_code == 202
    analysis_id = acc.json()["analysis_id"]

    res = _wait_for_analysis(client, analysis_id)
    assert res["status"] == "completed"
    assert res["detection"]["status"] == "completed"
    assert res["detection"]["prediction"] == "likely_ai_generated"
    assert res["explainability"]["status"] == "completed"
    assert res["assessment"]["classification"] == "likely_ai_generated"
    assert len(res["agent_executions"]) == 6

    # SSE endpoint returns completed event history
    sse_resp = client.get(f"/api/analyses/{analysis_id}/events")
    assert sse_resp.status_code == 200
    assert "analysis.completed" in sse_resp.text

    # Safe deletion removes analysis & unreferenced image
    del_resp = client.delete(f"/api/history/{analysis_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert client.get("/api/history").json()["total"] == 0


def test_llm_provider_fallback_chain_order(monkeypatch):
    from app.config import Settings
    from app.services import llm_provider

    s = Settings(
        LLM_PROVIDER="chain",
        LLM_PROVIDERS="gemini,openrouter,groq,nvidia",
        GEMINI_API_KEY="g-key",
        OPENROUTER_API_KEY="or-key",
        GROQ_API_KEY="gr-key",
        NVIDIA_API_KEY="nv-key",
    )
    attempts: list[str] = []

    def fake_single(provider_name, system_prompt, user_prompt, settings, image_path=None):
        attempts.append(provider_name)
        if provider_name in ("gemini", "openrouter"):
            raise RuntimeError(f"{provider_name} down")
        return {"executive_summary": "ok"}, provider_name, "mock-model"

    monkeypatch.setattr(llm_provider, "_call_single_provider_json", fake_single)
    data, used_provider, used_model = llm_provider.call_structured_llm("sys", "usr", s)
    assert attempts == ["gemini", "openrouter", "groq"]
    assert used_provider == "groq"
    assert used_model == "mock-model"
    assert data["executive_summary"] == "ok"
