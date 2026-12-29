// TypeScript mirrors of backend/app/schemas/video.py

export type VideoClassLabel = "authentic" | "deepfake" | "ai_generated";

export type VideoModelStatus =
  | "ready"
  | "loading"
  | "model_not_configured"
  | "invalid_checkpoint"
  | "unsupported_configuration"
  | "model_error";

export type VideoAssessmentLabel =
  | "likely_authentic"
  | "likely_deepfake"
  | "likely_ai_generated"
  | "likely_facially_manipulated"
  | "inconclusive"
  | "inconclusive_review_recommended";

export interface VideoUploadResponse {
  video_id: string;
  original_filename: string;
  file_format: string;
  mime_type: string;
  file_size: number;
  width?: number | null;
  height?: number | null;
  duration?: number | null;
  fps?: number | null;
  frame_count?: number | null;
  codec?: string | null;
  sha256: string;
  validation_status: string;
  preview_filename?: string | null;
  thumbnail_filename?: string | null;
  stream_url?: string | null;
  created_at: string;
  warnings: string[];
}

export interface VideoDetailResponse extends VideoUploadResponse {
  metadata?: Record<string, unknown> | null;
}

export interface VideoModelInfo {
  model_id: string;
  display_name: string;
  media_type: string;
  architecture: string;
  model_version: string;
  status: VideoModelStatus;
  checkpoint_available: boolean;
  checkpoint_sha256?: string | null;
  supported_classes: string[];
  class_to_index: Record<string, number>;
  input_size: number[];
  required_frame_count: number;
  sampling_strategy: string;
  frame_stride: number;
  normalization_mean: number[];
  normalization_std: number[];
  feature_dimension?: number | null;
  aggregation: string;
  calibration_status: string;
  decision_thresholds: Record<string, number>;
  dataset_info?: Record<string, unknown> | null;
  evaluation_metrics?: Record<string, unknown> | null;
  explainability_supported: boolean;
  explainability_method?: string | null;
  device: string;
  limitations: string[];
  error_message?: string | null;
}

export interface VideoModelsListResponse {
  models: VideoModelInfo[];
  default_model: string;
  registry_status: string;
}

export interface VideoClipPrediction {
  clip_index: number;
  start_timestamp?: number | null;
  end_timestamp?: number | null;
  probabilities: Record<string, number>;
  predicted_class?: string | null;
  valid_frame_count: number;
  frame_count: number;
}

export interface VideoDetectionResult {
  status:
    | "completed"
    | "model_not_configured"
    | "invalid_checkpoint"
    | "unsupported_configuration"
    | "failed"
    | "pending";
  model_id: string;
  model_name: string;
  model_version?: string | null;
  architecture?: string | null;
  media_type: string;
  predicted_class?: string | null;
  class_probabilities: Record<string, number>;
  final_assessment?: string | null;
  calibration_status: string;
  thresholds: Record<string, number>;
  sampled_frames: number;
  analyzed_clips: number;
  valid_coverage: number;
  inference_device: string;
  inference_duration_ms?: number | null;
  top_class_score?: number | null;
  class_margin?: number | null;
  timeline_available: boolean;
  explainability_available: boolean;
  clip_predictions: VideoClipPrediction[];
  dataset_info?: Record<string, unknown> | null;
  evaluation_metrics?: Record<string, unknown> | null;
  limitations: string[];
  warnings: string[];
  error?: string | null;
}

export interface VideoTimelinePoint {
  clip_index: number;
  timestamp: number;
  end_timestamp: number;
  probabilities: Record<string, number>;
}

export interface VideoTimeline {
  available: boolean;
  points: VideoTimelinePoint[];
  unanalyzed_regions: number[][];
  notes: string[];
}

export interface VideoFrameExplainability {
  frame_index: number;
  timestamp?: number | null;
  target_class?: string | null;
  target_layer?: string | null;
  heatmap_url?: string | null;
  overlay_url?: string | null;
}

export interface VideoFrame {
  frame_id: string;
  frame_index: number;
  timestamp?: number | null;
  clip_index?: number | null;
  url?: string | null;
  thumbnail_url?: string | null;
  face_detected: boolean;
  face_confidence?: number | null;
  explainability_available: boolean;
  explainability?: VideoFrameExplainability | null;
}

export interface VideoExplainability {
  status: "completed" | "skipped" | "unavailable" | "failed" | "pending";
  method: string;
  target_layer?: string | null;
  available_frames: number;
  frames: VideoFrameExplainability[];
  temporal_occlusion?: Record<string, unknown> | null;
  limitations: string[];
  warning_banner: string;
  error?: string | null;
}

export interface VideoMetadata {
  container_format?: string | null;
  video_codec?: string | null;
  audio_codec?: string | null;
  duration?: number | null;
  width?: number | null;
  height?: number | null;
  frame_rate?: number | null;
  avg_frame_rate?: number | null;
  frame_count?: number | null;
  bitrate?: number | null;
  pixel_format?: string | null;
  color_space?: string | null;
  color_range?: string | null;
  aspect_ratio?: string | null;
  rotation?: number | null;
  creation_time?: string | null;
  modification_time?: string | null;
  encoder?: string | null;
  encoding_software?: string | null;
  video_stream_count: number;
  audio_stream_count: number;
  audio_sample_rate?: number | null;
  audio_channels?: number | null;
  file_size?: number | null;
  sha256?: string | null;
  extraction_method: string;
  fields_unavailable: string[];
  raw?: Record<string, unknown> | null;
  warnings: string[];
}

