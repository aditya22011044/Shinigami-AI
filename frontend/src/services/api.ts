import axios from "axios";
import type {
  DashboardResponse,
  EnhancementParameters,
  FullAnalysisResponse,
  HealthResponse,
  HistoryListResponse,
  ImageUploadResponse,
  ModelInfo,
  SettingsResponse,
} from "@/types/api";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "/api";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  // The backend is hosted on a free tier that cold-starts on first request
  // (loading ~1.2 GB of model weights takes ~60s). A 60s timeout used to
  // abort that first request; allow enough headroom for a cold start.
  timeout: 180000,
});

export function resolveApiAssetUrl(path?: string | null): string {
  if (!path) return "";
  if (path.startsWith("http") || path.startsWith("data:")) return path;
  if (API_BASE_URL.startsWith("http")) {
    const origin = API_BASE_URL.replace(/\/api\/?$/, "");
    return `${origin}${path}`;
  }
  return path;
}

export const api = {
  getHealth: async (): Promise<HealthResponse> => {
    const { data } = await apiClient.get("/health");
    return data;
  },

  getModels: async (): Promise<ModelInfo[]> => {
    const { data } = await apiClient.get("/models");
    return data;
  },

  refreshModels: async (): Promise<ModelInfo[]> => {
    const { data } = await apiClient.post("/models/refresh");
    return data;
  },

  uploadImage: async (
    file: File,
    onProgress?: (pct: number) => void
  ): Promise<ImageUploadResponse> => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await apiClient.post("/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (evt) => {
        if (onProgress && evt.total) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },

  getImageInfo: async (imageId: string): Promise<ImageUploadResponse> => {
    const { data } = await apiClient.get(`/images/${imageId}`);
    return data;
  },

  startAnalysis: async (payload: {
    image_id: string;
    model_id: string;
    image_variant?: "original" | "enhanced";
    enable_explainability?: boolean;
    enable_forensics?: boolean;
    enable_llm?: boolean;
    colormap?: string;
    target_class?: "ai_generated" | "authentic";
  }): Promise<{ analysis_id: string; status: string; events_url: string; result_url: string }> => {
    const { data } = await apiClient.post("/analyze", payload);
    return data;
  },

  getAnalysis: async (analysisId: string): Promise<FullAnalysisResponse> => {
    const { data } = await apiClient.get(`/analyses/${analysisId}`);
    return data;
  },

  regenerateExplainability: async (
    analysisId: string,
    payload: { colormap: string; target_class: string; overlay_opacity: number }
  ) => {
    const { data } = await apiClient.post(`/analyses/${analysisId}/explain`, payload);
    return data;
  },

  getDemoInvestigation: async (): Promise<FullAnalysisResponse> => {
    const { data } = await apiClient.get("/demo/investigation");
    return data;
  },

  getMetadata: async (imageId: string) => {
    const { data } = await apiClient.get(`/images/${imageId}/metadata`);
    return data;
  },

  runForensics: async (imageId: string, requestedMethods?: string[]) => {
    const { data } = await apiClient.post("/forensics", {
      image_id: imageId,
      requested_methods: requestedMethods || ["fft", "compression", "statistics", "ela"],
    });
    return data;
  },

  previewEnhancement: async (
    params: EnhancementParameters,
    signal?: AbortSignal
  ): Promise<{
    image_id: string;
    preview_data_url: string;
    width: number;
    height: number;
    processing_duration_ms: number;
    super_resolution_applied: boolean;
    super_resolution_notice?: string | null;
  }> => {
    const { data } = await apiClient.post("/enhance/preview", params, { signal });
    return data;
  },

  applyEnhancement: async (params: EnhancementParameters) => {
    const { data } = await apiClient.post("/enhance", params);
    return data;
  },

  listImageEnhancements: async (imageId: string) => {
    const { data } = await apiClient.get(`/images/${imageId}/enhancements`);
    return data;
  },

  getDashboard: async (rangeFilter: "7d" | "30d" | "all"): Promise<DashboardResponse> => {
    const { data } = await apiClient.get("/dashboard", { params: { range_filter: rangeFilter } });
    return data;
  },

  getHistory: async (params: Record<string, unknown>): Promise<HistoryListResponse> => {
    const { data } = await apiClient.get("/history", { params });
    return data;
  },

  deleteHistoryItem: async (analysisId: string) => {
    const { data } = await apiClient.delete(`/history/${analysisId}`);
    return data;
  },

  getSettings: async (): Promise<SettingsResponse> => {
    const { data } = await apiClient.get("/settings");
    return data;
  },

  updateSettings: async (payload: Record<string, unknown>): Promise<SettingsResponse> => {
    const { data } = await apiClient.patch("/settings", payload);
    return data;
  },

  testLlm: async (): Promise<{
    success: boolean;
    provider: string;
    model?: string | null;
    latency_ms?: number | null;
    message: string;
  }> => {
    const { data } = await apiClient.post("/settings/test-llm");
    return data;
  },

  cleanupStorage: async (scope: "unreferenced_artifacts" | "all_data", confirm = false) => {
    const { data } = await apiClient.post("/settings/storage/cleanup", null, {
      params: { scope, confirm },
    });
    return data;
  },
};
