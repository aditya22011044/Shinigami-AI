import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  GitBranch,
  Loader2,
  MinusCircle,
} from "lucide-react";
import { GlassCard, SectionHeader } from "@/components/shared/UIPrimitives";
import type { VideoAgentExecution } from "@/types/video";
import { formatDurationMs } from "@/utils/format";

const AGENT_META: Array<{ id: string; name: string; color: string; desc: string }> = [
  { id: "validation_agent", name: "Input Validation Agent", color: "#8B5CF6", desc: "File integrity & SHA-256 binding" },
  { id: "detection_agent", name: "Video Detection Agent", color: "#22D3EE", desc: "Temporal clip classification" },
  { id: "metadata_agent", name: "Metadata Agent", color: "#A3E635", desc: "Container metadata & provenance" },
  { id: "explainability_agent", name: "Explainability Agent", color: "#FB923C", desc: "Per-frame Grad-CAM & temporal occlusion" },
  { id: "forensic_agent", name: "Forensic Agent", color: "#FACC15", desc: "Temporal, optical flow & FFT measurements" },
  { id: "assessment_agent", name: "Assessment Agent", color: "#F472B6", desc: "Decision policy & evidence synthesis" },
  { id: "llm_analysis_agent", name: "LLM Analysis Agent", color: "#E879F9", desc: "Evidence-grounded narrative" },
  { id: "report_agent", name: "Report Agent", color: "#6D28D9", desc: "JSON & PDF report export" },
];

interface VideoAgentActivityCardProps {
  agents?: VideoAgentExecution[];
  isRunning?: boolean;
  sseConnected?: boolean;
}

export const VideoAgentActivityCard: React.FC<VideoAgentActivityCardProps> = ({
  agents = [],
  isRunning,
  sseConnected,
}) => {
  const [expandedAgent, setExpandedAgent] = useState<string | null>(null);
  const [showGraph, setShowGraph] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const hasRunning = agents.some((a) => a.status === "running");
  useEffect(() => {
    if (!hasRunning && !isRunning) return;
    const t = setInterval(() => setNowMs(Date.now()), 150);
    return () => clearInterval(t);
  }, [hasRunning, isRunning]);

  const byId = new Map<string, VideoAgentExecution>();
  agents.forEach((a) => byId.set(a.agent_id, a));

  const terminalCount = AGENT_META.filter((m) => {
    const st = byId.get(m.id)?.status;
    return st && ["completed", "skipped", "failed", "requires_review"].includes(st);
  }).length;

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Agent Activity"
        dotColor="#8B5CF6"
        right={
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono text-[#A7B3C8]">{terminalCount}/8 tasks</span>
            {isRunning && (
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-300 border border-violet-500/30">
                {sseConnected ? "SSE Live" : "Polling"}
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowGraph((v) => !v)}
              className="p-1.5 rounded-lg bg-[#1B2433] border border-[#283344] text-[#A7B3C8] hover:text-white"
              title="Toggle LangGraph workflow dependencies"
            >
              <GitBranch className="w-3.5 h-3.5" />
            </button>
          </div>
        }
      />

      {showGraph && (
        <div className="mb-3 rounded-xl bg-[#0D1320] border border-[#283344] p-3 text-[11px] font-mono text-[#A7B3C8] space-y-1">
          <div className="text-[#F1F5F9] font-sans font-semibold mb-1">LangGraph Dependency Flow</div>
          <div>Validate Input → [Detection ‖ Metadata]</div>
          <div>Detection (if ready) → Explainability (else Skipped)</div>
          <div>Explainability → Forensic → Evidence Aggregation</div>
          <div>Assessment Policy → LLM / Rule-Based → Report → END</div>
        </div>
      )}

      <div className="space-y-2 flex-1 overflow-y-auto pr-1">
        {AGENT_META.map((meta) => {
          const item = byId.get(meta.id);
          const status = item?.status || "pending";
          const isExp = expandedAgent === meta.id;

          let elapsedMs = item?.duration_ms ?? null;
          if (status === "running" && item?.started_at) {
            const diff = nowMs - new Date(item.started_at).getTime();
            if (diff >= 0) elapsedMs = diff;
          }

          return (
            <div key={meta.id} className="rounded-xl bg-[#151D2B] border border-[#283344] overflow-hidden">
              <button
                type="button"
                onClick={() => setExpandedAgent(isExp ? null : meta.id)}
                className="w-full px-3 py-2.5 flex items-center gap-2.5 text-left hover:bg-[#1B2433]/60 transition-colors"
              >
                <span
                  className={`w-2 h-2 rounded-full shrink-0 ${status === "running" ? "animate-pulse" : ""}`}
                  style={{ backgroundColor: meta.color, boxShadow: `0 0 8px ${meta.color}` }}
                />
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-semibold text-[#F1F5F9] truncate">{meta.name}</div>
                  <div className="text-[11px] text-[#64748B] truncate">
                    {item?.output_summary || item?.task || meta.desc}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {elapsedMs !== null && (
                    <span className="text-[11px] font-mono text-[#A7B3C8]">
                      {formatDurationMs(elapsedMs)}
                    </span>
                  )}
                  {status === "running" && <Loader2 className="w-3.5 h-3.5 text-violet-400 animate-spin" />}
                  {status === "completed" && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />}
                  {status === "skipped" && <MinusCircle className="w-3.5 h-3.5 text-amber-400" />}
                  {status === "failed" && <AlertCircle className="w-3.5 h-3.5 text-rose-400" />}
                  {status === "pending" && <Clock className="w-3.5 h-3.5 text-[#64748B]" />}
                  {isExp ? (
                    <ChevronUp className="w-3.5 h-3.5 text-[#64748B]" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-[#64748B]" />
                  )}
                </div>
              </button>

              {isExp && (
                <div className="px-3 pb-3 pt-1.5 border-t border-[#283344]/70 bg-[#0D1320] text-[11px] space-y-1.5 text-[#A7B3C8]">
                  <div>
                    <span className="text-[#64748B]">Status: </span>
                    <span className="font-mono text-[#F1F5F9] uppercase">{status}</span>
                  </div>
                  {item?.responsibilities && item.responsibilities.length > 0 && (
                    <div>
                      <span className="text-[#64748B]">Responsibilities: </span>
                      <span>{item.responsibilities.join("; ")}</span>
                    </div>
                  )}
                  {item?.tools_executed && item.tools_executed.length > 0 && (
                    <div>
                      <span className="text-[#64748B]">Tools: </span>
                      <span className="font-mono">{item.tools_executed.join(", ")}</span>
                    </div>
                  )}
                  {item?.input_summary && (
                    <div>
                      <span className="text-[#64748B]">Input: </span>
                      <span className="font-mono">{item.input_summary}</span>
                    </div>
                  )}
                  {item?.output_summary && (
                    <div>
                      <span className="text-[#64748B]">Output: </span>
                      <span>{item.output_summary}</span>
                    </div>
                  )}
                  {item?.evidence_ids && item.evidence_ids.length > 0 && (
                    <div>
                      <span className="text-[#64748B]">Evidence IDs: </span>
                      <span className="font-mono text-violet-300">{item.evidence_ids.join(", ")}</span>
                    </div>
                  )}
                  {item?.warnings && item.warnings.length > 0 && (
                    <div className="text-amber-300">
                      <span className="font-semibold">Warnings: </span>
                      {item.warnings.join(" | ")}
                    </div>
                  )}
                  {item?.error && (
                    <div className="text-rose-300">
                      <span className="font-semibold">Error: </span>
                      {item.error}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </GlassCard>
  );
};
