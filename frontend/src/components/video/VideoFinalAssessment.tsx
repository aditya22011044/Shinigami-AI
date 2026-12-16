import React from "react";
import { Download, FileJson, FileText, RefreshCw, ShieldAlert, ShieldCheck, ShieldQuestion } from "lucide-react";
import { GlassCard, GradientButton, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import { resolveApiAssetUrl } from "@/services/api";
import type {
  VideoAssessment,
  VideoEvidenceItem,
  VideoExplanation,
  VideoReportSummary,
} from "@/types/video";
import { cn } from "@/utils/format";

interface VideoFinalAssessmentProps {
  assessment?: VideoAssessment | null;
  explanation?: VideoExplanation | null;
  report?: VideoReportSummary | null;
  investigationId?: string | null;
  onRegenerateReport?: () => void;
  regenerating?: boolean;
}

const ASSESSMENT_META: Record<
  string,
  { label: string; badgeClass: string; dotColor: string; Icon: React.ElementType }
> = {
  likely_authentic: {
    label: "Likely Authentic",
    badgeClass: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    dotColor: "#34D399",
    Icon: ShieldCheck,
  },
  likely_deepfake: {
    label: "Likely Deepfake",
    badgeClass: "bg-pink-500/15 text-pink-300 border-pink-500/40",
    dotColor: "#F472B6",
    Icon: ShieldAlert,
  },
  likely_ai_generated: {
    label: "Likely AI-Generated",
    badgeClass: "bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/40",
    dotColor: "#E879F9",
    Icon: ShieldAlert,
  },
  likely_facially_manipulated: {
    label: "Likely Facially Manipulated",
    badgeClass: "bg-rose-500/15 text-rose-300 border-rose-500/40",
    dotColor: "#FB7185",
    Icon: ShieldAlert,
  },
  inconclusive_review_recommended: {
    label: "Inconclusive · Review Recommended",
    badgeClass: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    dotColor: "#FACC15",
    Icon: ShieldQuestion,
  },
  inconclusive: {
    label: "Inconclusive",
    badgeClass: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    dotColor: "#FACC15",
    Icon: ShieldQuestion,
  },
};

export const VideoFinalAssessment: React.FC<VideoFinalAssessmentProps> = ({
  assessment,
  explanation,
  report,
  onRegenerateReport,
  regenerating,
}) => {
  const meta = ASSESSMENT_META[assessment?.assessment || "inconclusive"] || ASSESSMENT_META.inconclusive;
  const Icon = meta.Icon;
  const sections = explanation?.sections || {};
  const sectionEntries = Object.entries(sections).filter(([, v]) => v && v.trim().length > 0);

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Final Assessment"
        dotColor={meta.dotColor}
        right={
          <StatusPill
            label={(assessment?.display_label || meta.label).toUpperCase()}
            status={assessment?.assessment || "inconclusive"}
          />
        }
      />

      <div
        className={cn("rounded-2xl border p-4 flex items-start gap-3", meta.badgeClass)}
        role="status"
      >
        <Icon className="w-6 h-6 shrink-0 mt-0.5" />
        <div className="min-w-0">
          <p className="text-base font-semibold">{assessment?.display_label || meta.label}</p>
          <p className="text-xs mt-1 leading-relaxed opacity-90">
            {assessment?.rationale ||
              "No automated assessment is available yet. Run a video investigation to produce one."}
          </p>
          {assessment?.requires_review && (
            <span className="inline-block mt-2 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-black/25">
              MANUAL REVIEW RECOMMENDED
            </span>
          )}
        </div>
      </div>

      {(assessment?.supporting_evidence?.length || assessment?.conflicting_evidence?.length) ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-4">
          <EvidenceList
            title="Supporting Evidence"
            items={assessment?.supporting_evidence || []}
            tone="support"
          />
          <EvidenceList
            title="Conflicting Evidence"
            items={assessment?.conflicting_evidence || []}
            tone="conflict"
          />
        </div>
      ) : null}

      {explanation && (
        <div className="mt-5 pt-4 border-t border-[#283344]/70">
          <div className="flex items-center justify-between gap-3 mb-3">
            <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-[#A7B3C8]">
              Narrative
            </h3>
            <StatusPill
              label={
                explanation.generation_method === "llm"
                  ? `LLM · ${explanation.provider || "provider"}`
                  : explanation.generation_method.replace(/_/g, " ")
              }
              status={explanation.generation_method === "llm" ? "completed" : "fallback"}
            />
          </div>
          {explanation.executive_summary && (
            <p className="text-sm text-[#E2E8F0] leading-relaxed mb-3">
              {explanation.executive_summary}
            </p>
          )}
          {sectionEntries.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {sectionEntries.map(([key, value]) => (
                <div key={key} className="rounded-xl bg-[#0D1320] border border-[#283344] p-3">
                  <span className="text-[10px] uppercase tracking-wider text-[#64748B] block mb-1">
                    {key.replace(/_/g, " ")}
                  </span>
                  <p className="text-[11px] text-[#A7B3C8] leading-relaxed whitespace-pre-line">
                    {value}
                  </p>
                </div>
              ))}
            </div>
          )}
          {explanation.recommended_next_steps && explanation.recommended_next_steps.length > 0 && (
            <div className="mt-3">
              <span className="text-[10px] uppercase tracking-wider text-[#64748B] block mb-1">
                Recommended Next Steps
              </span>
              <ul className="list-disc list-inside text-[11px] text-[#A7B3C8] space-y-0.5">
                {explanation.recommended_next_steps.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="mt-5 pt-4 border-t border-[#283344]/70 flex flex-wrap items-center gap-2.5">
        {report?.pdf_available && report.pdf_url ? (
          <a href={resolveApiAssetUrl(report.pdf_url)} target="_blank" rel="noreferrer">
            <GradientButton variant="secondary" icon={<Download className="w-4 h-4" />}>
              Download PDF Report
            </GradientButton>
          </a>
        ) : null}
        {report?.json_available && report.json_url ? (
          <a href={resolveApiAssetUrl(report.json_url)} target="_blank" rel="noreferrer">
            <GradientButton variant="secondary" icon={<FileJson className="w-4 h-4" />}>
              Download JSON
            </GradientButton>
          </a>
        ) : null}
        {onRegenerateReport && (
          <GradientButton
            variant="secondary"
            loading={regenerating}
            icon={regenerating ? undefined : <RefreshCw className="w-4 h-4" />}
            onClick={onRegenerateReport}
          >
            {report ? "Regenerate Report" : "Generate Report"}
          </GradientButton>
        )}
        {!report && !onRegenerateReport && (
          <span className="inline-flex items-center gap-1.5 text-[11px] text-[#64748B]">
            <FileText className="w-3.5 h-3.5" /> No report generated yet.
          </span>
        )}
      </div>
    </GlassCard>
  );
};

const EvidenceList: React.FC<{
  title: string;
  items: VideoEvidenceItem[];
  tone: "support" | "conflict";
}> = ({ title, items, tone }) => (
  <div>
    <h3 className="text-[10px] uppercase tracking-wider text-[#64748B] font-semibold mb-2">
      {title} ({items.length})
    </h3>
    {items.length === 0 ? (
      <p className="text-[11px] text-[#475569]">None.</p>
    ) : (
      <div className="space-y-2 max-h-[260px] overflow-y-auto pr-1">
        {items.map((ev) => (
          <div
            key={ev.evidence_id}
            className={cn(
              "rounded-xl border p-2.5 text-[11px]",
              tone === "support"
                ? "border-emerald-500/25 bg-emerald-500/5"
                : "border-amber-500/25 bg-amber-500/5"
            )}
          >
            <div className="flex items-center justify-between gap-2 mb-1">
              <span className="font-mono text-[10px] text-[#64748B]">{ev.evidence_id}</span>
              <span className="text-[10px] text-[#94A3B8]">{ev.evidence_type.replace(/_/g, " ")}</span>
            </div>
            <p className="text-[#E2E8F0] leading-snug">{ev.observation}</p>
            {ev.measured_value && (
              <p className="font-mono text-[10px] text-[#A7B3C8] mt-1">= {ev.measured_value}</p>
            )}
          </div>
        ))}
      </div>
    )}
  </div>
);
