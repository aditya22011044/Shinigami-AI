import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  Cpu,
  Database,
  Palette,
  RefreshCw,
  RotateCcw,
  Save,
  Sliders,
  Trash2,
  Video,
} from "lucide-react";
import { toast } from "sonner";
import { THEMES } from "@/components/layout/ThemeSelector";
import {
  ConfirmDialog,
  GlassCard,
  GradientButton,
  PageHeader,
  SectionHeader,
  StatusPill,
} from "@/components/shared/UIPrimitives";
import { api } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import type { LLMProviderId } from "@/types/api";
import type { VideoSettings } from "@/types/video";
import { useAppStore } from "@/stores/useAppStore";

export const SettingsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const {
    theme,
    setTheme,
    sidebarCollapsed,
    setSidebarCollapsed,
    reducedMotion,
    setReducedMotion,
    defaultComparisonMode,
    setDefaultComparisonMode,
    setSelectedModelId,
  } = useAppStore();

  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
  });

  const { data: models, refetch: refetchModels } = useQuery({
    queryKey: ["models"],
    queryFn: api.getModels,
  });

  const { data: videoSettingsData } = useQuery({
    queryKey: ["video-settings"],
    queryFn: videoApi.getSettings,
  });

  const { data: videoModels } = useQuery({
    queryKey: ["video-models"],
    queryFn: videoApi.getModels,
  });

  // Only configured (ready) models are surfaced. modern_ai (SwinV2) is used
  // internally as the cascade fallback, so it is never shown as a selectable model.
  const readyImageModels = (models || []).filter(
    (m) => m.status === "ready" && m.model_id !== "modern_ai"
  );
  const readyVideoModels = (videoModels?.models ?? []).filter((m) => m.checkpoint_available);

  const [videoSettings, setVideoSettings] = useState<VideoSettings | null>(null);

  const [authTh, setAuthTh] = useState(0.25);
  const [aiTh, setAiTh] = useState(0.75);
  const [llmProvider, setLlmProvider] = useState<LLMProviderId>("disabled");
  const [llmProviders, setLlmProviders] = useState("gemini,openrouter,groq,nvidia");
  const [llmModel, setLlmModel] = useState("");
  const [enableLlm, setEnableLlm] = useState(true);
  const [enableGradcam, setEnableGradcam] = useState(true);
  const [enableC2pa, setEnableC2pa] = useState(true);
  const [enableForensicVis, setEnableForensicVis] = useState(true);
  const [enableExtShare, setEnableExtShare] = useState(false);
  const [enableDemo, setEnableDemo] = useState(false);
  const [agentTimeout, setAgentTimeout] = useState(60);
  const [agentRetries, setAgentRetries] = useState(1);

  const [confirmClearAll, setConfirmClearAll] = useState(false);

  useEffect(() => {
    if (!settings) return;
    setAuthTh(settings.authentic_threshold);
    setAiTh(settings.ai_generated_threshold);
    setLlmProvider(settings.llm_provider);
    setLlmProviders(settings.llm_providers || "gemini,openrouter,groq,nvidia");
    setLlmModel(settings.llm_model);
    setEnableLlm(settings.enable_llm_explanation);
    setEnableGradcam(settings.enable_gradcam);
    setEnableC2pa(settings.enable_c2pa_verification);
    setEnableForensicVis(settings.enable_forensic_visualizations);
    setEnableExtShare(settings.enable_external_image_sharing);
    setEnableDemo(settings.enable_demo_mode);
    setAgentTimeout(settings.agent_timeout_seconds);
    setAgentRetries(settings.agent_max_retries);
  }, [settings]);

  useEffect(() => {
    if (videoSettingsData) setVideoSettings(videoSettingsData);
  }, [videoSettingsData]);

  const updateVideoSetting = (patch: Partial<VideoSettings>) => {
    setVideoSettings((prev) => (prev ? { ...prev, ...patch } : prev));
  };

  const saveVideoMutation = useMutation({
    mutationFn: (payload: VideoSettings) => videoApi.updateSettings(payload),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["video-settings"] });
      queryClient.invalidateQueries({ queryKey: ["video-models"] });
      setVideoSettings(data);
      toast.success("Video analysis settings saved.");
    },
    onError: () => toast.error("Failed to save video settings."),
  });

  const saveMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.updateSettings(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
      toast.success("Settings saved.");
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Validation failed while saving settings.";
      toast.error(msg);
    },
  });

  const handleSaveBackendSettings = () => {
    if (authTh >= aiTh) {
      toast.error("Authentic threshold must be strictly lower than AI-generated threshold.");
      return;
    }
    saveMutation.mutate({
      authentic_threshold: authTh,
      ai_generated_threshold: aiTh,
      llm_provider: llmProvider,
      llm_providers: llmProviders,
      llm_model: llmModel,
      enable_llm_explanation: enableLlm,
      enable_gradcam: enableGradcam,
      enable_c2pa_verification: enableC2pa,
      enable_forensic_visualizations: enableForensicVis,
      enable_external_image_sharing: enableExtShare,
      enable_demo_mode: enableDemo,
      agent_timeout_seconds: agentTimeout,
      agent_max_retries: agentRetries,
    });
  };

  const handleTestLlm = async () => {
    const res = await api.testLlm();
    if (res.success) {
      toast.success(`LLM reachable (${res.provider}, ${res.latency_ms} ms)`);
    } else {
      toast.warning(res.message);
    }
  };

  const handleRefreshRegistry = async () => {
    await api.refreshModels();
    await refetchModels();
    toast.success("Model registry refreshed.");
  };

  const handleCleanupUnreferenced = async () => {
    const res = await api.cleanupStorage("unreferenced_artifacts", false);
    queryClient.invalidateQueries({ queryKey: ["settings"] });
    toast.success(`Removed ${res.removed_files} unreferenced artifact file(s).`);
  };

  const handleDeleteAllLocal = async () => {
    const res = await api.cleanupStorage("all_data", true);
    queryClient.invalidateQueries({ queryKey: ["settings"] });
    queryClient.invalidateQueries({ queryKey: ["history"] });
    queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    toast.success(`Cleared ${res.removed_files} local files and all investigation records.`);
    setConfirmClearAll(false);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="System Configuration"
        title="Settings"
        subtitle="Configure appearance, model defaults, decision thresholds, LLM integration, and local storage."
        actions={
          <GradientButton
            loading={saveMutation.isPending}
            icon={<Save className="w-4 h-4" />}
            onClick={handleSaveBackendSettings}
          >
            Save Configuration
          </GradientButton>
        }
      />

      {/* Appearance */}
      <GlassCard>
        <SectionHeader
          title="Appearance & Preferences"
          dotColor="#8B5CF6"
          right={<Palette className="w-4 h-4 text-purple-400" />}
        />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div>
            <span className="text-[#A1A6B3] block mb-2">Color Theme</span>
            <div className="grid grid-cols-2 gap-2">
              {THEMES.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTheme(t.id)}
                  className={`px-3 py-2 rounded-xl border text-left flex items-center gap-2 ${
                    theme === t.id
                      ? "border-amber-400 bg-[#1E2028] text-white"
                      : "border-[#23252F] bg-[#17181E] text-[#A1A6B3]"
                  }`}
                >
                  <span className="w-3.5 h-3.5 rounded-full shrink-0" style={{ background: t.gradient }} />
                  <span className="truncate">{t.name}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="text-[#A1A6B3] block mb-2">Default Comparison Mode</span>
            <select
              value={defaultComparisonMode}
              onChange={(e) =>
                setDefaultComparisonMode(e.target.value as "side_by_side" | "slider" | "enhanced_only")
              }
              className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
            >
              <option value="slider">Before / After Slider</option>
              <option value="side_by_side">Side by Side</option>
              <option value="enhanced_only">Enhanced Only</option>
            </select>
          </div>

          <label className="flex items-center justify-between p-3 rounded-xl bg-[#17181E] border border-[#23252F] cursor-pointer">
            <span className="text-[#F4F4F6]">Collapsed Sidebar by Default</span>
            <input
              type="checkbox"
              checked={sidebarCollapsed}
              onChange={(e) => setSidebarCollapsed(e.target.checked)}
              className="accent-amber-400"
            />
          </label>

          <label className="flex items-center justify-between p-3 rounded-xl bg-[#17181E] border border-[#23252F] cursor-pointer">
            <span className="text-[#F4F4F6]">Reduced Motion</span>
            <input
              type="checkbox"
              checked={reducedMotion}
              onChange={(e) => setReducedMotion(e.target.checked)}
              className="accent-amber-400"
            />
          </label>
        </div>
      </GlassCard>

      {/* Detection Models */}
      <GlassCard>
        <SectionHeader
          title="Detection Models"
          dotColor="#F5B81C"
          right={
            <GradientButton
              variant="secondary"
              icon={<RefreshCw className="w-3.5 h-3.5" />}
              onClick={handleRefreshRegistry}
            >
              Refresh Model Registry
            </GradientButton>
          }
        />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {readyImageModels.map((m) => {
            const isDefault = settings?.default_model === m.model_id;
            return (
              <div
                key={m.model_id}
                className="p-4 rounded-2xl bg-[#17181E] border border-[#23252F] flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-[#F4F4F6] flex items-center gap-1.5">
                      <Cpu className="w-4 h-4 text-amber-400" /> {m.display_name}
                    </span>
                    <StatusPill label={m.status.replace(/_/g, " ")} status={m.status} />
                  </div>
                  <div className="mt-2 space-y-1 text-xs text-[#A1A6B3]">
                    <div>Architecture: <span className="font-mono text-[#F4F4F6]">{m.architecture}</span></div>
                    <div>Version: <span className="font-mono">{m.model_version}</span></div>
                    <div>Input: <span className="font-mono">{m.input_size.join("×")}</span></div>
                    <div>Explainability: <span className="font-mono">{m.explainability_method || "None"}</span></div>
                    {m.error_message && (
                      <p className="text-[11px] text-amber-300 pt-1">{m.error_message}</p>
                    )}
                  </div>
                </div>
                <GradientButton
                  variant={isDefault ? "primary" : "secondary"}
                  onClick={() => {
                    setSelectedModelId(m.model_id);
                    saveMutation.mutate({ default_model: m.model_id });
                  }}
                >
                  {isDefault ? "Default Model" : "Set as Default"}
                </GradientButton>
              </div>
            );
          })}
        </div>
      </GlassCard>

      {/* Classification Thresholds & LLM */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard>
          <SectionHeader
            title="Classification Thresholds"
            dotColor="#F472B6"
            right={<Sliders className="w-4 h-4 text-pink-400" />}
          />
          <div className="space-y-4 text-xs">
            <p className="text-[#A1A6B3]">
              Threshold updates apply to future investigations only. Historical reports retain their original settings.
            </p>
            <div>
              <div className="flex justify-between mb-1">
                <span>Likely Authentic Maximum AI Probability</span>
                <span className="font-mono text-emerald-300">{(authTh * 100).toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min={0.05}
                max={0.49}
                step={0.01}
                value={authTh}
                onChange={(e) => setAuthTh(Number(e.target.value))}
                className="w-full accent-emerald-400"
              />
            </div>
            <div>
              <div className="flex justify-between mb-1">
                <span>Likely AI-Generated Minimum AI Probability</span>
                <span className="font-mono text-pink-300">{(aiTh * 100).toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min={0.51}
                max={0.95}
                step={0.01}
                value={aiTh}
                onChange={(e) => setAiTh(Number(e.target.value))}
                className="w-full accent-pink-400"
              />
            </div>
            <div className="flex items-center justify-between pt-2">
              <span className="text-[#686D7A]">
                Calibration: <span className="font-mono text-[#F4F4F6]">{settings?.calibration_status || "uncalibrated"}</span>
              </span>
              <button
                onClick={() => {
                  setAuthTh(0.25);
                  setAiTh(0.75);
                }}
                className="inline-flex items-center gap-1 text-amber-400 hover:text-amber-300"
              >
                <RotateCcw className="w-3 h-3" /> Reset Defaults
              </button>
            </div>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionHeader
            title="LLM & Agent Configuration"
            dotColor="#FB923C"
            right={<Bot className="w-4 h-4 text-orange-400" />}
          />
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-[#686D7A] block mb-1">LLM Provider</label>
                <select
                  value={llmProvider}
                  onChange={(e) => setLlmProvider(e.target.value as LLMProviderId)}
                  className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
                >
                  <option value="disabled">Disabled (Rule-Based Fallback)</option>
                  <option value="chain">Ordered Chain (Gemini → OpenRouter → Groq → NVIDIA)</option>
                  <option value="gemini">Google Gemini (Primary)</option>
                  <option value="openrouter">OpenRouter (Fallback 1)</option>
                  <option value="groq">Groq (Fallback 2 · Text Only)</option>
                  <option value="nvidia">NVIDIA NIM (Fallback 3)</option>
                  <option value="openai">OpenAI-Compatible</option>
                  <option value="azure_openai">Azure OpenAI</option>
                  <option value="ollama">Ollama (Local)</option>
                </select>
              </div>
              <div>
                <label className="text-[#686D7A] block mb-1">Model Identifier</label>
                <input
                  type="text"
                  value={llmModel}
                  onChange={(e) => setLlmModel(e.target.value)}
                  placeholder="e.g. gpt-4o-mini or llama3.2"
                  className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 pt-1">
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableLlm} onChange={(e) => setEnableLlm(e.target.checked)} className="accent-amber-400" />
                Enable LLM Explanation
              </label>
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableGradcam} onChange={(e) => setEnableGradcam(e.target.checked)} className="accent-amber-400" />
                Enable Grad-CAM
              </label>
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableC2pa} onChange={(e) => setEnableC2pa(e.target.checked)} className="accent-amber-400" />
                Enable C2PA Verification
              </label>
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableForensicVis} onChange={(e) => setEnableForensicVis(e.target.checked)} className="accent-amber-400" />
                Forensic Visualizations
              </label>
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableDemo} onChange={(e) => setEnableDemo(e.target.checked)} className="accent-amber-400" />
                Enable Demo Fixture Mode
              </label>
              <label className="flex items-center gap-2 text-[#A1A6B3]">
                <input type="checkbox" checked={enableExtShare} onChange={(e) => setEnableExtShare(e.target.checked)} className="accent-rose-400" />
                External Image Sharing
              </label>
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-[#686D7A]">
                API keys are read solely from backend environment variables.
              </span>
              <GradientButton variant="secondary" onClick={handleTestLlm}>
                Test LLM Connection
              </GradientButton>
            </div>
          </div>
        </GlassCard>
      </div>

      {/* Video Analysis */}
      <GlassCard>
        <SectionHeader
          title="Video Analysis"
          dotColor="#A78BFA"
          right={
            <div className="flex items-center gap-2">
              <Video className="w-4 h-4 text-violet-400" />
              <GradientButton
                variant="secondary"
                loading={saveVideoMutation.isPending}
                icon={<Save className="w-3.5 h-3.5" />}
                onClick={() => videoSettings && saveVideoMutation.mutate(videoSettings)}
              >
                Save Video Settings
              </GradientButton>
            </div>
          }
        />
        {!videoSettings ? (
          <p className="text-xs text-[#686D7A]">Loading video analysis settings…</p>
        ) : (
          <div className="space-y-6 text-xs">
            {/* Video Model Settings */}
            <div>
              <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2 flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-violet-400" /> Video Model Settings
              </h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="text-[#686D7A] block mb-1">Default Video Model</label>
                  <select
                    value={videoSettings.default_model}
                    onChange={(e) => updateVideoSetting({ default_model: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
                  >
                    {readyVideoModels.map((m) => (
                      <option key={m.model_id} value={m.model_id}>
                        {m.display_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <span className="text-[#686D7A] block mb-1">Model Checkpoint Path</span>
                  <span className="font-mono text-[#A1A6B3] break-all">
                    checkpoints/video/{videoSettings.default_model}
                  </span>
                </div>
                <div>
                  <span className="text-[#686D7A] block mb-1">Device Preference</span>
                  <span className="font-mono uppercase text-violet-300">
                    {videoModels?.models?.find((m) => m.model_id === videoSettings.default_model)
                      ?.device || "auto"}
                  </span>
                </div>
              </div>
              <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-2">
                {readyVideoModels.map((m) => (
                  <div
                    key={m.model_id}
                    className="p-3 rounded-xl bg-[#17181E] border border-[#23252F] flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="text-[#F4F4F6] font-semibold truncate">{m.display_name}</div>
                      <div className="text-[11px] text-[#686D7A] font-mono truncate">
                        v{m.model_version} · {m.architecture}
                      </div>
                    </div>
                    <StatusPill label={m.status.replace(/_/g, " ")} status={m.status} />
                  </div>
                ))}
              </div>
              <label className="flex items-center justify-between p-3 mt-3 rounded-xl bg-[#17181E] border border-[#23252F] cursor-pointer">
                <span className="text-[#F4F4F6]">Enable Video Analysis Module</span>
                <input
                  type="checkbox"
                  checked={videoSettings.enabled}
                  onChange={(e) => updateVideoSetting({ enabled: e.target.checked })}
                  className="accent-violet-400"
                />
              </label>
            </div>

            {/* Video Processing Settings */}
            <div>
              <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2 flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5 text-violet-400" /> Video Processing Settings
              </h4>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <label>
                  <span className="text-[#686D7A] block mb-1">Max Upload (MB)</span>
                  <input
                    type="number"
                    value={videoSettings.max_upload_mb}
                    onChange={(e) => updateVideoSetting({ max_upload_mb: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Max Duration (s)</span>
                  <input
                    type="number"
                    value={videoSettings.max_duration_seconds}
                    onChange={(e) =>
                      updateVideoSetting({ max_duration_seconds: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Max Resolution (pixels)</span>
                  <input
                    type="number"
                    value={videoSettings.max_pixels}
                    onChange={(e) => updateVideoSetting({ max_pixels: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Clip Length (frames)</span>
                  <input
                    type="number"
                    value={videoSettings.clip_length}
                    onChange={(e) => updateVideoSetting({ clip_length: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Frame Stride</span>
                  <input
                    type="number"
                    value={videoSettings.frame_stride}
                    onChange={(e) => updateVideoSetting({ frame_stride: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Sampling Strategy</span>
                  <select
                    value={videoSettings.sampling_strategy}
                    onChange={(e) => updateVideoSetting({ sampling_strategy: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
                  >
                    <option value="temporal_clips">Temporal Clips</option>
                    <option value="uniform">Uniform</option>
                    <option value="contiguous">Contiguous</option>
                    <option value="fixed_fps">Fixed FPS</option>
                  </select>
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Max Sampled Frames</span>
                  <input
                    type="number"
                    value={videoSettings.max_sampled_frames}
                    onChange={(e) =>
                      updateVideoSetting({ max_sampled_frames: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
                <label>
                  <span className="text-[#686D7A] block mb-1">Max Clips per Investigation</span>
                  <input
                    type="number"
                    value={videoSettings.max_clips}
                    onChange={(e) => updateVideoSetting({ max_clips: Number(e.target.value) })}
                    className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                  />
                </label>
              </div>
              <p className="text-[11px] text-[#686D7A] mt-2">
                Clip length, frame stride and sampling strategy define model-required preprocessing;
                adjust them only to match the exported model manifest.
              </p>
            </div>

            {/* Decision Settings */}
            <div>
              <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2">Decision Settings</h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[#A1A6B3]">Minimum Class Score</span>
                    <span className="font-mono text-violet-300">
                      {videoSettings.min_class_score.toFixed(2)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0.34}
                    max={0.99}
                    step={0.01}
                    value={videoSettings.min_class_score}
                    onChange={(e) => updateVideoSetting({ min_class_score: Number(e.target.value) })}
                    className="w-full accent-violet-400"
                  />
                </div>
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[#A1A6B3]">Minimum Top-Two Margin</span>
                    <span className="font-mono text-violet-300">
                      {videoSettings.min_class_margin.toFixed(2)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={0.9}
                    step={0.01}
                    value={videoSettings.min_class_margin}
                    onChange={(e) =>
                      updateVideoSetting({ min_class_margin: Number(e.target.value) })
                    }
                    className="w-full accent-violet-400"
                  />
                </div>
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-[#A1A6B3]">Minimum Valid Coverage</span>
                    <span className="font-mono text-violet-300">
                      {videoSettings.min_valid_coverage.toFixed(2)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={videoSettings.min_valid_coverage}
                    onChange={(e) =>
                      updateVideoSetting({ min_valid_coverage: Number(e.target.value) })
                    }
                    className="w-full accent-violet-400"
                  />
                </div>
              </div>
              <p className="text-[11px] text-[#686D7A] mt-2">
                Inconclusive policy: when the top class score or margin falls below these values,
                the assessment is reported as inconclusive rather than forcing a label.
              </p>
            </div>

            {/* Forensics + Explainability */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2">Forensics Settings</h4>
                <div className="grid grid-cols-2 gap-2">
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_optical_flow}
                      onChange={(e) => updateVideoSetting({ enable_optical_flow: e.target.checked })}
                      className="accent-violet-400"
                    />
                    Optical Flow
                  </label>
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_face_tracking}
                      onChange={(e) => updateVideoSetting({ enable_face_tracking: e.target.checked })}
                      className="accent-violet-400"
                    />
                    Face Tracking
                  </label>
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_fft}
                      onChange={(e) => updateVideoSetting({ enable_fft: e.target.checked })}
                      className="accent-violet-400"
                    />
                    FFT Analysis
                  </label>
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_temporal_consistency}
                      onChange={(e) =>
                        updateVideoSetting({ enable_temporal_consistency: e.target.checked })
                      }
                      className="accent-violet-400"
                    />
                    Temporal Consistency
                  </label>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2">Explainability Settings</h4>
                <div className="grid grid-cols-2 gap-2">
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_gradcam}
                      onChange={(e) => updateVideoSetting({ enable_gradcam: e.target.checked })}
                      className="accent-violet-400"
                    />
                    Enable Grad-CAM
                  </label>
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={videoSettings.enable_temporal_occlusion}
                      onChange={(e) =>
                        updateVideoSetting({ enable_temporal_occlusion: e.target.checked })
                      }
                      className="accent-violet-400"
                    />
                    Temporal Occlusion
                  </label>
                  <label>
                    <span className="text-[#686D7A] block mb-1">Max Explanation Frames</span>
                    <input
                      type="number"
                      value={videoSettings.max_explanation_frames}
                      onChange={(e) =>
                        updateVideoSetting({ max_explanation_frames: Number(e.target.value) })
                      }
                      className="w-full px-3 py-2 rounded-xl bg-[#17181E] border border-[#23252F] font-mono text-[#F4F4F6]"
                    />
                  </label>
                  <div>
                    <div className="flex justify-between mb-1">
                      <span className="text-[#686D7A]">Overlay Opacity</span>
                      <span className="font-mono text-violet-300">
                        {videoSettings.overlay_opacity.toFixed(2)}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={videoSettings.overlay_opacity}
                      onChange={(e) => updateVideoSetting({ overlay_opacity: Number(e.target.value) })}
                      className="w-full accent-violet-400"
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Privacy */}
            <div>
              <h4 className="text-xs font-semibold text-[#F4F4F6] mb-2">Privacy Settings</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                <label className="flex items-center justify-between p-3 rounded-xl bg-[#17181E] border border-[#23252F] cursor-pointer">
                  <span className="text-[#F4F4F6]">Local-Only Processing</span>
                  <input
                    type="checkbox"
                    checked={videoSettings.local_only}
                    onChange={(e) => updateVideoSetting({ local_only: e.target.checked })}
                    className="accent-emerald-400"
                  />
                </label>
                <label className="flex items-center justify-between p-3 rounded-xl bg-[#17181E] border border-[#23252F] cursor-pointer">
                  <span className="text-[#F4F4F6]">
                    Allow External Frame Analysis
                    <span className="block text-[10px] text-[#686D7A]">
                      Disabled by default; required before any frame leaves this device.
                    </span>
                  </span>
                  <input
                    type="checkbox"
                    disabled={videoSettings.local_only}
                    checked={videoSettings.allow_external_frame_analysis && !videoSettings.local_only}
                    onChange={(e) =>
                      updateVideoSetting({ allow_external_frame_analysis: e.target.checked })
                    }
                    className="accent-rose-400"
                  />
                </label>
              </div>
            </div>
          </div>
        )}
      </GlassCard>

      {/* Privacy & Storage */}
      <GlassCard>
        <SectionHeader
          title="Privacy & Local Storage"
          dotColor="#34D399"
          right={<Database className="w-4 h-4 text-emerald-400" />}
        />
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="grid grid-cols-3 gap-4 text-xs">
            <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
              <span className="text-[#686D7A] block">Stored Images</span>
              <span className="text-lg font-bold font-mono text-[#F4F4F6]">
                {settings?.storage_summary?.stored_images ?? 0}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
              <span className="text-[#686D7A] block">Investigations</span>
              <span className="text-lg font-bold font-mono text-[#F4F4F6]">
                {settings?.storage_summary?.stored_investigations ?? 0}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
              <span className="text-[#686D7A] block">Disk Usage</span>
              <span className="text-lg font-bold font-mono text-[#F4F4F6]">
                {settings?.storage_summary?.storage_mb ?? 0} MB
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <GradientButton variant="secondary" onClick={handleCleanupUnreferenced}>
              Clean Unreferenced Artifacts
            </GradientButton>
            <GradientButton
              variant="danger"
              icon={<Trash2 className="w-4 h-4" />}
              onClick={() => setConfirmClearAll(true)}
            >
              Delete All Local Data
            </GradientButton>
          </div>
        </div>
      </GlassCard>

      <ConfirmDialog
        open={confirmClearAll}
        danger
        title="Delete All Local Investigation Data?"
        description="This permanently deletes all uploaded original images, enhanced derivatives, Grad-CAM heatmaps, forensic charts, SQLite investigation records, and PDF/JSON reports. This action cannot be undone."
        confirmLabel="Yes, Delete Everything"
        onConfirm={handleDeleteAllLocal}
        onCancel={() => setConfirmClearAll(false)}
      />
    </div>
  );
};
