import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Cpu } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ModelInfo } from "@/types/api";
import { cn } from "@/utils/format";

const SHORT_NAMES: Record<string, string> = {
  efficientnet_b0: "EfficientNet",
  convnext_tiny: "ConvNeXt",
  vit_b_16: "ViT",
};

const STATUS_DISPLAY: Record<string, { text: string; dot: string }> = {
  ready: { text: "Ready", dot: "bg-emerald-400" },
  loading: { text: "Loading", dot: "bg-cyan-400" },
  model_not_configured: { text: "Model not configured", dot: "bg-amber-400" },
  invalid_checkpoint: { text: "Invalid checkpoint", dot: "bg-rose-400" },
  unsupported_configuration: { text: "Unsupported config", dot: "bg-rose-400" },
  model_error: { text: "Model error", dot: "bg-rose-400" },
};

export const ModelSelector: React.FC<{ collapsed?: boolean }> = ({ collapsed }) => {
  const { selectedModelId, setSelectedModelId } = useAppStore();
  const { data: models } = useQuery<ModelInfo[]>({
    queryKey: ["models"],
    queryFn: api.getModels,
    staleTime: 30_000,
    retry: 1,
  });

  const active = models?.find((m) => m.model_id === selectedModelId) || models?.[0];
  const st = STATUS_DISPLAY[active?.status || "model_not_configured"] || STATUS_DISPLAY.model_not_configured;

  if (collapsed) {
    return (
      <div
        className="p-2 rounded-xl bg-[#111827] border border-[#283344] flex flex-col items-center gap-1.5"
        title={`Model: ${active?.display_name || selectedModelId} (${st.text})`}
      >
        <Cpu className="w-4 h-4 text-cyan-400" />
        <span className={cn("w-2 h-2 rounded-full", st.dot)} />
      </div>
    );
  }

  return (
    <div className="p-3 rounded-2xl bg-[#111827] border border-[#283344] space-y-2.5">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
          Detection Model
        </span>
        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#1B2433] text-[#A7B3C8] uppercase">
          {active?.device || "cpu"}
        </span>
      </div>

      <div>
        <div className="text-xs font-semibold text-[#F1F5F9] truncate">
          {active?.display_name || "EfficientNet-B0"}
        </div>
        <div className="flex items-center gap-1.5 mt-1">
          <span className={cn("w-1.5 h-1.5 rounded-full shrink-0", st.dot)} />
          <span className="text-[11px] text-[#A7B3C8] truncate">{st.text}</span>
          {active?.model_version && active.model_version !== "unconfigured" && (
            <span className="text-[10px] font-mono text-[#64748B] ml-auto">
              v{active.model_version}
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-1">
        {(models || [
          { model_id: "efficientnet_b0", status: "model_not_configured" },
          { model_id: "convnext_tiny", status: "model_not_configured" },
          { model_id: "vit_b_16", status: "model_not_configured" },
        ]).map((m) => {
          const isSelected = m.model_id === selectedModelId;
          const isReady = m.status === "ready";
          return (
            <button
              key={m.model_id}
              onClick={() => setSelectedModelId(m.model_id)}
              title={`${SHORT_NAMES[m.model_id] || m.model_id}: ${STATUS_DISPLAY[m.status]?.text || m.status}`}
              className={cn(
                "px-1.5 py-1.5 rounded-lg text-[10px] font-medium transition-all truncate border",
                isSelected
                  ? "gradient-bg-theme text-white border-transparent shadow-sm"
                  : isReady
                  ? "bg-[#1B2433] text-[#F1F5F9] border-[#283344] hover:border-[#3E4F69]"
                  : "bg-[#151D2B] text-[#64748B] border-[#283344]/70 hover:text-[#A7B3C8]"
              )}
            >
              {SHORT_NAMES[m.model_id] || m.model_id}
            </button>
          );
        })}
      </div>
    </div>
  );
};
