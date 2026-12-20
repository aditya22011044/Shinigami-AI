import React, { useState } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, ChevronDown, ChevronUp, Cpu, GitBranch, ShieldAlert, ShieldCheck } from "lucide-react";
import { GlassCard, LoadingSkeleton, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { DetectionResult } from "@/types/api";
import { cn, formatDurationMs, formatPercent } from "@/utils/format";

interface DetectionResultCardProps {
  detection?: DetectionResult | null;
  hasImage: boolean;
  isRunning: boolean;
  selectedModelName?: string;
}

export const DetectionResultCard: React.FC<DetectionResultCardProps> = ({
  detection,
  hasImage,
  isRunning,
  selectedModelName,
}) => {
  const [showDetails, setShowDetails] = useState(false);

  const aiProb = detection?.ai_probability ?? null;
  const authProb = detection?.authentic_probability ?? null;
  const isCompleted = detection?.status === "completed" && aiProb !== null;
  const pred = detection?.prediction;

  const pct = isCompleted ? Math.round(aiProb * 1000) / 10 : 0;
  const radius = 68;
  const circumference = 2 * Math.PI * radius;
  const strokeOffset = isCompleted ? circumference * (1 - aiProb) : circumference;

  const ringGradientId =
    pred === "likely_authentic"
      ? "grad-authentic"
      : pred === "likely_ai_generated"
      ? "grad-ai"
      : "grad-inconclusive";

  const badgeLabel =
    pred === "likely_ai_generated"
      ? "LIKELY AI-GENERATED"
      : pred === "likely_authentic"
      ? "LIKELY AUTHENTIC"
      : pred === "inconclusive"
      ? "INCONCLUSIVE"
      : detection?.status === "model_not_configured"
      ? "MODEL NOT CONFIGURED"
      : detection?.status === "invalid_checkpoint"
      ? "INVALID CHECKPOINT"
      : detection?.status === "failed"
      ? "INFERENCE FAILED"
      : isRunning
      ? "ANALYZING..."
      : hasImage
      ? "READY FOR ANALYSIS"
      : "AWAITING IMAGE";

  const badgeStatus =
    pred === "likely_ai_generated"
      ? "likely_ai_generated"
      : pred === "likely_authentic"
      ? "authentic"
      : pred === "inconclusive"
      ? "inconclusive"
      : detection?.status === "failed" || detection?.status === "invalid_checkpoint"
      ? "failed"
      : "unverified";

  const family = detection?.generator_family;
  const familyLabel: Record<string, string> = {
    gan: "AI-Generated · GAN family",
    modern_ai: "AI-Generated · Modern AI tool",
    real: "Real / Authentic",
    unknown: "Inconclusive generator family",
  };
  const familyColor: Record<string, string> = {
    gan: "border-pink-500/40 bg-pink-500/10 text-pink-200",
    modern_ai: "border-fuchsia-500/40 bg-fuchsia-500/10 text-fuchsia-200",
    real: "border-emerald-500/40 bg-emerald-500/10 text-emerald-200",
    unknown: "border-amber-500/40 bg-amber-500/10 text-amber-200",
  };

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="2 · Detection Result"
        dotColor="#F472B6"
        right={<StatusPill label={badgeLabel} status={badgeStatus} />}
      />

      {isRunning && !isCompleted ? (
        <div className="flex-1 grid grid-cols-1 md:grid-cols-12 gap-6 items-center py-4">
          <div className="md:col-span-5 flex justify-center">
            <LoadingSkeleton className="w-44 h-44 rounded-full" />
          </div>
          <div className="md:col-span-7 space-y-4">
            <LoadingSkeleton className="h-6 w-48" />
            <LoadingSkeleton className="h-4 w-full" />
            <LoadingSkeleton className="h-4 w-5/6" />
            <LoadingSkeleton className="h-16 w-full" />
          </div>
        </div>
      ) : (
        <div className="flex-1 grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
          {/* Left: Probability Ring */}
          <div className="md:col-span-5 flex flex-col items-center justify-center py-2">
            <div
              className="relative w-44 h-44 flex items-center justify-center"
              role="img"
              aria-label={
                isCompleted
                  ? `AI-generated probability ${formatPercent(aiProb)}`
                  : "AI-generated probability not analyzed"
              }
            >
              <svg className="w-full h-full -rotate-90" viewBox="0 0 160 160">
                <defs>
                  <linearGradient id="grad-ai" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#F472B6" />
                    <stop offset="50%" stopColor="#FB923C" />
                    <stop offset="100%" stopColor="#FACC15" />
                  </linearGradient>
                  <linearGradient id="grad-authentic" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#34D399" />
                    <stop offset="100%" stopColor="#10B981" />
                  </linearGradient>
                  <linearGradient id="grad-inconclusive" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#FACC15" />
                    <stop offset="100%" stopColor="#8B5CF6" />
                  </linearGradient>
                </defs>
                <circle
                  cx="80"
                  cy="80"
                  r={radius}
                  fill="none"
                  stroke="#1E2028"
                  strokeWidth="12"
                />
                {isCompleted && (
                  <motion.circle
                    cx="80"
                    cy="80"
                    r={radius}
                    fill="none"
                    stroke={`url(#${ringGradientId})`}
                    strokeWidth="12"
                    strokeLinecap="round"
                    strokeDasharray={circumference}
                    initial={{ strokeDashoffset: circumference }}
                    animate={{ strokeDashoffset: strokeOffset }}
                    transition={{ duration: 0.6, ease: "easeOut" }}
                    style={{
                      filter:
                        pred === "likely_ai_generated"
                          ? "drop-shadow(0 0 8px rgba(244,114,182,0.4))"
                          : pred === "likely_authentic"
                          ? "drop-shadow(0 0 8px rgba(52,211,153,0.4))"
                          : "drop-shadow(0 0 8px rgba(250,204,21,0.35))",
                    }}
                  />
                )}
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="text-[38px] font-bold tracking-tight leading-none font-mono text-[#F4F4F6]">
                  {isCompleted ? `${pct.toFixed(1)}%` : "—"}
                </span>
                <span className="text-xs text-[#A1A6B3] mt-1.5">
                  {isCompleted ? "AI probability" : "Not analyzed"}
                </span>
              </div>
            </div>
          </div>

          {/* Right: Classification Details */}
          <div className="md:col-span-7 space-y-4">
            {detection && detection.status !== "completed" && (
              <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 flex items-start gap-2.5 text-xs text-amber-200">
                <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">
                    Classification Unavailable ({detection.status.replace(/_/g, " ")})
                  </p>
                  <p className="text-amber-200/80 mt-0.5">
                    {detection.error ||
                      "No trained checkpoint is configured for this model. Metadata and forensic checks still run."}
                  </p>
                </div>
              </div>
            )}

            {/* Progress Bars */}
            <div className="space-y-3">
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="flex items-center gap-1.5 text-[#A1A6B3]">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                    Real / Authentic Probability
                  </span>
                  <span className="font-mono text-[#F4F4F6]">
                    {isCompleted ? formatPercent(authProb) : "—"}
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-[#1E2028] overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{
                      width: isCompleted ? `${(authProb || 0) * 100}%` : "0%",
                      background: "linear-gradient(90deg, #10B981, #34D399)",
                    }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="flex items-center gap-1.5 text-[#A1A6B3]">
                    <ShieldAlert className="w-3.5 h-3.5 text-pink-400" />
                    AI-Generated Probability
                  </span>
                  <span className="font-mono text-[#F4F4F6]">
                    {isCompleted ? formatPercent(aiProb) : "—"}
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-[#1E2028] overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{
                      width: isCompleted ? `${(aiProb || 0) * 100}%` : "0%",
                      background: "linear-gradient(90deg, #F472B6, #FB923C)",
                    }}
                  />
                </div>
              </div>
            </div>

            {/* Key Metrics Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs pt-1">
              <div className="rounded-xl bg-[#17181E] border border-[#23252F] p-2.5">
                <span className="text-[11px] text-[#686D7A] block">Model</span>
                <span className="font-medium text-[#F4F4F6] truncate block">
                  {detection?.model_name || selectedModelName || "EfficientNet-B0"}
                </span>
              </div>
              <div className="rounded-xl bg-[#17181E] border border-[#23252F] p-2.5">
                <span className="text-[11px] text-[#686D7A] block">Calibration</span>
                <span className="font-mono text-[11px] text-[#F4F4F6] truncate block">
                  {detection?.calibration_status || "uncalibrated"}
                </span>
              </div>
              <div className="rounded-xl bg-[#17181E] border border-[#23252F] p-2.5">
                <span className="text-[11px] text-[#686D7A] block">Latency · Device</span>
                <span className="font-mono text-[11px] text-[#F4F4F6] block">
                  {formatDurationMs(detection?.inference_duration_ms)} · {detection?.device || "cpu"}
                </span>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-[#686D7A] font-mono">
                Thresholds: Authentic ≤ {((detection?.thresholds?.authentic ?? 0.25) * 100).toFixed(0)}% · AI ≥{" "}
                {((detection?.thresholds?.ai_generated ?? 0.75) * 100).toFixed(0)}%
              </span>
              <button
                type="button"
                onClick={() => setShowDetails((s) => !s)}
                className="inline-flex items-center gap-1 text-xs text-amber-400 hover:text-amber-300"
              >
                <Cpu className="w-3.5 h-3.5" />
                Model Details
                {showDetails ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>
            </div>

            {detection?.detection_mode === "cascade" && (
              <div className="rounded-xl bg-[#0D0E12] border border-[#23252F] p-3 space-y-2">
                <div className="flex items-center gap-2 text-[11px] text-[#686D7A]">
                  <GitBranch className="w-3.5 h-3.5 text-amber-400" />
                  <span className="font-semibold uppercase tracking-wider">Cascade Routing</span>
                </div>
                {family && (
                  <span
                    className={cn(
                      "inline-flex items-center gap-1.5 px-2 py-1 rounded-lg border text-[11px] font-medium",
                      familyColor[family] || familyColor.unknown
                    )}
                  >
                    {familyLabel[family] || family}
                  </span>
                )}
                {detection.generator_attribution && (
                  <p className="text-[11px] text-[#A1A6B3] leading-snug">{detection.generator_attribution}</p>
                )}
                {detection.cascade_stages && detection.cascade_stages.length > 0 && (
                  <div className="space-y-1 pt-1 border-t border-[#23252F]/60">
                    {detection.cascade_stages.map((s, i) => (
                      <div
                        key={i}
                        className="flex items-center justify-between gap-2 text-[10px] font-mono text-[#A1A6B3]"
                      >
                        <span className="truncate">
                          {s.stage === "gan_gate" ? "1 · GAN gate" : "2 · Modern-AI"} · {s.model_name}
                        </span>
                        <span className="shrink-0">
                          {s.status === "completed" && s.ai_probability != null
                            ? `${(s.prediction || "—").replace(/_/g, " ")} (AI ${(s.ai_probability * 100).toFixed(1)}%)`
                            : s.status.replace(/_/g, " ")}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {showDetails && (
              <div className="rounded-xl bg-[#0D0E12] border border-[#23252F] p-3 text-xs space-y-1.5 text-[#A1A6B3]">
                <div>
                  <span className="text-[#686D7A]">Architecture: </span>
                  <span className="font-mono text-[#F4F4F6]">{detection?.architecture || "—"}</span>
                  {" · "}
                  <span className="text-[#686D7A]">Version: </span>
                  <span className="font-mono text-[#F4F4F6]">{detection?.model_version || "—"}</span>
                </div>
                <div>
                  <span className="text-[#686D7A]">Input dimensions: </span>
                  <span className="font-mono text-[#F4F4F6]">
                    {detection?.input_dimensions ? `${detection.input_dimensions[0]}×${detection.input_dimensions[1]}` : "224×224"}
                  </span>
                </div>
                {detection?.limitations && detection.limitations.length > 0 && (
                  <div className="pt-1 border-t border-[#23252F]/60">
                    <span className="text-[#686D7A] block mb-0.5">Limitations:</span>
                    <ul className="list-disc list-inside space-y-0.5 text-[11px]">
                      {detection.limitations.map((l, i) => (
                        <li key={i}>{l}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </GlassCard>
  );
};
