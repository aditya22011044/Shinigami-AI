from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


VideoClassLabel = Literal["authentic", "deepfake", "ai_generated"]
VideoModelStatus = Literal[
    "ready",
    "loading",
    "model_not_configured",
    "invalid_checkpoint",
    "unsupported_configuration",
    "model_error",
]
VideoAssessmentLabel = Literal[
    "likely_authentic",
    "likely_deepfake",
    "likely_ai_generated",
    "likely_facially_manipulated",
    "inconclusive",
    "inconclusive_review_recommended",
]


# ---------------------------------------------------------------------------
# Video asset / upload
# ---------------------------------------------------------------------------


class VideoUploadResponse(BaseModel):
    video_id: str
    original_filename: str
    file_format: str
    mime_type: str
    file_size: int
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None
    fps: Optional[float] = None
    frame_count: Optional[int] = None
    codec: Optional[str] = None
    sha256: str
    validation_status: str = "valid"
    preview_filename: Optional[str] = None
    thumbnail_filename: Optional[str] = None
    stream_url: Optional[str] = None
    created_at: datetime
    warnings: list[str] = Field(default_factory=list)


class VideoDetailResponse(VideoUploadResponse):
    metadata: Optional[dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Video model registry
# ---------------------------------------------------------------------------


class VideoModelInfoResponse(BaseModel):
    model_id: str
    display_name: str
    media_type: str = "video"
    architecture: str
    model_version: str
    status: VideoModelStatus
    checkpoint_available: bool
    checkpoint_sha256: Optional[str] = None
    supported_classes: list[str] = Field(default_factory=list)
    class_to_index: dict[str, int] = Field(default_factory=dict)
    input_size: list[int] = Field(default_factory=lambda: [224, 224])
    required_frame_count: int = 16
    sampling_strategy: str = "temporal_clips"
    frame_stride: int = 2
    normalization_mean: list[float] = Field(default_factory=lambda: [0.485, 0.456, 0.406])
    normalization_std: list[float] = Field(default_factory=lambda: [0.229, 0.224, 0.225])
    feature_dimension: Optional[int] = None
    aggregation: str = "mean_logits"
    calibration_status: str = "not_fitted"
    decision_thresholds: dict[str, float] = Field(default_factory=dict)
    dataset_info: Optional[dict[str, Any]] = None
    evaluation_metrics: Optional[dict[str, Any]] = None
    explainability_supported: bool = False
    explainability_method: Optional[str] = None
    device: str = "cpu"
    limitations: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None


class VideoModelsListResponse(BaseModel):
    models: list[VideoModelInfoResponse]
    default_model: str
    registry_status: str


class VideoModelSelectRequest(BaseModel):
    model_id: str


# ---------------------------------------------------------------------------
# Video analysis request / detection
# ---------------------------------------------------------------------------


class VideoAnalyzeRequest(BaseModel):
    video_id: str
    model_id: Optional[str] = None
    enable_explainability: bool = True
    enable_forensics: bool = True
    enable_llm: bool = True
    max_clips: Optional[int] = None
    frame_count: Optional[int] = None


class VideoAnalyzeAcceptedResponse(BaseModel):
    investigation_id: str
    status: str
    events_url: str
    result_url: str


class VideoClipPredictionSchema(BaseModel):
    clip_index: int
    start_timestamp: Optional[float] = None
    end_timestamp: Optional[float] = None
    probabilities: dict[str, float] = Field(default_factory=dict)
    predicted_class: Optional[str] = None
    valid_frame_count: int = 0
    frame_count: int = 0


class VideoDetectionResultSchema(BaseModel):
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
    media_type: str = "video"
    predicted_class: Optional[str] = None
    class_probabilities: dict[str, float] = Field(default_factory=dict)
    final_assessment: Optional[str] = None
    calibration_status: str = "not_fitted"
    thresholds: dict[str, float] = Field(default_factory=dict)
    sampled_frames: int = 0
    analyzed_clips: int = 0
    valid_coverage: float = 0.0
    inference_device: str = "cpu"
    inference_duration_ms: Optional[int] = None
    top_class_score: Optional[float] = None
    class_margin: Optional[float] = None
    timeline_available: bool = False
    explainability_available: bool = False
    clip_predictions: list[VideoClipPredictionSchema] = Field(default_factory=list)
    dataset_info: Optional[dict[str, Any]] = None
    evaluation_metrics: Optional[dict[str, Any]] = None
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class VideoTimelinePointSchema(BaseModel):
    clip_index: int
    timestamp: float
    end_timestamp: float
    probabilities: dict[str, float] = Field(default_factory=dict)


class VideoTimelineSchema(BaseModel):
    available: bool = False
    points: list[VideoTimelinePointSchema] = Field(default_factory=list)
    unanalyzed_regions: list[list[float]] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Frames / explainability
# ---------------------------------------------------------------------------


class VideoFrameExplainabilitySchema(BaseModel):
    frame_index: int
    timestamp: Optional[float] = None
    target_class: Optional[str] = None
    target_layer: Optional[str] = None
    heatmap_url: Optional[str] = None
    overlay_url: Optional[str] = None


class VideoFrameSchema(BaseModel):
    frame_id: str
    frame_index: int
    timestamp: Optional[float] = None
    clip_index: Optional[int] = None
    url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    face_detected: bool = False
    face_confidence: Optional[float] = None
    explainability_available: bool = False
    explainability: Optional[VideoFrameExplainabilitySchema] = None


class VideoExplainabilitySchema(BaseModel):
    status: Literal["completed", "skipped", "unavailable", "failed", "pending"] = "pending"
    method: str = "Grad-CAM"
    target_layer: Optional[str] = None
    available_frames: int = 0
    frames: list[VideoFrameExplainabilitySchema] = Field(default_factory=list)
    temporal_occlusion: Optional[dict[str, Any]] = None
    limitations: list[str] = Field(default_factory=list)
    warning_banner: str = (
        "Highlighted regions and temporal segments indicate model influence or sensitivity. "
        "They do not independently establish that the corresponding content was manipulated or AI-generated."
    )
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Metadata / provenance
# ---------------------------------------------------------------------------


class VideoMetadataSchema(BaseModel):
    container_format: Optional[str] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    frame_rate: Optional[float] = None
    avg_frame_rate: Optional[float] = None
    frame_count: Optional[int] = None
    bitrate: Optional[int] = None
    pixel_format: Optional[str] = None
    color_space: Optional[str] = None
    color_range: Optional[str] = None
    aspect_ratio: Optional[str] = None
    rotation: Optional[int] = None
    creation_time: Optional[str] = None
    modification_time: Optional[str] = None
    encoder: Optional[str] = None
    encoding_software: Optional[str] = None
    video_stream_count: int = 0
    audio_stream_count: int = 0
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None
    file_size: Optional[int] = None
    sha256: Optional[str] = None
    extraction_method: str = "unavailable"
    fields_unavailable: list[str] = Field(default_factory=list)
    raw: Optional[dict[str, Any]] = None
    warnings: list[str] = Field(default_factory=list)


class VideoProvenanceSchema(BaseModel):
    manifest_status: str = "verification_unavailable"
    signature_valid: Optional[bool] = None
    asset_binding: Optional[str] = None
    trust_status: Optional[str] = None
    declared_actions: list[str] = Field(default_factory=list)
    signer: Optional[str] = None
    verifier: Optional[str] = None
    errors: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Forensics
# ---------------------------------------------------------------------------


class VideoForensicSectionSchema(BaseModel):
    status: str = "unavailable"
    summary: str = ""
    measurements: dict[str, Any] = Field(default_factory=dict)
    artifacts: dict[str, Optional[str]] = Field(default_factory=dict)
    heuristic_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class VideoForensicsSchema(BaseModel):
    temporal_consistency: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    optical_flow: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    facial_consistency: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    frequency_domain: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    compression: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    quality: VideoForensicSectionSchema = Field(default_factory=VideoForensicSectionSchema)
    limitations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Evidence / agents / assessment
# ---------------------------------------------------------------------------


class VideoEvidenceItemSchema(BaseModel):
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
    time_range: Optional[list[float]] = None
    timestamp: datetime


class VideoAgentExecutionSchema(BaseModel):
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


class VideoAssessmentSchema(BaseModel):
    assessment: VideoAssessmentLabel
    display_label: str
    requires_review: bool = False
    rationale: str
    supporting_evidence: list[VideoEvidenceItemSchema] = Field(default_factory=list)
    conflicting_evidence: list[VideoEvidenceItemSchema] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class VideoExplanationSchema(BaseModel):
    status: Literal["completed", "fallback", "skipped", "failed", "pending"] = "pending"
    generation_method: Literal["llm", "deterministic_rule_based", "unavailable"] = "unavailable"
    provider: Optional[str] = None
    model: Optional[str] = None
    executive_summary: str = ""
    evidence_references: list[str] = Field(default_factory=list)
    sections: dict[str, str] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class VideoReportSummarySchema(BaseModel):
    report_id: Optional[str] = None
    pdf_available: bool = False
    json_available: bool = False
    pdf_url: Optional[str] = None
    json_url: Optional[str] = None


class VideoFullInvestigationResponse(BaseModel):
    investigation_id: str
    video_id: str
    media_type: str = "video"
    model_id: str
    model_version: Optional[str] = None
    status: Literal["pending", "running", "completed", "partial", "failed", "cancelled"]
    created_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    video_info: Optional[dict[str, Any]] = None
    detection: Optional[VideoDetectionResultSchema] = None
    timeline: Optional[VideoTimelineSchema] = None
    frames: list[VideoFrameSchema] = Field(default_factory=list)
    metadata: Optional[VideoMetadataSchema] = None
    provenance: Optional[VideoProvenanceSchema] = None
    forensics: Optional[VideoForensicsSchema] = None
    explainability: Optional[VideoExplainabilitySchema] = None
    agent_executions: list[VideoAgentExecutionSchema] = Field(default_factory=list)
    evidence_items: list[VideoEvidenceItemSchema] = Field(default_factory=list)
    assessment: Optional[VideoAssessmentSchema] = None
    explanation: Optional[VideoExplanationSchema] = None
    report: Optional[VideoReportSummarySchema] = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class VideoWorkflowEventSchema(BaseModel):
    event_id: str
    investigation_id: str
    event_type: str
    agent_id: Optional[str] = None
    status: str
    timestamp: datetime
    message: str
    duration_ms: Optional[int] = None
    output_summary: Optional[str] = None


# ---------------------------------------------------------------------------
# History / dashboard
# ---------------------------------------------------------------------------


class VideoHistoryItemSchema(BaseModel):
    investigation_id: str
    video_id: str
    original_filename: str
    media_type: str = "video"
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    predicted_class: Optional[str] = None
    final_assessment: Optional[str] = None
    model_id: str
    status: str
    created_at: datetime
    thumbnail_filename: Optional[str] = None


class VideoHistoryListResponse(BaseModel):
    items: list[VideoHistoryItemSchema]
    total: int
    page: int
    page_size: int
    total_pages: int


class VideoDashboardResponse(BaseModel):
    total_videos_analyzed: int = 0
    likely_authentic: int = 0
    likely_deepfake: int = 0
    likely_ai_generated: int = 0
    inconclusive: int = 0
    videos_analyzed: int = 0
    recent_investigations: list[VideoHistoryItemSchema] = Field(default_factory=list)
    model_status: list[VideoModelInfoResponse] = Field(default_factory=list)
    classification_distribution: dict[str, int] = Field(default_factory=dict)


class VideoSettingsSchema(BaseModel):
    enabled: bool = True
    default_model: str = "efficientnet_bilstm"
    max_upload_mb: int = 100
    max_duration_seconds: int = 120
    max_pixels: int = 2_073_600
    clip_length: int = 16
    frame_stride: int = 2
    sampling_strategy: str = "temporal_clips"
    max_sampled_frames: int = 256
    max_clips: int = 16
    min_class_score: float = 0.75
    min_class_margin: float = 0.15
    decisive_class_score: float = 0.70
    min_valid_coverage: float = 0.6
    enable_optical_flow: bool = True
    enable_face_tracking: bool = False
    enable_fft: bool = True
    enable_temporal_consistency: bool = True
    enable_gradcam: bool = True
    max_explanation_frames: int = 8
    overlay_opacity: float = 0.6
    enable_temporal_occlusion: bool = False
    local_only: bool = True
    allow_external_frame_analysis: bool = False
