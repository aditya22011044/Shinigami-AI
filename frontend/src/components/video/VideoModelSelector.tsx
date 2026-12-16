import React from "react";
import { AlertTriangle, Brain, Scan, Sparkles, Waves } from "lucide-react";
import { GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { VideoModelInfo } from "@/types/video";
import { cn } from "@/utils/format";

interface VideoModelSelectorProps {
  models: VideoModelInfo[];
  selectedModelId: string;
  onSelect: (modelId: string) => void;
  enableExplainability: boolean;
  enableForensics: boolean;
  enableLlm: boolean;
  onToggle: (key: "explainability" | "forensics" | "llm", value: boolean) => void;
  disabled?: boolean;
}

const ARCH_ICONS: Record<string, React.ElementType> = {
  efficientnet_temporal_pooling: Waves,
  efficientnet_bilstm: Brain,
  videomae: Sparkles,
  faceforensics_subtype: Scan,
};

export const VideoModelSelector: React.FC<VideoModelSelectorProps> = ({
  models,
  selectedModelId,
  onSelect,
  enableExplainability,
  enableForensics,
  enableLlm,
  onToggle,
  disabled,
}) => {
  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader title="Video Model" dotColor="#8B5CF6" />

      <div className="space-y-2.5">
        {models.length === 0 && (
          <p className="text-xs text-[#64748B]">No video models registered.</p>
        )}
        {models.map((m) => {
          const Icon = ARCH_ICONS[m.architecture] || Waves;
          const selected = m.model_id === selectedModelId;
          const unavailable = !m.checkpoint_available;
          return (
            <button
              key={m.model_id}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(m.model_id)}
              className={cn(
                "w-full text-left rounded-xl border p-3 transition-all duration-150",
                selected
                  ? "border-violet-400/60 bg-violet-500/10 shadow-[0_0_18px_rgba(139,92,246,0.15)]"
                  : "border-[#283344] bg-[#151D2B] hover:border-violet-400/40",
                disabled && "opacity-60 cursor-not-allowed"
              )}
            >
              <div className="flex items-center gap-2.5">
                <div
                  className={cn(
                    "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
                    selected
                      ? "bg-violet-500/20 border-violet-400/50"
                      : "bg-[#1B2433] border-[#283344]"
                  )}
                >
                  <Icon className={cn("w-4 h-4", selected ? "text-violet-300" : "text-[#A7B3C8]")} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-[#F1F5F9] truncate">{m.display_name}</p>
                  <p className="text-[10px] text-[#64748B] font-mono truncate">
                    {m.architecture} · v{m.model_version}
                  </p>
                </div>
                <StatusPill
                  label={unavailable ? "not configured" : m.status.replace(/_/g, " ")}
                  status={unavailable ? "model_not_configured" : m.status}
                />
              </div>
              {selected && (
                <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] font-mono text-[#A7B3C8]">
                  <span className="px-1.5 py-0.5 rounded bg-[#0D1320] border border-[#283344]">
                    {m.required_frame_count} frames
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-[#0D1320] border border-[#283344]">
                    stride {m.frame_stride}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-[#0D1320] border border-[#283344]">
                    {m.aggregation}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-[#0D1320] border border-[#283344]">
                    {m.device}
                  </span>
                </div>
              )}
            </button>
          );
        })}
      </div>

      {models.length > 0 &&
        !models.find((m) => m.model_id === selectedModelId)?.checkpoint_available && (
          <div className="mt-3 rounded-xl border border-amber-500/35 bg-amber-500/10 p-2.5 flex items-start gap-2 text-[11px] text-amber-200">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
            <span>
              No trained checkpoint for this model. The investigation still runs metadata, forensic
              and workflow stages, but the classification stays <strong>inconclusive</strong>.
            </span>
          </div>
        )}

      <div className="mt-4 pt-4 border-t border-[#283344]/70 space-y-2">
        <p className="text-[10px] uppercase tracking-wider text-[#64748B] font-semibold mb-1">
          Investigation Options
        </p>
        <OptionToggle
          label="Grad-CAM Explainability"
          checked={enableExplainability}
          disabled={disabled}
          onChange={(v) => onToggle("explainability", v)}
        />
        <OptionToggle
          label="Forensic Measurements"
          checked={enableForensics}
          disabled={disabled}
          onChange={(v) => onToggle("forensics", v)}
        />
        <OptionToggle
          label="LLM Narrative"
          checked={enableLlm}
          disabled={disabled}
          onChange={(v) => onToggle("llm", v)}
        />
      </div>
    </GlassCard>
  );
};

const OptionToggle: React.FC<{
  label: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (v: boolean) => void;
}> = ({ label, checked, disabled, onChange }) => (
  <label
    className={cn(
      "flex items-center justify-between gap-3 text-xs text-[#A7B3C8] cursor-pointer",
      disabled && "opacity-60 cursor-not-allowed"
    )}
  >
    <span>{label}</span>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        "relative w-9 h-5 rounded-full transition-colors shrink-0",
        checked ? "bg-violet-500/70" : "bg-[#1B2433] border border-[#283344]"
      )}
    >
      <span
        className={cn(
          "absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform",
          checked && "translate-x-4"
        )}
      />
    </button>
  </label>
);
