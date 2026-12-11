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

  const [authTh, setAuthTh] = useState(0.25);
  const [aiTh, setAiTh] = useState(0.75);
  const [llmProvider, setLlmProvider] = useState<"disabled" | "openai" | "azure_openai" | "ollama" | "nvidia">("disabled");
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
            <span className="text-[#A7B3C8] block mb-2">Color Theme</span>
            <div className="grid grid-cols-2 gap-2">
              {THEMES.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTheme(t.id)}
                  className={`px-3 py-2 rounded-xl border text-left flex items-center gap-2 ${
                    theme === t.id
                      ? "border-cyan-400 bg-[#1B2433] text-white"
                      : "border-[#283344] bg-[#151D2B] text-[#A7B3C8]"
                  }`}
                >
                  <span className="w-3.5 h-3.5 rounded-full shrink-0" style={{ background: t.gradient }} />
                  <span className="truncate">{t.name}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="text-[#A7B3C8] block mb-2">Default Comparison Mode</span>
            <select
              value={defaultComparisonMode}
              onChange={(e) =>
                setDefaultComparisonMode(e.target.value as "side_by_side" | "slider" | "enhanced_only")
              }
              className="w-full px-3 py-2 rounded-xl bg-[#151D2B] border border-[#283344] text-[#F1F5F9]"
            >
              <option value="slider">Before / After Slider</option>
              <option value="side_by_side">Side by Side</option>
              <option value="enhanced_only">Enhanced Only</option>
            </select>
          </div>

          <label className="flex items-center justify-between p-3 rounded-xl bg-[#151D2B] border border-[#283344] cursor-pointer">
            <span className="text-[#F1F5F9]">Collapsed Sidebar by Default</span>
            <input
              type="checkbox"
              checked={sidebarCollapsed}
              onChange={(e) => setSidebarCollapsed(e.target.checked)}
              className="accent-cyan-400"
            />
          </label>

          <label className="flex items-center justify-between p-3 rounded-xl bg-[#151D2B] border border-[#283344] cursor-pointer">
            <span className="text-[#F1F5F9]">Reduced Motion</span>
            <input
              type="checkbox"
              checked={reducedMotion}
              onChange={(e) => setReducedMotion(e.target.checked)}
              className="accent-cyan-400"
            />
          </label>
        </div>
      </GlassCard>

      {/* Detection Models */}
      <GlassCard>
        <SectionHeader
          title="Detection Models"
          dotColor="#22D3EE"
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
          {(models || []).map((m) => {
            const isDefault = settings?.default_model === m.model_id;
            return (
              <div
                key={m.model_id}
                className="p-4 rounded-2xl bg-[#151D2B] border border-[#283344] flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-[#F1F5F9] flex items-center gap-1.5">
                      <Cpu className="w-4 h-4 text-cyan-400" /> {m.display_name}
                    </span>
                    <StatusPill label={m.status.replace(/_/g, " ")} status={m.status} />
                  </div>
                  <div className="mt-2 space-y-1 text-xs text-[#A7B3C8]">
                    <div>Architecture: <span className="font-mono text-[#F1F5F9]">{m.architecture}</span></div>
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
            <p className="text-[#A7B3C8]">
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
              <span className="text-[#64748B]">
                Calibration: <span className="font-mono text-[#F1F5F9]">{settings?.calibration_status || "uncalibrated"}</span>
              </span>
              <button
                onClick={() => {
                  setAuthTh(0.25);
                  setAiTh(0.75);
                }}
                className="inline-flex items-center gap-1 text-cyan-400 hover:text-cyan-300"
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
                <label className="text-[#64748B] block mb-1">LLM Provider</label>
                <select
                  value={llmProvider}
                  onChange={(e) => setLlmProvider(e.target.value as typeof llmProvider)}
                  className="w-full px-3 py-2 rounded-xl bg-[#151D2B] border border-[#283344] text-[#F1F5F9]"
                >
                  <option value="disabled">Disabled (Rule-Based Fallback)</option>
                  <option value="openai">OpenAI-Compatible</option>
                  <option value="azure_openai">Azure OpenAI</option>
                  <option value="ollama">Ollama (Local)</option>
                  <option value="nvidia">NVIDIA NIM (OpenAI-Compatible)</option>
                </select>
              </div>
              <div>
                <label className="text-[#64748B] block mb-1">Model Identifier</label>
                <input
                  type="text"
                  value={llmModel}
                  onChange={(e) => setLlmModel(e.target.value)}
                  placeholder="e.g. gpt-4o-mini or llama3.2"
                  className="w-full px-3 py-2 rounded-xl bg-[#151D2B] border border-[#283344] font-mono text-[#F1F5F9]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 pt-1">
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableLlm} onChange={(e) => setEnableLlm(e.target.checked)} className="accent-cyan-400" />
                Enable LLM Explanation
              </label>
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableGradcam} onChange={(e) => setEnableGradcam(e.target.checked)} className="accent-cyan-400" />
                Enable Grad-CAM
              </label>
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableC2pa} onChange={(e) => setEnableC2pa(e.target.checked)} className="accent-cyan-400" />
                Enable C2PA Verification
              </label>
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableForensicVis} onChange={(e) => setEnableForensicVis(e.target.checked)} className="accent-cyan-400" />
                Forensic Visualizations
              </label>
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableDemo} onChange={(e) => setEnableDemo(e.target.checked)} className="accent-amber-400" />
                Enable Demo Fixture Mode
              </label>
              <label className="flex items-center gap-2 text-[#A7B3C8]">
                <input type="checkbox" checked={enableExtShare} onChange={(e) => setEnableExtShare(e.target.checked)} className="accent-rose-400" />
                External Image Sharing
              </label>
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-[#64748B]">
                API keys are read solely from backend environment variables.
              </span>
              <GradientButton variant="secondary" onClick={handleTestLlm}>
                Test LLM Connection
              </GradientButton>
            </div>
          </div>
        </GlassCard>
      </div>

      {/* Privacy & Storage */}
      <GlassCard>
        <SectionHeader
          title="Privacy & Local Storage"
          dotColor="#34D399"
          right={<Database className="w-4 h-4 text-emerald-400" />}
        />
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="grid grid-cols-3 gap-4 text-xs">
            <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
              <span className="text-[#64748B] block">Stored Images</span>
              <span className="text-lg font-bold font-mono text-[#F1F5F9]">
                {settings?.storage_summary?.stored_images ?? 0}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
              <span className="text-[#64748B] block">Investigations</span>
              <span className="text-lg font-bold font-mono text-[#F1F5F9]">
                {settings?.storage_summary?.stored_investigations ?? 0}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
              <span className="text-[#64748B] block">Disk Usage</span>
              <span className="text-lg font-bold font-mono text-[#F1F5F9]">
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
