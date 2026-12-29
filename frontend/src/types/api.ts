export type ThemeId =
  | "shinigami-gold"
  | "cyber-cyan"
  | "solar-orange"
  | "emerald-matrix"
  | "violet-spectrum";

export type ModelStatus =
  | "ready"
  | "loading"
  | "model_not_configured"
  | "invalid_checkpoint"
  | "unsupported_configuration"
  | "model_error";

export interface HealthResponse {
  status: "ok" | "degraded";
  backend_status: string;
  database_status: string;
  available_device: string;
  cuda_available: boolean;
  model_registry_status: string;
  active_default_model: string;
  configured_models_count: number;
  llm_provider: string;
  llm_status: string;
  exiftool_available: boolean;
  exiftool_version?: string | null;
  c2pa_available: boolean;
  c2pa_verifier?: string | null;
  demo_mode_enabled: boolean;
  timestamp: string;
}

export interface ModelInfo {
  model_id: string;
  display_name: string;
  architecture: string;
  model_version: string;
  status: ModelStatus;
  checkpoint_available: boolean;
  checkpoint_sha256?: string | null;
  input_size: number[];
  normalization_mean: number[];
  normalization_std: number[];
  class_mapping: Record<string, string>;
  calibration_status: string;
  calibration_temperature?: number | null;
  decision_thresholds: Record<string, number>;
  dataset_info?: Record<string, unknown> | null;
  evaluation_metrics?: Record<string, unknown> | null;
  explainability_supported: boolean;
  explainability_method?: string | null;
  explainability_target_layer?: string | null;
  device: string;
  limitations: string[];
  error_message?: string | null;
}

export interface ImageUploadResponse {
  image_id: string;
  filename: string;
  format: string;
  mime_type: string;
  size_bytes: number;
  width: number;
  height: number;
  megapixels: number;
  aspect_ratio: string;
  sha256: string;
  variant_type: string;
  parent_image_id?: string | null;
  preview_url: string;
  thumbnail_url?: string | null;
  created_at: string;
}

export interface CascadeStage {
  stage: string;
  model_id: string;
  model_name: string;
  status: string;
  prediction?: string | null;
  generator_family?: string | null;
  ai_probability?: number | null;
  authentic_probability?: number | null;
}

export interface DetectionResult {
  status: string;
  model_id: string;
  model_name: string;
  model_version?: string | null;
  architecture?: string | null;
  prediction?: "likely_authentic" | "likely_ai_generated" | "inconclusive" | null;
  raw_label?: string | null;
  detection_mode?: "cascade" | "single_model" | null;
  generator_family?: "gan" | "modern_ai" | "real" | "unknown" | null;
  generator_attribution?: string | null;
  cascade_stages?: CascadeStage[];
  authentic_probability?: number | null;
  ai_probability?: number | null;
  raw_authentic_probability?: number | null;
  raw_ai_probability?: number | null;
  calibration_status: string;
  calibration_temperature?: number | null;
  thresholds: Record<string, number>;
  inference_duration_ms?: number | null;
  device: string;
  input_dimensions?: number[] | null;
  preprocessing_config?: Record<string, unknown> | null;
  dataset_info?: Record<string, unknown> | null;
  evaluation_metrics?: Record<string, unknown> | null;
  limitations: string[];
  warnings: string[];
  error?: string | null;
}

export interface ExplainabilityResult {
  status: "completed" | "skipped" | "unavailable" | "failed" | "pending";
  method: string;
  target_class?: string | null;
  target_layer?: string | null;
  heatmap_artifact_id?: string | null;
  overlay_artifact_id?: string | null;
  heatmap_url?: string | null;
  overlay_url?: string | null;
  original_dimensions?: number[] | null;
  model_input_dimensions?: number[] | null;
  colormap: string;
  overlay_opacity: number;
  generation_duration_ms?: number | null;
  influential_regions: string[];
  limitations: string[];
  warning_banner: string;
  error?: string | null;
}

export interface EvidenceItem {
  evidence_id: string;
  source_agent: string;
  evidence_type: string;
  observation: string;
  measured_value?: string | null;
  verification_status: string;
  interpretation?: string | null;
  limitations?: string | null;
  artifact_reference?: string | null;
  timestamp: string;
}

