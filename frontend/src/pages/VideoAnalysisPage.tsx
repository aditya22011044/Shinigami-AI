import React, { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, ShieldQuestion } from "lucide-react";
import { toast } from "sonner";
import { FrameDetailViewer } from "@/components/video/FrameDetailViewer";
import { FrameGallery } from "@/components/video/FrameGallery";
import { TemporalTimeline } from "@/components/video/TemporalTimeline";
import { VideoAgentActivityCard } from "@/components/video/VideoAgentActivityCard";
import { VideoDetectionResult } from "@/components/video/VideoDetectionResult";
import { VideoFinalAssessment } from "@/components/video/VideoFinalAssessment";
import { VideoForensicsPanel } from "@/components/video/VideoForensicsPanel";
import { VideoHeatmapViewer } from "@/components/video/VideoHeatmapViewer";
import { VideoMetadataPanel } from "@/components/video/VideoMetadataPanel";
import { VideoModelSelector } from "@/components/video/VideoModelSelector";
import { VideoPlayer } from "@/components/video/VideoPlayer";
import { VideoUploader } from "@/components/video/VideoUploader";
import { GlassCard, GradientButton, PageHeader, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import { API_BASE_URL } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import { useAppStore } from "@/stores/useAppStore";
import type {
  VideoAgentExecution,
  VideoFullInvestigationResponse,
  VideoUploadResponse,
  VideoWorkflowEvent,
} from "@/types/video";

const INITIAL_VIDEO_AGENTS: VideoAgentExecution[] = [
  "validation_agent",
  "detection_agent",
  "metadata_agent",
  "explainability_agent",
  "forensic_agent",
  "assessment_agent",
  "llm_analysis_agent",
  "report_agent",
].map((id) => ({
  agent_id: id,
  agent_name: id,
  status: "pending" as const,
  task: "Queued",
  responsibilities: [],
  tools_executed: [],
  evidence_ids: [],
  warnings: [],
}));

const VIDEO_EVENT_NAMES = [
  "investigation.started",
  "agent.pending",
  "agent.started",
  "agent.completed",
  "agent.skipped",
  "agent.failed",
  "assessment.created",
  "artifact.created",
  "analysis.completed",
  "analysis.partial",
  "analysis.failed",
];

export const VideoAnalysisPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const urlInvestigationId = searchParams.get("investigationId");

  const { selectedVideoModelId, setSelectedVideoModelId } = useAppStore();
  const [video, setVideo] = useState<VideoUploadResponse | null>(null);
  const [selectedModelId, setSelectedModelId] = useState<string>(selectedVideoModelId);
  const [enableExplainability, setEnableExplainability] = useState(true);
  const [enableForensics, setEnableForensics] = useState(true);
  const [enableLlm, setEnableLlm] = useState(true);
  const [starting, setStarting] = useState(false);
  const [investigationId, setInvestigationId] = useState<string | null>(urlInvestigationId);
  const [liveAgents, setLiveAgents] = useState<VideoAgentExecution[]>([]);
  const [sseConnected, setSseConnected] = useState(false);
  const [selectedFrameIndex, setSelectedFrameIndex] = useState<number | null>(null);
  const [detailFrameIndex, setDetailFrameIndex] = useState<number | null>(null);
  const [regeneratingReport, setRegeneratingReport] = useState(false);

  const { data: modelsData } = useQuery({
    queryKey: ["video-models"],
    queryFn: videoApi.getModels,
    staleTime: 30000,
  });

  const { data: videoSettings } = useQuery({
    queryKey: ["video-settings"],
    queryFn: videoApi.getSettings,
    staleTime: 30000,
  });

  // Keep the local selection in sync with the sidebar model selector.
  useEffect(() => {
    if (selectedVideoModelId && selectedVideoModelId !== selectedModelId) {
      setSelectedModelId(selectedVideoModelId);
    }
  }, [selectedVideoModelId, selectedModelId]);

  // Default model selection
  useEffect(() => {
    if (!selectedModelId && modelsData) {
      setSelectedModelId(modelsData.default_model || modelsData.models[0]?.model_id || "");
    }
  }, [modelsData, selectedModelId]);

  const effectiveInvestigationId = investigationId || urlInvestigationId;

  const { data: investigation, refetch: refetchInvestigation } = useQuery({
    queryKey: ["video-investigation", effectiveInvestigationId],
    queryFn: () => videoApi.getInvestigation(effectiveInvestigationId!),
    enabled: Boolean(effectiveInvestigationId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      if (st === "pending" || st === "running") return 2000;
      return false;
    },
  });

  // Restore investigation from deep link
  useEffect(() => {
    if (urlInvestigationId && !investigationId) setInvestigationId(urlInvestigationId);
  }, [urlInvestigationId, investigationId]);

  // Real-time SSE
  useEffect(() => {
    if (!effectiveInvestigationId) return;
    if (investigation && ["completed", "partial", "failed"].includes(investigation.status)) {
      setSseConnected(false);
      return;
    }
    const url = `${API_BASE_URL}/video/investigations/${effectiveInvestigationId}/events`;
    const es = new EventSource(url);
    setSseConnected(true);

    const handleEvent = (raw: MessageEvent) => {
      try {
        const evt: VideoWorkflowEvent = JSON.parse(raw.data);
        if (evt.agent_id) {
          setLiveAgents((prev) => {
            const base = prev.length ? prev : [...INITIAL_VIDEO_AGENTS];
            return base.map((a) =>
              a.agent_id === evt.agent_id
                ? {
                    ...a,
                    status: evt.status as VideoAgentExecution["status"],
                    started_at: evt.event_type === "agent.started" ? evt.timestamp : a.started_at,
                    duration_ms: evt.duration_ms ?? a.duration_ms,
                    output_summary: evt.output_summary || evt.message || a.output_summary,
                  }
                : a
            );
          });
        }
        if (["analysis.completed", "analysis.partial", "analysis.failed"].includes(evt.event_type)) {
          es.close();
          setSseConnected(false);
          refetchInvestigation();
          queryClient.invalidateQueries({ queryKey: ["video-history"] });
          queryClient.invalidateQueries({ queryKey: ["video-dashboard"] });
        }
      } catch {
        // ignore keepalive
      }
    };

    VIDEO_EVENT_NAMES.forEach((n) => es.addEventListener(n, handleEvent));
    es.onerror = () => {
      setSseConnected(false);
      es.close();
    };
    return () => {
      es.close();
      setSseConnected(false);
    };
  }, [effectiveInvestigationId, investigation?.status, refetchInvestigation, queryClient]);

  const handleAnalyze = async () => {
    if (!video) return;
    setStarting(true);
    setLiveAgents(INITIAL_VIDEO_AGENTS);
    setSelectedFrameIndex(null);
    try {
      setSelectedVideoModelId(selectedModelId);
      const resp = await videoApi.startAnalysis({
        video_id: video.video_id,
        model_id: selectedModelId || undefined,
        enable_explainability: enableExplainability,
        enable_forensics: enableForensics,
        enable_llm: enableLlm,
      });
      setInvestigationId(resp.investigation_id);
      toast.info("Video investigation started.");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Failed to start video investigation.";
      toast.error(msg);
    } finally {
      setStarting(false);
    }
  };

  const handleRegenerateReport = async () => {
    if (!effectiveInvestigationId) return;
    setRegeneratingReport(true);
    try {
      await videoApi.regenerateReport(effectiveInvestigationId);
      await refetchInvestigation();
      toast.success("Video report regenerated.");
    } catch {
      toast.error("Failed to regenerate video report.");
    } finally {
      setRegeneratingReport(false);
    }
  };

  const handleCancel = async () => {
    if (!effectiveInvestigationId) return;
    try {
      await videoApi.cancelInvestigation(effectiveInvestigationId);
      await refetchInvestigation();
      toast.success("Cancellation requested.");
    } catch {
      toast.error("Failed to cancel the video investigation.");
    }
  };

  const display = investigation || null;
  const activeModel = modelsData?.models.find((m) => m.model_id === (selectedModelId || display?.model_id));
  const isRunning =
    starting || display?.status === "pending" || display?.status === "running";

  const displayAgents = useMemo(() => {
    if (display?.agent_executions && display.agent_executions.length > 0)
      return display.agent_executions;
    if (liveAgents.length > 0) return liveAgents;
    return INITIAL_VIDEO_AGENTS;
  }, [display?.agent_executions, liveAgents]);

  const frames = display?.frames || [];
  const selectedFrame =
    selectedFrameIndex != null ? frames[selectedFrameIndex] || null : null;
  const detailFrame = detailFrameIndex != null ? frames[detailFrameIndex] || null : null;

  const streamUrl = video?.stream_url || (display ? `/api/video/videos/${display.video_id}/stream` : null);
  const videoTitle = video?.original_filename;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Temporal Deepfake Suite"
        title="Video Analysis"
        subtitle="Temporal deepfake & AI-video detection with an agentic forensic workflow. Originals are never modified."
        actions={
          <>
            {activeModel && (
              <StatusPill
                label={`${activeModel.display_name}: ${activeModel.status.replace(/_/g, " ")}`}
                status={activeModel.status}
              />
            )}
            {isRunning && effectiveInvestigationId && (
              <button
                type="button"
                onClick={handleCancel}
                className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-200 transition-colors hover:bg-rose-500/20"
              >
                Cancel
              </button>
            )}
            <GradientButton
              disabled={!video || isRunning}
              loading={isRunning}
              tooltip="Upload a video first to run the investigation"
              icon={<Play className="w-4 h-4" />}
              onClick={handleAnalyze}
            >
              Analyze Video
            </GradientButton>
          </>
        }
      />

      {videoSettings && !videoSettings.enabled && (
        <div className="rounded-2xl border border-amber-500/50 bg-amber-500/15 px-4 py-3 text-xs text-amber-200">
          Video Analysis is currently disabled in Settings. Enable it to run investigations.
        </div>
      )}

      {/* ROW 1: Upload (4) | Player (4) | Model selector (4) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4">
          <VideoUploader
            video={video}
            onUploaded={(v) => {
              setVideo(v);
              setInvestigationId(null);
              setLiveAgents([]);
            }}
            onClear={() => {
              setVideo(null);
              setInvestigationId(null);
              setLiveAgents([]);
            }}
            disabled={isRunning}
          />
        </div>
        <div className="xl:col-span-4">
          <VideoPlayer streamUrl={streamUrl} title={videoTitle} />
        </div>
        <div className="xl:col-span-4">
          <VideoModelSelector
            models={modelsData?.models || []}
            selectedModelId={selectedModelId || modelsData?.default_model || ""}
            onSelect={setSelectedModelId}
            enableExplainability={enableExplainability}
            enableForensics={enableForensics}
            enableLlm={enableLlm}
            onToggle={(key, value) => {
              if (key === "explainability") setEnableExplainability(value);
              else if (key === "forensics") setEnableForensics(value);
              else setEnableLlm(value);
            }}
            disabled={isRunning}
          />
        </div>
      </div>

      {/* ROW 2: Detection result (12) */}
      <VideoDetectionResult
        detection={display?.detection}
        isRunning={Boolean(isRunning)}
        hasVideo={Boolean(video || display)}
        selectedModelName={activeModel?.display_name}
      />

      {/* ROW 3: Temporal timeline (8) | Agent activity (4) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8">
          <TemporalTimeline
            timeline={display?.timeline}
            duration={(display?.video_info?.duration as number) ?? video?.duration}
            isRunning={Boolean(isRunning)}
          />
        </div>
        <div className="xl:col-span-4">
          <VideoAgentActivityCard
            agents={displayAgents}
            isRunning={Boolean(isRunning)}
            sseConnected={sseConnected}
          />
        </div>
      </div>

      {/* ROW 4: Frame gallery (4) | Heatmap viewer (8) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4">
          <FrameGallery
            frames={frames}
            selectedIndex={selectedFrameIndex}
            onSelect={(i) => {
              setSelectedFrameIndex(i);
              setDetailFrameIndex(i);
            }}
            isRunning={Boolean(isRunning)}
          />
        </div>
        <div className="xl:col-span-8">
          <VideoHeatmapViewer frame={selectedFrame} />
        </div>
      </div>

      {/* ROW 5: Metadata (6) | Forensics (6) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-5">
          <VideoMetadataPanel
            metadata={display?.metadata}
            provenance={display?.provenance}
            videoInfo={display?.video_info}
          />
        </div>
        <div className="xl:col-span-7">
          <VideoForensicsPanel forensics={display?.forensics} />
        </div>
      </div>

      {/* ROW 6: Final assessment (12) */}
      <VideoFinalAssessment
        assessment={display?.assessment}
        explanation={display?.explanation}
        report={display?.report}
        investigationId={effectiveInvestigationId}
        onRegenerateReport={
          effectiveInvestigationId && display?.status !== "running"
            ? handleRegenerateReport
            : undefined
        }
        regenerating={regeneratingReport}
      />

      {!display && !video && (
        <GlassCard>
          <SectionHeader title="Getting Started" dotColor="#8B5CF6" />
          <div className="flex items-start gap-3 text-sm text-[#A1A6B3]">
            <ShieldQuestion className="w-5 h-5 text-violet-300 shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              Upload a short video (≤ 2 minutes recommended), choose a temporal model, and start the
              investigation. The 8-agent workflow samples frames, classifies temporal clips, runs
              forensic measurements, and produces a grounded PDF/JSON report. If no trained video
              checkpoint is configured, the pipeline degrades gracefully and stays inconclusive.
            </p>
          </div>
        </GlassCard>
      )}

      <FrameDetailViewer frame={detailFrame} onClose={() => setDetailFrameIndex(null)} />
    </div>
  );
};

export default VideoAnalysisPage;
