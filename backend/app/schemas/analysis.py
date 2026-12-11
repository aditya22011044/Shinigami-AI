from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    image_id: str
    model_id: Optional[str] = None
    image_variant: Literal["original", "enhanced"] = "original"
    enable_explainability: bool = True
    enable_forensics: bool = True
    enable_llm: bool = True
    colormap: str = "inferno"
    target_class: Literal["ai_generated", "authentic"] = "ai_generated"


class DetectRequest(BaseModel):
    image_id: str
    model_id: Optional[str] = None


class AnalyzeAcceptedResponse(BaseModel):
    analysis_id: str
    status: str
    events_url: str
    result_url: str


class DetectionResultSchema(BaseModel):
    status: Literal[
        "completed",
        "model_not_configured",
        "invalid_checkpoint",
        "unsupported_configuration",
        "failed",
        "pending",
    ]
    model_id: str
    model_name: str
    model_version: Optional[str] = None
    architecture: Optional[str] = None
    prediction: Optional[Literal["likely_authentic", "likely_ai_generated", "inconclusive"]] = None
    raw_label: Optional[str] = None
    detection_mode: Optional[Literal["cascade", "single_model"]] = None
    generator_family: Optional[Literal["gan", "modern_ai", "real", "unknown"]] = None
    generator_attribution: Optional[str] = None
    cascade_stages: list[dict[str, Any]] = Field(default_factory=list)
    authentic_probability: Optional[float] = None
    ai_probability: Optional[float] = None
    raw_authentic_probability: Optional[float] = None
    raw_ai_probability: Optional[float] = None
    calibration_status: str = "uncalibrated"
    calibration_temperature: Optional[float] = None
    thresholds: dict[str, float] = Field(default_factory=dict)
    inference_duration_ms: Optional[int] = None
    device: str = "cpu"
    input_dimensions: Optional[list[int]] = None
    preprocessing_config: Optional[dict[str, Any]] = None
    dataset_info: Optional[dict[str, Any]] = None
    evaluation_metrics: Optional[dict[str, Any]] = None
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ExplainabilityResultSchema(BaseModel):
    status: Literal["completed", "skipped", "unavailable", "failed", "pending"]
    method: str = "Grad-CAM"
    target_class: Optional[str] = None
    target_layer: Optional[str] = None
    heatmap_artifact_id: Optional[str] = None
    overlay_artifact_id: Optional[str] = None
    heatmap_url: Optional[str] = None
    overlay_url: Optional[str] = None
    original_dimensions: Optional[list[int]] = None
    model_input_dimensions: Optional[list[int]] = None
    colormap: str = "inferno"
    overlay_opacity: float = 0.6
    generation_duration_ms: Optional[int] = None
    influential_regions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    warning_banner: str = (
        "The heatmap represents regions influencing the model prediction. "
        "It does not independently prove that these regions are AI-generated."
    )
    error: Optional[str] = None


class EvidenceItemSchema(BaseModel):
    evidence_id: str
    source_agent: str
    evidence_type: Literal[
        "model_prediction",
        "explainability",
        "file_information",
        "metadata_claim",
        "verified_provenance",
        "forensic_measurement",
        "heuristic_observation",
        "missing_evidence",
        "system_warning",
    ]
    observation: str
    measured_value: Optional[str] = None
    verification_status: str
    interpretation: Optional[str] = None
    limitations: Optional[str] = None
    artifact_reference: Optional[str] = None
    timestamp: datetime


class AgentExecutionSchema(BaseModel):
    agent_id: str
    agent_name: str
    status: Literal["pending", "running", "completed", "skipped", "failed", "requires_review"]
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    task: str
    responsibilities: list[str] = Field(default_factory=list)
    input_summary: Optional[str] = None
    tools_executed: list[str] = Field(default_factory=list)
    output_summary: Optional[str] = None
    evidence_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class LLMOutputSchema(BaseModel):
    executive_summary: str
    classifier_explanation: str
    visual_explanation: str
    metadata_summary: str
    provenance_summary: str
    forensic_summary: str
    supporting_evidence: list[str] = Field(default_factory=list)
    conflicting_evidence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    final_interpretation: str
    recommended_next_steps: list[str] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)


class ExplanationResultSchema(BaseModel):
    status: Literal["completed", "fallback", "skipped", "failed", "pending"]
    generation_method: Literal["llm", "deterministic_rule_based", "unavailable"]
    provider: Optional[str] = None
    model: Optional[str] = None
    executive_summary: str
    evidence_references: list[str] = Field(default_factory=list)
    detailed_sections: Optional[LLMOutputSchema] = None
    warnings: list[str] = Field(default_factory=list)


class AssessmentResultSchema(BaseModel):
    classification: Literal["likely_authentic", "likely_ai_generated", "inconclusive"]
    display_label: str
    requires_review: bool = False
    rationale: str
    supporting_evidence: list[EvidenceItemSchema] = Field(default_factory=list)
    conflicting_evidence: list[EvidenceItemSchema] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ReportSummarySchema(BaseModel):
    report_id: Optional[str] = None
    pdf_available: bool = False
    json_available: bool = False
    pdf_url: Optional[str] = None
    json_url: Optional[str] = None


class WorkflowEventSchema(BaseModel):
    event_id: str
    analysis_id: str
    event_type: str
    agent_id: Optional[str] = None
    status: str
    timestamp: datetime
    message: str
    duration_ms: Optional[int] = None
    output_summary: Optional[str] = None


class FullAnalysisResponse(BaseModel):
    analysis_id: str
    image_id: str
    image_variant: str
    is_demo: bool = False
    status: Literal["pending", "running", "completed", "partial", "failed"]
    created_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    image_info: Optional[dict[str, Any]] = None
    detection: Optional[DetectionResultSchema] = None
    explainability: Optional[ExplainabilityResultSchema] = None
    metadata: Optional[dict[str, Any]] = None
    provenance: Optional[dict[str, Any]] = None
    forensics: Optional[dict[str, Any]] = None
    agent_executions: list[AgentExecutionSchema] = Field(default_factory=list)
    evidence_items: list[EvidenceItemSchema] = Field(default_factory=list)
    assessment: Optional[AssessmentResultSchema] = None
    explanation: Optional[ExplanationResultSchema] = None
    report: Optional[ReportSummarySchema] = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
