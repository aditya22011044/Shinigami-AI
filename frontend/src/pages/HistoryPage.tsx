import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Download,
  ExternalLink,
  History as HistoryIcon,
  LayoutGrid,
  List,
  RefreshCw,
  Search,
  Trash2,
  Video as VideoIcon,
} from "lucide-react";
import { toast } from "sonner";
import {
  ConfirmDialog,
  EmptyState,
  GlassCard,
  GradientButton,
  LoadingSkeleton,
  PageHeader,
  StatusPill,
} from "@/components/shared/UIPrimitives";
import { api, resolveApiAssetUrl } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import { useAppStore } from "@/stores/useAppStore";
import type { HistoryItem } from "@/types/api";
import type { VideoHistoryItem } from "@/types/video";
import { formatDurationMs, formatLocalDateTime, formatPercent, getAssessmentMeta } from "@/utils/format";

export const HistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { selectedModelId, setActiveAnalysisId } = useAppStore();

  const [viewMode, setViewMode] = useState<"table" | "grid">("table");
  const [search, setSearch] = useState("");
  const [classification, setClassification] = useState("all");
  const [modelId, setModelId] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [variant, setVariant] = useState("all");
  const [sortBy, setSortBy] = useState("started_at");
  const [page, setPage] = useState(1);
  const [deleteTarget, setDeleteTarget] = useState<HistoryItem | null>(null);

  const [mediaType, setMediaType] = useState<"images" | "videos">("images");
  const [videoSearch, setVideoSearch] = useState("");
  const [videoAssessment, setVideoAssessment] = useState("all");
  const [videoModelId, setVideoModelId] = useState("all");
  const [videoStatus, setVideoStatus] = useState("all");
  const [videoSortBy, setVideoSortBy] = useState("started_at");
  const [videoPage, setVideoPage] = useState(1);
  const [videoDeleteTarget, setVideoDeleteTarget] = useState<VideoHistoryItem | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["history", page, search, classification, modelId, statusFilter, variant, sortBy],
    queryFn: () =>
      api.getHistory({
        page,
        page_size: 12,
        search: search || undefined,
        classification,
        model_id: modelId,
        status: statusFilter,
        image_variant: variant,
        sort_by: sortBy,
        sort_order: "desc",
      }),
  });

  const { data: videoData, isLoading: videoLoading } = useQuery({
    queryKey: [
      "video-history",
      videoPage,
      videoSearch,
      videoAssessment,
      videoModelId,
      videoStatus,
      videoSortBy,
    ],
    queryFn: () =>
      videoApi.getHistory({
        page: videoPage,
        page_size: 12,
        search: videoSearch || undefined,
        classification: videoAssessment,
        model_id: videoModelId,
        status: videoStatus,
        sort_by: videoSortBy,
        sort_order: "desc",
      }),
    enabled: mediaType === "videos",
  });

  const { data: videoModels } = useQuery({
    queryKey: ["video-models"],
    queryFn: videoApi.getModels,
    enabled: mediaType === "videos",
  });

  const handleReanalyze = async (item: HistoryItem) => {
    try {
      const resp = await api.startAnalysis({
        image_id: item.image_id,
        model_id: selectedModelId,
        image_variant: item.image_variant === "enhanced" ? "enhanced" : "original",
      });
      setActiveAnalysisId(resp.analysis_id);
      toast.success("Created new investigation record.");
      navigate(`/analysis?analysisId=${resp.analysis_id}`);
    } catch {
      toast.error("Failed to start reanalysis.");
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteHistoryItem(deleteTarget.analysis_id);
      toast.success("Investigation and unreferenced artifacts deleted.");
      queryClient.invalidateQueries({ queryKey: ["history"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    } catch {
      toast.error("Failed to delete investigation.");
    } finally {
      setDeleteTarget(null);
    }
  };

  const confirmVideoDelete = async () => {
    if (!videoDeleteTarget) return;
    try {
      await videoApi.deleteHistoryItem(videoDeleteTarget.investigation_id);
      toast.success("Video investigation and unreferenced artifacts deleted.");
      queryClient.invalidateQueries({ queryKey: ["video-history"] });
      queryClient.invalidateQueries({ queryKey: ["video-dashboard"] });
    } catch {
      toast.error("Failed to delete video investigation.");
    } finally {
      setVideoDeleteTarget(null);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Case Archive"
        title="Investigation History"
        subtitle="Review, compare and manage previous image and video investigations."
        actions={
          <>
            <div className="flex items-center rounded-xl bg-[#121317] border border-[#23252F] p-1">
              {(["images", "videos"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setMediaType(m)}
                  className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                    mediaType === m
                      ? "gradient-bg-theme text-white"
                      : "text-[#A1A6B3] hover:text-white"
                  }`}
                >
                  {m === "images" ? "Images" : "Videos"}
                </button>
              ))}
            </div>
            {mediaType === "images" && (
              <div className="flex items-center gap-1 rounded-xl bg-[#121317] border border-[#23252F] p-1">
                <button
                  onClick={() => setViewMode("table")}
                  className={`p-1.5 rounded-lg ${viewMode === "table" ? "gradient-bg-theme text-white" : "text-[#A1A6B3]"}`}
                  title="Table view"
                >
                  <List className="w-4 h-4" />
                </button>
                <button
                  onClick={() => setViewMode("grid")}
                  className={`p-1.5 rounded-lg ${viewMode === "grid" ? "gradient-bg-theme text-white" : "text-[#A1A6B3]"}`}
                  title="Grid view"
                >
                  <LayoutGrid className="w-4 h-4" />
                </button>
              </div>
            )}
          </>
        }
      />

      {mediaType === "images" ? (
        <>
      {/* Filter Bar */}
      <GlassCard padding="sm">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs">
          <div className="relative lg:col-span-2">
            <Search className="w-3.5 h-3.5 text-[#686D7A] absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search filename, ID, model..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="w-full pl-8 pr-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
            />
          </div>

          <select
            value={classification}
            onChange={(e) => {
              setClassification(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
          >
            <option value="all">All Assessments</option>
            <option value="likely_authentic">Likely Authentic</option>
            <option value="likely_ai_generated">Likely AI-Generated</option>
            <option value="inconclusive">Inconclusive</option>
          </select>

          <select
            value={modelId}
            onChange={(e) => {
              setModelId(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
          >
            <option value="all">All Models</option>
            <option value="efficientnet_b0">EfficientNet-B0</option>
            <option value="convnext_tiny">ConvNeXt-Tiny</option>
            <option value="vit_b_16">ViT-B/16</option>
          </select>

          <select
            value={variant}
            onChange={(e) => {
              setVariant(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
          >
            <option value="all">All Variants</option>
            <option value="original">Original</option>
            <option value="enhanced">Enhanced Derivative</option>
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
          >
            <option value="started_at">Newest First</option>
            <option value="ai_probability">Highest AI Prob</option>
            <option value="duration_ms">Longest Duration</option>
            <option value="filename">Filename</option>
          </select>
        </div>
      </GlassCard>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <LoadingSkeleton key={i} className="h-16" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <GlassCard>
          <EmptyState
            icon={<HistoryIcon className="w-6 h-6 text-orange-400" />}
            title="No investigations match your filters"
            description="Run an analysis on the Image Analysis page or clear active search filters."
            action={
              <GradientButton onClick={() => navigate("/analysis")}>
                Start New Analysis
              </GradientButton>
            }
          />
        </GlassCard>
      ) : viewMode === "table" ? (
        <GlassCard>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#23252F] text-[#686D7A] uppercase text-[11px]">
                  <th className="pb-3 pr-3">Image</th>
                  <th className="pb-3 pr-3">Variant</th>
                  <th className="pb-3 pr-3">Assessment</th>
                  <th className="pb-3 pr-3">AI Prob</th>
                  <th className="pb-3 pr-3">Model</th>
                  <th className="pb-3 pr-3">Date</th>
                  <th className="pb-3 pr-3">Duration</th>
                  <th className="pb-3 pr-3">Status</th>
                  <th className="pb-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#23252F]/60">
                {data.items.map((item) => {
                  const meta = getAssessmentMeta(item.final_assessment);
                  return (
                    <tr key={item.analysis_id} className="hover:bg-[#17181E]/70">
                      <td className="py-3 pr-3">
                        <div className="flex items-center gap-2.5">
                          {item.thumbnail_url ? (
                            <img
                              src={resolveApiAssetUrl(item.thumbnail_url)}
                              alt={item.filename}
                              className="w-9 h-9 rounded-lg object-cover border border-[#23252F]"
                            />
                          ) : (
                            <div className="w-9 h-9 rounded-lg bg-[#1E2028]" />
                          )}
                          <span className="font-medium text-[#F4F4F6] max-w-[160px] truncate">
                            {item.filename}
                          </span>
                        </div>
                      </td>
                      <td className="py-3 pr-3 font-mono text-[11px] text-[#A1A6B3]">
                        {item.image_variant}
                      </td>
                      <td className="py-3 pr-3">
                        <StatusPill label={meta.label} status={item.final_assessment || "inconclusive"} />
                      </td>
                      <td className="py-3 pr-3 font-mono text-[#F4F4F6]">
                        {formatPercent(item.ai_probability)}
                      </td>
                      <td className="py-3 pr-3 font-mono text-[#A1A6B3]">{item.model_id}</td>
                      <td className="py-3 pr-3 text-[#A1A6B3]">{formatLocalDateTime(item.started_at)}</td>
                      <td className="py-3 pr-3 font-mono text-[#A1A6B3]">
                        {formatDurationMs(item.duration_ms)}
                      </td>
                      <td className="py-3 pr-3">
                        <StatusPill label={item.status} status={item.status} />
                      </td>
                      <td className="py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            onClick={() => navigate(`/analysis?analysisId=${item.analysis_id}`)}
                            className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-amber-300 hover:border-amber-400/50"
                            title="View investigation"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </button>
                          {item.pdf_available && item.report_id && (
                            <a
                              href={resolveApiAssetUrl(`/api/reports/${item.report_id}/pdf`)}
                              download
                              className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#F4F4F6] hover:border-purple-400/50"
                              title="Download PDF"
                            >
                              <Download className="w-3.5 h-3.5" />
                            </a>
                          )}
                          <button
                            onClick={() => handleReanalyze(item)}
                            className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#A1A6B3] hover:text-white"
                            title="Reanalyze (creates new record)"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => setDeleteTarget(item)}
                            className="p-1.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 hover:bg-rose-500/20"
                            title="Delete investigation"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </GlassCard>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {data.items.map((item) => {
            const meta = getAssessmentMeta(item.final_assessment);
            return (
              <GlassCard key={item.analysis_id} padding="sm" className="flex flex-col gap-3">
                <div
                  onClick={() => navigate(`/analysis?analysisId=${item.analysis_id}`)}
                  className="h-40 rounded-xl bg-[#08080A] border border-[#23252F] overflow-hidden flex items-center justify-center cursor-pointer"
                >
                  {item.thumbnail_url && (
                    <img
                      src={resolveApiAssetUrl(item.thumbnail_url)}
                      alt={item.filename}
                      className="max-h-full max-w-full object-contain"
                    />
                  )}
                </div>
                <div className="space-y-1">
                  <div className="text-xs font-semibold text-[#F4F4F6] truncate">{item.filename}</div>
                  <div className="flex items-center justify-between">
                    <StatusPill label={meta.shortLabel} status={item.final_assessment || "inconclusive"} />
                    <span className="text-xs font-mono text-[#F4F4F6]">
                      {formatPercent(item.ai_probability)}
                    </span>
                  </div>
                  <div className="text-[11px] text-[#686D7A] font-mono">
                    {item.model_id} · {formatLocalDateTime(item.started_at)}
                  </div>
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-[#23252F]/60">
                  <button
                    onClick={() => navigate(`/analysis?analysisId=${item.analysis_id}`)}
                    className="text-xs text-amber-400 hover:text-amber-300 font-medium"
                  >
                    Open Report →
                  </button>
                  <button
                    onClick={() => setDeleteTarget(item)}
                    className="p-1.5 rounded-lg text-rose-400 hover:bg-rose-500/15"
                    title="Delete"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </GlassCard>
            );
          })}
        </div>
      )}

      {/* Pagination */}
      {data && data.total_pages > 1 && (
        <div className="flex items-center justify-center gap-2 pt-2">
          <GradientButton
            variant="secondary"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            Previous
          </GradientButton>
          <span className="text-xs font-mono text-[#A1A6B3]">
            Page {data.page} of {data.total_pages}
          </span>
          <GradientButton
            variant="secondary"
            disabled={page >= data.total_pages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </GradientButton>
        </div>
      )}
        </>
      ) : (
        <>
          {/* Video Filter Bar */}
          <GlassCard padding="sm">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs">
              <div className="relative lg:col-span-2">
                <Search className="w-3.5 h-3.5 text-[#686D7A] absolute left-3 top-2.5" />
                <input
                  type="text"
                  placeholder="Search filename, ID, model..."
                  value={videoSearch}
                  onChange={(e) => {
                    setVideoSearch(e.target.value);
                    setVideoPage(1);
                  }}
                  className="w-full pl-8 pr-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
                />
              </div>

              <select
                value={videoAssessment}
                onChange={(e) => {
                  setVideoAssessment(e.target.value);
                  setVideoPage(1);
                }}
                className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
              >
                <option value="all">All Assessments</option>
                <option value="likely_authentic">Likely Authentic</option>
                <option value="likely_deepfake">Likely Deepfake</option>
                <option value="likely_ai_generated">Likely AI-Generated</option>
                <option value="inconclusive">Inconclusive</option>
              </select>

              <select
                value={videoModelId}
                onChange={(e) => {
                  setVideoModelId(e.target.value);
                  setVideoPage(1);
                }}
                className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
              >
                <option value="all">All Video Models</option>
                {(videoModels?.models ?? [])
                  .filter((m) => m.checkpoint_available)
                  .map((m) => (
                    <option key={m.model_id} value={m.model_id}>
                      {m.display_name}
                    </option>
                  ))}
              </select>

              <select
                value={videoStatus}
                onChange={(e) => {
                  setVideoStatus(e.target.value);
                  setVideoPage(1);
                }}
                className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
              >
                <option value="all">All Statuses</option>
                <option value="completed">Completed</option>
                <option value="running">Running</option>
                <option value="pending">Pending</option>
                <option value="partial">Partial</option>
                <option value="failed">Failed</option>
              </select>

              <select
                value={videoSortBy}
                onChange={(e) => setVideoSortBy(e.target.value)}
                className="px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
              >
                <option value="started_at">Newest First</option>
                <option value="filename">Filename</option>
              </select>
            </div>
          </GlassCard>

          {videoLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <LoadingSkeleton key={i} className="h-16" />
              ))}
            </div>
          ) : !videoData || videoData.items.length === 0 ? (
            <GlassCard>
              <EmptyState
                icon={<VideoIcon className="w-6 h-6 text-violet-400" />}
                title="No video investigations match your filters"
                description="Run a video analysis on the Video Analysis page or clear active search filters."
                action={
                  <GradientButton onClick={() => navigate("/video-analysis")}>
                    Start Video Analysis
                  </GradientButton>
                }
              />
            </GlassCard>
          ) : (
            <GlassCard>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#23252F] text-[#686D7A] uppercase text-[11px]">
                      <th className="pb-3 pr-3">Video</th>
                      <th className="pb-3 pr-3">Media Type</th>
                      <th className="pb-3 pr-3">Predicted Class</th>
                      <th className="pb-3 pr-3">Assessment</th>
                      <th className="pb-3 pr-3">Model</th>
                      <th className="pb-3 pr-3">Date</th>
                      <th className="pb-3 pr-3">Status</th>
                      <th className="pb-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#23252F]/60">
                    {videoData.items.map((item) => {
                      const meta = getAssessmentMeta(item.final_assessment);
                      return (
                        <tr key={item.investigation_id} className="hover:bg-[#17181E]/70">
                          <td className="py-3 pr-3">
                            <div className="flex items-center gap-2.5">
                              {item.thumbnail_filename ? (
                                <img
                                  src={resolveApiAssetUrl(
                                    `/api/video/videos/${item.video_id}/thumbnail`
                                  )}
                                  alt={item.original_filename}
                                  className="w-9 h-9 rounded-lg object-cover border border-[#23252F]"
                                />
                              ) : (
                                <div className="w-9 h-9 rounded-lg bg-[#1E2028] flex items-center justify-center text-[#686D7A]">
                                  <VideoIcon className="w-4 h-4" />
                                </div>
                              )}
                              <div>
                                <div className="font-medium text-[#F4F4F6] max-w-[160px] truncate">
                                  {item.original_filename}
                                </div>
                                <div className="text-[10px] font-mono text-[#686D7A]">
                                  {item.duration != null ? `${item.duration.toFixed(1)}s` : "—"}
                                  {item.width && item.height
                                    ? ` · ${item.width}×${item.height}`
                                    : ""}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className="py-3 pr-3">
                            <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-md bg-violet-500/15 text-violet-300 border border-violet-500/30">
                              Video
                            </span>
                          </td>
                          <td className="py-3 pr-3 font-mono text-[#A1A6B3]">
                            {item.predicted_class
                              ? item.predicted_class.replace(/_/g, " ")
                              : "—"}
                          </td>
                          <td className="py-3 pr-3">
                            <StatusPill
                              label={meta.label}
                              status={item.final_assessment || "inconclusive"}
                            />
                          </td>
                          <td className="py-3 pr-3 font-mono text-[#A1A6B3]">{item.model_id}</td>
                          <td className="py-3 pr-3 text-[#A1A6B3]">
                            {formatLocalDateTime(item.created_at)}
                          </td>
                          <td className="py-3 pr-3">
                            <StatusPill label={item.status} status={item.status} />
                          </td>
                          <td className="py-3 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                onClick={() =>
                                  navigate(
                                    `/video-analysis?investigationId=${item.investigation_id}`
                                  )
                                }
                                className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-violet-300 hover:border-violet-400/50"
                                title="View investigation"
                              >
                                <ExternalLink className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => setVideoDeleteTarget(item)}
                                className="p-1.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 hover:bg-rose-500/20"
                                title="Delete investigation"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </GlassCard>
          )}

          {/* Video Pagination */}
          {videoData && videoData.total_pages > 1 && (
            <div className="flex items-center justify-center gap-2 pt-2">
              <GradientButton
                variant="secondary"
                disabled={videoPage <= 1}
                onClick={() => setVideoPage((p) => p - 1)}
              >
                Previous
              </GradientButton>
              <span className="text-xs font-mono text-[#A1A6B3]">
                Page {videoData.page} of {videoData.total_pages}
              </span>
              <GradientButton
                variant="secondary"
                disabled={videoPage >= videoData.total_pages}
                onClick={() => setVideoPage((p) => p + 1)}
              >
                Next
              </GradientButton>
            </div>
          )}
        </>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        danger
        title="Delete Investigation Record?"
        description={`This will permanently delete investigation ${deleteTarget?.analysis_id} and its generated reports/heatmaps. Original uploaded image files are preserved if still referenced by other investigations or enhancements.`}
        confirmLabel="Delete Investigation"
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(videoDeleteTarget)}
        danger
        title="Delete Video Investigation?"
        description={`This will permanently delete video investigation ${videoDeleteTarget?.investigation_id} and its generated reports/heatmaps. Original uploaded video files are preserved if still referenced by other investigations.`}
        confirmLabel="Delete Investigation"
        onConfirm={confirmVideoDelete}
        onCancel={() => setVideoDeleteTarget(null)}
      />
    </div>
  );
};
