import { API_BASE_URL, apiClient } from "@/services/api";
import type {
  VideoAnalyzeAcceptedResponse,
  VideoDashboardResponse,
  VideoDetailResponse,
  VideoFullInvestigationResponse,
  VideoHistoryListResponse,
  VideoModelsListResponse,
  VideoReportSummary,
  VideoSettings,
  VideoUploadResponse,
} from "@/types/video";

export const VIDEO_API_BASE = `${API_BASE_URL}/video`;

export const videoApi = {
  getModels: async (): Promise<VideoModelsListResponse> => {
    const { data } = await apiClient.get("/video/models");
    return data;
  },

  getSettings: async (): Promise<VideoSettings> => {
    const { data } = await apiClient.get("/video/settings");
    return data;
  },

  updateSettings: async (payload: VideoSettings): Promise<VideoSettings> => {
    const { data } = await apiClient.put("/video/settings", payload);
    return data;
  },

  getDashboard: async (): Promise<VideoDashboardResponse> => {
    const { data } = await apiClient.get("/video/dashboard");
    return data;
  },

  getHistory: async (params: Record<string, unknown>): Promise<VideoHistoryListResponse> => {
    const { data } = await apiClient.get("/video/history", { params });
    return data;
  },

  deleteHistoryItem: async (investigationId: string) => {
    const { data } = await apiClient.delete(`/video/history/${investigationId}`);
    return data;
  },

  uploadVideo: async (
    file: File,
    onProgress?: (pct: number) => void
  ): Promise<VideoUploadResponse> => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await apiClient.post("/video/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 0,
      onUploadProgress: (evt) => {
        if (onProgress && evt.total) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },

  getVideoDetail: async (videoId: string): Promise<VideoDetailResponse> => {
    const { data } = await apiClient.get(`/video/videos/${videoId}`);
    return data;
  },

  startAnalysis: async (payload: {
    video_id: string;
    model_id?: string;
    enable_explainability?: boolean;
    enable_forensics?: boolean;
    enable_llm?: boolean;
    max_clips?: number;
    frame_count?: number;
  }): Promise<VideoAnalyzeAcceptedResponse> => {
    const { data } = await apiClient.post("/video/analyze", payload);
    return data;
  },

  getInvestigation: async (investigationId: string): Promise<VideoFullInvestigationResponse> => {
    const { data } = await apiClient.get(`/video/investigations/${investigationId}`);
    return data;
  },

  cancelInvestigation: async (investigationId: string) => {
    const { data } = await apiClient.post(`/video/investigations/${investigationId}/cancel`);
    return data;
  },

  regenerateReport: async (investigationId: string): Promise<VideoReportSummary> => {
    const { data } = await apiClient.post(`/video/investigations/${investigationId}/report`);
    return data;
  },
};