export interface AgentExecution {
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

export interface LLMOutput {
  executive_summary: string;
  classifier_explanation: string;
  visual_explanation: string;
  metadata_summary: string;
  provenance_summary: string;
  forensic_summary: string;
  supporting_evidence: string[];
  conflicting_evidence: string[];
  limitations: string[];
  final_interpretation: string;
  recommended_next_steps: string[];
  evidence_references: string[];
}

export interface ExplanationResult {
  status: string;
  generation_method: "llm" | "deterministic_rule_based" | "unavailable";
  provider?: string | null;
  model?: string | null;
  executive_summary: string;
  evidence_references: string[];
  detailed_sections?: LLMOutput | null;
  warnings: string[];
}

export interface AssessmentResult {
  classification: "likely_authentic" | "likely_ai_generated" | "inconclusive";
  display_label: string;
  requires_review: boolean;
  rationale: string;
  supporting_evidence: EvidenceItem[];
  conflicting_evidence: EvidenceItem[];
  limitations: string[];
}

export interface ReportSummary {
  report_id?: string | null;
  pdf_available: boolean;
  json_available: boolean;
  pdf_url?: string | null;
  json_url?: string | null;
}

export interface FullAnalysisResponse {
  analysis_id: string;
  image_id: string;
  image_variant: string;
  is_demo: boolean;
  status: "pending" | "running" | "completed" | "partial" | "failed";
  created_at: string;
  completed_at?: string | null;
  duration_ms?: number | null;
  image_info?: Record<string, unknown> | null;
  detection?: DetectionResult | null;
  explainability?: ExplainabilityResult | null;
  metadata?: {
    file_information?: Record<string, unknown>;
    summary_pills?: Record<string, { label: string; status: string }>;
    exif?: Record<string, unknown>;
    iptc?: Record<string, unknown>;
    xmp?: Record<string, unknown>;
    all_fields?: Array<{ field: string; value: unknown; namespace: string; availability: string }>;
    exiftool_used?: boolean;
    warnings?: string[];
    notice?: string | null;
  } | null;
  provenance?: {
    manifest_status: string;
    signature_status: string;
    asset_binding_status: string;
    trust_status: string;
    signer_information?: Record<string, unknown> | null;
    assertions?: Array<Record<string, unknown>>;
    ingredients?: Array<Record<string, unknown>>;
    declared_actions?: string[];
    validation_errors?: string[];
    verification_timestamp?: string;
    verifier_version?: string | null;
    limitations?: string[];
  } | null;
  forensics?: {
    fft?: Record<string, unknown>;
    frequency_statistics?: Record<string, number>;
    compression_analysis?: Record<string, unknown>;
    image_statistics?: Record<string, unknown>;
    artifacts?: Record<string, string | null>;
    categorized_findings?: Record<string, string[]>;
    limitations?: string[];
  } | null;
  agent_executions: AgentExecution[];
  evidence_items: EvidenceItem[];
  assessment?: AssessmentResult | null;
  explanation?: ExplanationResult | null;
  report?: ReportSummary | null;
  warnings: string[];
  errors: string[];
}

export interface WorkflowEvent {
  event_id: string;
  analysis_id: string;
  event_type: string;
  agent_id?: string | null;
  status: string;
  timestamp: string;
  message: string;
  duration_ms?: number | null;
  output_summary?: string | null;
}

export interface EnhancementParameters {
  image_id: string;
  sharpening_algorithm: "unsharp_mask" | "gaussian";
  sharpening_amount: number;
  radius: number;
  threshold: number;
  brightness: number;
  contrast: number;
  noise_reduction: number;
  resize_width?: number | null;
  resize_height?: number | null;
  preserve_aspect_ratio: boolean;
  interpolation: "lanczos" | "bicubic" | "bilinear";
  optional_super_resolution?: "none" | "2x" | "4x";
}

export interface HistoryItem {
  analysis_id: string;
  image_id: string;
  filename: string;
  thumbnail_url?: string | null;
  image_variant: string;
  final_assessment?: string | null;
  classifier_prediction?: string | null;
  ai_probability?: number | null;
  authentic_probability?: number | null;
  model_id: string;
  model_version?: string | null;
  status: string;
  requires_review: boolean;
  started_at: string;
  completed_at?: string | null;
  duration_ms?: number | null;
  report_id?: string | null;
  pdf_available: boolean;
  json_available: boolean;
}

export interface HistoryListResponse {
  items: HistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DashboardResponse {
  total_completed: number;
  likely_ai_generated: number;
  likely_authentic: number;
  inconclusive: number;
  percentages: Record<string, number>;
  period_comparison?: {
    previous_count: number;
    current_count: number;
    change_percent: number;
  } | null;
  activity_series: Array<{
    date: string;
    total: number;
    likely_authentic: number;
    likely_ai_generated: number;
    inconclusive: number;
  }>;
  recent_investigations: HistoryItem[];
  system_summary: Record<string, unknown>;
}

export type LLMProviderId =
  | "disabled"
  | "auto"
  | "chain"
  | "gemini"
  | "openrouter"
  | "groq"
  | "nvidia"
  | "openai"
  | "azure_openai"
  | "ollama";

export interface SettingsResponse {
  default_model: string;
  authentic_threshold: number;
  ai_generated_threshold: number;
  calibration_status: string;
  llm_provider: LLMProviderId;
  llm_providers?: string;
  llm_model: string;
  llm_available: boolean;
  llm_multimodal_supported: boolean;
  enable_external_image_sharing: boolean;
  enable_llm_explanation: boolean;
  enable_forensic_visualizations: boolean;
  enable_c2pa_verification: boolean;
  enable_gradcam: boolean;
  agent_timeout_seconds: number;
  agent_max_retries: number;
  enable_demo_mode: boolean;
  storage_summary: {
    stored_images: number;
    stored_investigations: number;
    storage_bytes: number;
    storage_mb: number;
  };
}
