import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, FlaskConical, Play, SlidersHorizontal } from "lucide-react";
import { toast } from "sonner";
import { AgentActivityCard } from "@/components/analysis/AgentActivityCard";
import { DetectionResultCard } from "@/components/analysis/DetectionResultCard";
import { FinalAssessmentCard } from "@/components/analysis/FinalAssessmentCard";
import { GradCAMCard } from "@/components/analysis/GradCAMCard";
import { MetadataProvenanceCard } from "@/components/analysis/MetadataProvenanceCard";
import { OriginalImageCard } from "@/components/analysis/OriginalImageCard";
import { GradientButton, PageHeader, StatusPill } from "@/components/shared/UIPrimitives";
import { API_BASE_URL, api, resolveApiAssetUrl } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import type { AgentExecution, FullAnalysisResponse, WorkflowEvent } from "@/types/api";

const INITIAL_AGENTS: AgentExecution[] = [
  { agent_id: "detection_agent", agent_name: "Detection Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
  { agent_id: "metadata_agent", agent_name: "Metadata Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
  { agent_id: "forensic_agent", agent_name: "Forensic Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
  { agent_id: "explainability_agent", agent_name: "Explainability Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
  { agent_id: "llm_analysis_agent", agent_name: "LLM Analysis Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
  { agent_id: "report_agent", agent_name: "Report Agent", status: "pending", task: "Queued", responsibilities: [], tools_executed: [], evidence_ids: [], warnings: [] },
];

export const AnalysisPage: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const urlAnalysisId = searchParams.get("analysisId");

  const {
    activeImage,
    setActiveImage,
    activeAnalysisId,
    setActiveAnalysisId,
    selectedModelId,
    heatmapColormap,
  } = useAppStore();

  const [liveAgents, setLiveAgents] = useState<AgentExecution[]>([]);
  const [sseConnected, setSseConnected] = useState(false);
  const [demoResult, setDemoResult] = useState<FullAnalysisResponse | null>(null);
  const [starting, setStarting] = useState(false);
  const [regeneratingXai, setRegeneratingXai] = useState(false);
  const startingRef = useRef(false);

  const effectiveAnalysisId = urlAnalysisId || activeAnalysisId;

  const { data: models } = useQuery({
    queryKey: ["models"],
    queryFn: api.getModels,
    staleTime: 30000,
  });

  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
    staleTime: 30000,
  });

  const {
    data: analysisData,
    refetch: refetchAnalysis,
  } = useQuery({
    queryKey: ["analysis", effectiveAnalysisId],
    queryFn: () => api.getAnalysis(effectiveAnalysisId!),
    enabled: Boolean(effectiveAnalysisId) && !demoResult,
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      if (st === "pending" || st === "running") return 2000;
      return false;
    },
  });

  // Restore image when opening from History
  useEffect(() => {
    if (urlAnalysisId && analysisData?.image_id && activeImage?.image_id !== analysisData.image_id) {
      api
        .getImageInfo(analysisData.image_id)
        .then((img) => {
          useAppStore.setState({ activeImage: img, activeAnalysisId: urlAnalysisId });
        })
        .catch(() => {});
    }
  }, [urlAnalysisId, analysisData?.image_id, activeImage?.image_id]);

  // Pre-analysis metadata extraction when an image is uploaded
  const { data: standaloneMeta } = useQuery({
    queryKey: ["metadata", activeImage?.image_id],
    queryFn: () => api.getMetadata(activeImage!.image_id),
    enabled: Boolean(activeImage?.image_id) && !analysisData?.metadata && !demoResult,
  });

  // Real-time SSE listener
  useEffect(() => {
    if (!effectiveAnalysisId || demoResult) return;
    if (
      analysisData &&
      ["completed", "partial", "failed"].includes(analysisData.status)
    ) {
      setSseConnected(false);
      return;
    }

    const url = `${API_BASE_URL}/analyses/${effectiveAnalysisId}/events`;
    const es = new EventSource(url);
    setSseConnected(true);

    const handleEvent = (raw: MessageEvent) => {
      try {
        const evt: WorkflowEvent = JSON.parse(raw.data);
        if (evt.agent_id) {
          setLiveAgents((prev) => {
            const base = prev.length ? prev : [...INITIAL_AGENTS];
            return base.map((a) =>
              a.agent_id === evt.agent_id
                ? {
                    ...a,
                    status: evt.status as AgentExecution["status"],
                    started_at:
                      evt.event_type === "agent.started" ? evt.timestamp : a.started_at,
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
          refetchAnalysis();
          queryClient.invalidateQueries({ queryKey: ["dashboard"] });
          queryClient.invalidateQueries({ queryKey: ["history"] });
        }
      } catch {
        // Ignore malformed keepalive
      }
    };

    const eventNames = [
      "analysis.started",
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
    eventNames.forEach((n) => es.addEventListener(n, handleEvent));

    es.onerror = () => {
      setSseConnected(false);
      es.close();
    };

    return () => {
      es.close();
      setSseConnected(false);
    };
  }, [effectiveAnalysisId, analysisData?.status, demoResult, refetchAnalysis, queryClient]);

  const handleAnalyze = async () => {
    if (!activeImage || startingRef.current) return;
    startingRef.current = true;
    setDemoResult(null);
    setStarting(true);
    setLiveAgents(INITIAL_AGENTS);
    try {
      const resp = await api.startAnalysis({
        image_id: activeImage.image_id,
        model_id: selectedModelId,
        image_variant: activeImage.variant_type === "enhanced" ? "enhanced" : "original",
        enable_explainability: true,
        enable_forensics: true,
        enable_llm: true,
        colormap: heatmapColormap,
        target_class: "ai_generated",
      });
      setActiveAnalysisId(resp.analysis_id);
      navigate("/analysis", { replace: true });
      toast.info("Multi-agent investigation started.");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Failed to start investigation.";
      toast.error(msg);
    } finally {
      setStarting(false);
      startingRef.current = false;
    }
  };

  const handleLoadDemo = async () => {
    try {
      const demo = await api.getDemoInvestigation();
      setDemoResult(demo);
      toast.info("Loaded illustrative Demonstration Mode fixture.");
    } catch {
      toast.error("Enable Demonstration Mode in Settings first.");
    }
  };

  const handleRegenerateExplainability = async (opts: { colormap: string; targetClass: string }) => {
    if (!effectiveAnalysisId || demoResult) return;
    setRegeneratingXai(true);
    try {
      await api.regenerateExplainability(effectiveAnalysisId, {
        colormap: opts.colormap,
        target_class: opts.targetClass,
        overlay_opacity: useAppStore.getState().overlayOpacity / 100,
      });
      await refetchAnalysis();
      toast.success(`Updated Grad-CAM (${opts.colormap}, target: ${opts.targetClass})`);
    } catch {
      toast.error("Failed to regenerate Grad-CAM.");
    } finally {
      setRegeneratingXai(false);
    }
  };

  const displayResult = demoResult || analysisData || null;
  const activeModel = models?.find((m) => m.model_id === selectedModelId);
  const isRunning =
    starting || displayResult?.status === "pending" || displayResult?.status === "running";

  const displayAgents =
    displayResult?.agent_executions && displayResult.agent_executions.length > 0
      ? displayResult.agent_executions
      : liveAgents.length > 0
      ? liveAgents
      : INITIAL_AGENTS;

  const originalPreviewUrl = activeImage ? resolveApiAssetUrl(activeImage.preview_url) : undefined;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Neural & Provenance Lab"
        title="Image Analysis"
        subtitle="Upload an original image. It is never modified or overwritten."
        actions={
          <>
            {activeModel && (
              <StatusPill
                label={`${activeModel.display_name}: ${activeModel.status.replace(/_/g, " ")}`}
                status={activeModel.status}
              />
            )}
            {settings?.enable_demo_mode && (
              <GradientButton
                variant="secondary"
                icon={<FlaskConical className="w-4 h-4 text-amber-400" />}
                onClick={handleLoadDemo}
              >
                Demo Fixture
              </GradientButton>
            )}
            <GradientButton
              variant="secondary"
              disabled={!activeImage}
              tooltip="Upload an image first to open the Enhancement workspace"
              icon={<SlidersHorizontal className="w-4 h-4" />}
              onClick={() => navigate("/enhancement")}
            >
              Sharpen Image
            </GradientButton>
            <GradientButton
              disabled={!activeImage || isRunning}
              loading={isRunning}
              tooltip="Upload an image first to run investigation"
              icon={<Play className="w-4 h-4" />}
              onClick={handleAnalyze}
            >
              Analyze Image
            </GradientButton>
          </>
        }
      />

      {displayResult?.is_demo && (
        <div className="rounded-2xl border border-amber-500/50 bg-amber-500/15 px-4 py-3 flex items-center justify-between gap-3 text-xs text-amber-200">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              <strong>DEMO DATA:</strong> Showing illustrative UI fixtures (sample 92% AI probability). Not a real model prediction.
            </span>
          </div>
          <button
            onClick={() => setDemoResult(null)}
            className="px-2.5 py-1 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 font-medium"
          >
            Exit Demo
          </button>
        </div>
      )}

      {/* ROW 1: Original Image (4 cols) | Detection Result (8 cols) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4">
          <OriginalImageCard />
        </div>
        <div className="xl:col-span-8">
          <DetectionResultCard
            detection={displayResult?.detection}
            hasImage={Boolean(activeImage)}
            isRunning={Boolean(isRunning)}
            selectedModelName={activeModel?.display_name}
          />
        </div>
      </div>

      {/* ROW 2: Explainability Grad-CAM (12 cols) */}
      <GradCAMCard
        explainability={displayResult?.explainability}
        originalUrl={originalPreviewUrl}
        onRegenerate={effectiveAnalysisId && !demoResult ? handleRegenerateExplainability : undefined}
        regenerating={regeneratingXai}
      />

      {/* ROW 3: Agent Activity (4 cols) | Metadata and Provenance (8 cols) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-4">
          <AgentActivityCard
            agents={displayAgents}
            isRunning={Boolean(isRunning)}
            sseConnected={sseConnected}
          />
        </div>
        <div className="xl:col-span-8">
          <MetadataProvenanceCard
            analysis={displayResult}
            standaloneMetadata={standaloneMeta}
            standaloneProvenance={standaloneMeta?.provenance}
            imageId={activeImage?.image_id}
          />
        </div>
      </div>

      {/* ROW 4: Final Assessment (12 cols) */}
      <FinalAssessmentCard analysis={displayResult} />
    </div>
  );
};