export interface VideoProvenance {
  manifest_status: string;
  signature_valid?: boolean | null;
  asset_binding?: string | null;
  trust_status?: string | null;
  declared_actions: string[];
  signer?: string | null;
  verifier?: string | null;
  errors: string[];
  notes: string[];
}

export interface VideoForensicSection {
  status: string;
  summary: string;
  measurements: Record<string, unknown>;
  artifacts: Record<string, string | null>;
  heuristic_notes: string[];
  limitations: string[];
}

export interface VideoForensics {
  temporal_consistency: VideoForensicSection;
  optical_flow: VideoForensicSection;
  facial_consistency: VideoForensicSection;
  frequency_domain: VideoForensicSection;
  compression: VideoForensicSection;
  quality: VideoForensicSection;
  limitations: string[];
}

export type VideoEvidenceType =
  | "model_prediction"
  | "explainability"
  | "file_information"
  | "metadata_claim"
  | "verified_provenance"
  | "forensic_measurement"
  | "heuristic_observation"
  | "missing_evidence"
  | "system_warning";

export interface VideoEvidenceItem {
  evidence_id: string;
  source_agent: string;
  evidence_type: VideoEvidenceType;
  observation: string;
  measured_value?: string | null;
  verification_status: string;
  interpretation?: string | null;
  limitations?: string | null;
  artifact_reference?: string | null;
  time_range?: number[] | null;
  timestamp: string;
}

export interface VideoAgentExecution {
  agent_id: string;
  agent_name: string;
  status: "pending" | "running" | "completed" | "skipped" | "failed" | "requires_review";
  started_at?: string | null;
  completed_at?: string | null;
  duration_ms?: number | null;
  task: string;
  responsibilities: string[];
  input_summary?: string | null;
  tools_executed: string[];
  output_summary?: string | null;
  evidence_ids: string[];
  warnings: string[];
  error?: string | null;
}

export interface VideoAssessment {
  assessment: VideoAssessmentLabel;
  display_label: string;
  requires_review: boolean;
  rationale: string;
  supporting_evidence: VideoEvidenceItem[];
  conflicting_evidence: VideoEvidenceItem[];
  limitations: string[];
}

export interface VideoExplanation {
  status: "completed" | "fallback" | "skipped" | "failed" | "pending";
  generation_method: "llm" | "deterministic_rule_based" | "unavailable";
  provider?: string | null;
  model?: string | null;
  executive_summary: string;
  evidence_references: string[];
  sections: Record<string, string>;
  limitations: string[];
  recommended_next_steps: string[];
  warnings: string[];
}

export interface VideoReportSummary {
  report_id?: string | null;
  pdf_available: boolean;
  json_available: boolean;
  pdf_url?: string | null;
  json_url?: string | null;
}

export interface VideoFullInvestigationResponse {
  investigation_id: string;
  video_id: string;
  media_type: string;
  model_id: string;
  model_version?: string | null;
  status: "pending" | "running" | "completed" | "partial" | "failed" | "cancelled";
  created_at: string;
  completed_at?: string | null;
  duration_ms?: number | null;
  video_info?: Record<string, unknown> | null;
  detection?: VideoDetectionResult | null;
  timeline?: VideoTimeline | null;
  frames: VideoFrame[];
  metadata?: VideoMetadata | null;
  provenance?: VideoProvenance | null;
  forensics?: VideoForensics | null;
  explainability?: VideoExplainability | null;
  agent_executions: VideoAgentExecution[];
  evidence_items: VideoEvidenceItem[];
  assessment?: VideoAssessment | null;
  explanation?: VideoExplanation | null;
  report?: VideoReportSummary | null;
  warnings: string[];
  errors: string[];
}

export interface VideoHistoryItem {
  investigation_id: string;
  video_id: string;
  original_filename: string;
  media_type: string;
  duration?: number | null;
  width?: number | null;
  height?: number | null;
  predicted_class?: string | null;
  final_assessment?: string | null;
  model_id: string;
  status: string;
  created_at: string;
  thumbnail_filename?: string | null;
}

export interface VideoHistoryListResponse {
  items: VideoHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface VideoDashboardResponse {
  total_videos_analyzed: number;
  likely_authentic: number;
  likely_deepfake: number;
  likely_ai_generated: number;
  inconclusive: number;
  videos_analyzed: number;
  recent_investigations: VideoHistoryItem[];
  model_status: VideoModelInfo[];
  classification_distribution: Record<string, number>;
}

export interface VideoSettings {
  enabled: boolean;
  default_model: string;
  max_upload_mb: number;
  max_duration_seconds: number;
  max_pixels: number;
  clip_length: number;
  frame_stride: number;
  sampling_strategy: string;
  max_sampled_frames: number;
  max_clips: number;
  min_class_score: number;
  min_class_margin: number;
  decisive_class_score: number;
  min_valid_coverage: number;
  enable_optical_flow: boolean;
  enable_face_tracking: boolean;
  enable_fft: boolean;
  enable_temporal_consistency: boolean;
  enable_gradcam: boolean;
  max_explanation_frames: number;
  overlay_opacity: number;
  enable_temporal_occlusion: boolean;
  local_only: boolean;
  allow_external_frame_analysis: boolean;
}

export interface VideoWorkflowEvent {
  event_id: string;
  investigation_id: string;
  event_type: string;
  agent_id?: string | null;
  status: string;
  timestamp: string;
  message: string;
  duration_ms?: number | null;
  output_summary?: string | null;
}

export interface VideoAnalyzeAcceptedResponse {
  investigation_id: string;
  status: string;
  events_url: string;
  result_url: string;
}
