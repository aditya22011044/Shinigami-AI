import React from "react";
import { AlertTriangle, Cpu, Film, ShieldAlert, ShieldCheck, Waves } from "lucide-react";
import { GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { VideoDetectionResult as VideoDetectionResultData } from "@/types/video";
import { cn, formatDurationMs, formatPercent } from "@/utils/format";

interface VideoDetectionResultProps {
  detection?: VideoDetectionResultData | null;
  isRunning: boolean;
  hasVideo: boolean;
  selectedModelName?: string;
}

const CLASS_META: Record<string, { label: string; color: string }> = {
  authentic: { label: "Authentic", color: "linear-gradient(90deg, #34D399, #F5B81C)" },
  deepfake: { label: "Deepfake", color: "linear-gradient(90deg, #F472B6, #FB7185)" },
  ai_generated: { label: "AI-Generated", color: "linear-gradient(90deg, #A78BFA, #F0ABFC)" },
};

export const VideoDetectionResult: React.FC<VideoDetectionResultProps> = ({
  detection,
  isRunning,
  hasVideo,
  selectedModelName,
}) => {
  const completed = detection?.status === "completed" && detection.predicted_class != null;
  const probs = detection?.class_probabilities || {};
  const order = Object.keys(CLASS_META);
  const topClass = detection?.predicted_class || null;

  const badgeLabel = completed
    ? (CLASS_META[topClass || ""]?.label || topClass || "—").toUpperCase()
    : detection?.status === "model_not_configured"
    ? "MODEL NOT CONFIGURED"
    : detection?.status === "invalid_checkpoint"
    ? "INVALID CHECKPOINT"
    : detection?.status === "failed"
    ? "INFERENCE FAILED"
    : isRunning
    ? "ANALYZING…"
    : hasVideo
    ? "READY FOR ANALYSIS"
    : "AWAITING VIDEO";

  const badgeStatus = completed
    ? topClass === "authentic"
      ? "authentic"
      : "likely_ai_generated"
    : detection?.status === "failed" || detection?.status === "invalid_checkpoint"
    ? "failed"
    : "unverified";

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="2 · Video Detection Result"
        dotColor="#8B5CF6"
        right={<StatusPill label={badgeLabel} status={badgeStatus} />}
      />

      <div className="flex-1 space-y-4">
        {isRunning && !completed && (
          <div className="rounded-xl border border-violet-500/30 bg-violet-500/10 p-3 flex items-center gap-2.5 text-xs text-violet-200">
            <Waves className="w-4 h-4 text-violet-300 shrink-0 animate-pulse" />
            <span>Sampling temporal clips and running three-class classification…</span>
          </div>
        )}

        {detection && detection.status !== "completed" && !isRunning && (
          <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 flex items-start gap-2.5 text-xs text-amber-200">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">
                Classification Unavailable ({detection.status.replace(/_/g, " ")})
              </p>
              <p className="text-amber-200/80 mt-0.5">
                {detection.error ||
                  "No trained video checkpoint is configured. Temporal, metadata and forensic checks still run, but the assessment stays inconclusive."}
              </p>
            </div>
          </div>
        )}

        <div className="space-y-3">
          {order.map((cls) => {
            const meta = CLASS_META[cls];
            const value = probs[cls] ?? 0;
            const isTop = topClass === cls && completed;
            return (
              <div key={cls}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="flex items-center gap-1.5 text-[#A1A6B3]">
                    {cls === "authentic" ? (
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                    ) : (
                      <ShieldAlert className="w-3.5 h-3.5 text-pink-400" />
                    )}
                    {meta.label}
                    {isTop && (
                      <span className="ml-1 px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-200 text-[10px] font-semibold">
                        TOP
                      </span>
                    )}
                  </span>
                  <span
                    className={cn(
                      "font-mono",
                      isTop ? "text-[#F4F4F6] font-semibold" : "text-[#A1A6B3]"
                    )}
                  >
                    {completed ? formatPercent(value) : "—"}
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-[#1E2028] overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{
                      width: completed ? `${value * 100}%` : "0%",
                      background: meta.color,
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
          <Metric label="Top score" value={completed ? formatPercent(detection?.top_class_score) : "—"} />
          <Metric label="Margin" value={completed ? formatPercent(detection?.class_margin) : "—"} />
          <Metric
            label="Coverage"
            value={completed ? formatPercent(detection?.valid_coverage, 0) : "—"}
          />
          <Metric
            label="Clips / Frames"
            value={completed ? `${detection?.analyzed_clips}/${detection?.sampled_frames}` : "—"}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-[#686D7A] font-mono">
          <span className="inline-flex items-center gap-1.5">
            <Film className="w-3.5 h-3.5" />
            {detection?.model_name || selectedModelName || "—"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5" />
            {formatDurationMs(detection?.inference_duration_ms)} · {detection?.inference_device || "cpu"}
          </span>
          <span>
            Policy: score ≥ {formatPercent(detection?.thresholds?.min_class_score ?? 0.75, 0)} · margin ≥{" "}
            {formatPercent(detection?.thresholds?.min_class_margin ?? 0.15, 0)} · or top class &gt;{" "}
            {formatPercent(detection?.thresholds?.decisive_class_score ?? 0.7, 0)}
          </span>
        </div>

        {detection?.limitations && detection.limitations.length > 0 && (
          <div className="rounded-xl bg-[#0D0E12] border border-[#23252F] p-3">
            <span className="text-[10px] uppercase tracking-wider text-[#686D7A] block mb-1">
              Limitations
            </span>
            <ul className="list-disc list-inside space-y-0.5 text-[11px] text-[#A1A6B3]">
              {detection.limitations.map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </GlassCard>
  );
};

const Metric: React.FC<{ label: string; value: React.ReactNode }> = ({ label, value }) => (
  <div className="rounded-xl bg-[#17181E] border border-[#23252F] p-2.5">
    <span className="text-[11px] text-[#686D7A] block">{label}</span>
    <span className="font-mono text-[11px] text-[#F4F4F6] block truncate">{value}</span>
  </div>
);
