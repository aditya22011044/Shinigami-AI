from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


LLMProviderType = Literal[
    "disabled",
    "auto",
    "chain",
    "gemini",
    "openrouter",
    "groq",
    "nvidia",
    "openai",
    "azure_openai",
    "ollama",
]


class SettingsResponse(BaseModel):
    default_model: str
    authentic_threshold: float
    ai_generated_threshold: float
    calibration_status: str
    llm_provider: LLMProviderType
    llm_providers: str = "gemini,openrouter,groq,nvidia"
    llm_model: str
    llm_available: bool
    llm_multimodal_supported: bool
    enable_external_image_sharing: bool
    enable_llm_explanation: bool
    enable_forensic_visualizations: bool
    enable_c2pa_verification: bool
    enable_gradcam: bool
    agent_timeout_seconds: int
    agent_max_retries: int
    enable_demo_mode: bool
    storage_summary: dict[str, Any]


class SettingsUpdateRequest(BaseModel):
    default_model: Optional[str] = None
    authentic_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.49)
    ai_generated_threshold: Optional[float] = Field(default=None, ge=0.51, le=0.95)
    llm_provider: Optional[LLMProviderType] = None
    llm_providers: Optional[str] = None
    llm_model: Optional[str] = None
    enable_external_image_sharing: Optional[bool] = None
    enable_llm_explanation: Optional[bool] = None
    enable_forensic_visualizations: Optional[bool] = None
    enable_c2pa_verification: Optional[bool] = None
    enable_gradcam: Optional[bool] = None
    agent_timeout_seconds: Optional[int] = Field(default=None, ge=5, le=300)
    agent_max_retries: Optional[int] = Field(default=None, ge=0, le=3)
    enable_demo_mode: Optional[bool] = None

    @model_validator(mode="after")
    def validate_thresholds(self):
        if (
            self.authentic_threshold is not None
            and self.ai_generated_threshold is not None
            and self.authentic_threshold >= self.ai_generated_threshold
        ):
            raise ValueError("authentic_threshold must be strictly lower than ai_generated_threshold.")
        return self


class LLMTestResponse(BaseModel):
    success: bool
    provider: str
    model: Optional[str] = None
    latency_ms: Optional[int] = None
    message: str


class HistoryItemSchema(BaseModel):
    analysis_id: str
    image_id: str
    filename: str
    thumbnail_url: Optional[str] = None
    image_variant: str
    final_assessment: Optional[str] = None
    classifier_prediction: Optional[str] = None
    ai_probability: Optional[float] = None
    authentic_probability: Optional[float] = None
    model_id: str
    model_version: Optional[str] = None
    status: str
    requires_review: bool = False
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    report_id: Optional[str] = None
    pdf_available: bool = False
    json_available: bool = False


class HistoryListResponse(BaseModel):
    items: list[HistoryItemSchema]
    total: int
    page: int
    page_size: int
    total_pages: int


class DashboardResponse(BaseModel):
    total_completed: int
    likely_ai_generated: int
    likely_authentic: int
    inconclusive: int
    percentages: dict[str, float]
    period_comparison: Optional[dict[str, Any]] = None
    activity_series: list[dict[str, Any]] = Field(default_factory=list)
    recent_investigations: list[HistoryItemSchema] = Field(default_factory=list)
    system_summary: dict[str, Any] = Field(default_factory=dict)
