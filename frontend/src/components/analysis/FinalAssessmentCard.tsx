import React, { useState } from "react";
import { ChevronDown, ChevronRight, Download, FileText, Sparkles } from "lucide-react";
import { resolveApiAssetUrl } from "@/services/api";
import { GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { FullAnalysisResponse } from "@/types/api";
import { formatPercent, getAssessmentMeta } from "@/utils/format";

interface FinalAssessmentCardProps {
  analysis?: FullAnalysisResponse | null;
  enhancedDownloadUrl?: string | null;
}

const AccordionBlock: React.FC<{
  title: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}> = ({ title, defaultOpen = false, children }) => {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="rounded-xl border border-[#23252F] bg-[#17181E] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full px-4 py-2.5 flex items-center justify-between text-left text-xs font-semibold text-[#F4F4F6] hover:bg-[#1E2028]/60"
      >
        <span>{title}</span>
        {open ? <ChevronDown className="w-4 h-4 text-[#686D7A]" /> : <ChevronRight className="w-4 h-4 text-[#686D7A]" />}
      </button>
      {open && <div className="px-4 pb-3.5 pt-1.5 text-xs text-[#A1A6B3] border-t border-[#23252F]/60 space-y-2">{children}</div>}
    </div>
  );
};

export const FinalAssessmentCard: React.FC<FinalAssessmentCardProps> = ({
  analysis,
  enhancedDownloadUrl,
}) => {
  const assessment = analysis?.assessment;
  const detection = analysis?.detection;
  const explanation = analysis?.explanation;
  const report = analysis?.report;
  const explainability = analysis?.explainability;
  const metadata = analysis?.metadata;
  const provenance = analysis?.provenance;
  const forensics = analysis?.forensics;

  const meta = getAssessmentMeta(assessment?.classification);

  const pdfUrl = report?.pdf_available ? resolveApiAssetUrl(report.pdf_url) : "";
  const jsonUrl = report?.json_available ? resolveApiAssetUrl(report.json_url) : "";
  const heatmapUrl = explainability?.heatmap_url ? resolveApiAssetUrl(explainability.heatmap_url) : "";
  const derivedEnhancedUrl =
    enhancedDownloadUrl ||
    (analysis?.image_variant === "enhanced" && analysis.image_id
      ? resolveApiAssetUrl(`/api/images/${analysis.image_id}/original`)
      : "");

  const fStats = (forensics?.frequency_statistics || {}) as Record<string, number>;
  const iStats = (forensics?.image_statistics || {}) as Record<string, unknown>;

  return (
    <GlassCard>
      <SectionHeader
        title="6 · Final Assessment"
        dotColor="#8B5CF6"
        right={
          <div className="flex flex-wrap items-center gap-2">
            {assessment?.requires_review && (
              <StatusPill label="Review Recommended" status="requires_review" />
            )}
            {explanation && (
              <StatusPill
                label={
                  explanation.generation_method === "llm"
                    ? `LLM (${explanation.provider})`
                    : "Deterministic Rule-Based"
                }
                status={explanation.generation_method === "llm" ? "info" : "fallback"}
              />
            )}
          </div>
        }
      />

      {!assessment ? (
        <div className="py-6 text-center text-xs text-[#686D7A]">
          Run an investigation to view the deterministic forensic assessment, evidence breakdown, and downloadable reports.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Prominent Assessment Banner */}
          <div className="rounded-2xl bg-[#0D0E12] border border-[#23252F] p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5 flex-wrap">
                <span className="text-xl sm:text-2xl font-bold tracking-tight" style={{ color: meta.dotColor }}>
                  {assessment.display_label}
                </span>
                <StatusPill label={meta.shortLabel} status={assessment.classification} />
              </div>
              <p className="text-xs text-[#A1A6B3] mt-1.5">
                The classifier probability is reported separately from the overall forensic assessment.
              </p>
              <p className="text-xs text-[#F4F4F6] mt-2 leading-relaxed">{assessment.rationale}</p>
            </div>

            {/* Download Actions */}
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <a
                href={pdfUrl || undefined}
                download
                onClick={(e) => {
                  if (!pdfUrl) e.preventDefault();
                }}
                className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold ${
                  pdfUrl
                    ? "gradient-bg-theme text-white shadow-[0_0_16px_var(--theme-glow)] hover:brightness-110"
                    : "bg-[#1E2028] text-[#686D7A] opacity-50 cursor-not-allowed"
                }`}
              >
                <FileText className="w-3.5 h-3.5" /> Download PDF
              </a>
              <a
                href={jsonUrl || undefined}
                download
                onClick={(e) => {
                  if (!jsonUrl) e.preventDefault();
                }}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-[#23252F] text-xs font-medium ${
                  jsonUrl
                    ? "bg-[#1E2028] text-[#F4F4F6] hover:border-amber-400/50"
                    : "bg-[#17181E] text-[#686D7A] opacity-50 cursor-not-allowed"
                }`}
              >
                <Download className="w-3.5 h-3.5" /> Download JSON
              </a>
              <a
                href={heatmapUrl || undefined}
                download
                onClick={(e) => {
                  if (!heatmapUrl) e.preventDefault();
                }}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-[#23252F] text-xs font-medium ${
                  heatmapUrl
                    ? "bg-[#1E2028] text-[#F4F4F6] hover:border-orange-400/50"
                    : "bg-[#17181E] text-[#686D7A] opacity-50 cursor-not-allowed"
                }`}
              >
                <Download className="w-3.5 h-3.5" /> Download Heatmap
              </a>
              <a
                href={derivedEnhancedUrl || undefined}
                download
                onClick={(e) => {
                  if (!derivedEnhancedUrl) e.preventDefault();
                }}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-[#23252F] text-xs font-medium ${
                  derivedEnhancedUrl
                    ? "bg-[#1E2028] text-[#F4F4F6] hover:border-lime-400/50"
                    : "bg-[#17181E] text-[#686D7A] opacity-50 cursor-not-allowed"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-lime-400" /> Download Enhanced Image
              </a>
            </div>
          </div>

          {/* 10 Structured Expandable Sections per Section 8.8 */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <AccordionBlock title="Executive Summary" defaultOpen>
              <p className="text-[#F4F4F6] leading-relaxed">
                {explanation?.executive_summary || assessment.rationale}
              </p>
            </AccordionBlock>

            <AccordionBlock title="Classifier Findings" defaultOpen>
              {detection?.status === "completed" ? (
                <div className="space-y-1">
                  <p><strong className="text-[#F4F4F6]">Predicted Class:</strong> {detection.prediction}</p>
                  <p><strong className="text-[#F4F4F6]">Real Probability:</strong> {formatPercent(detection.authentic_probability)} | <strong className="text-[#F4F4F6]">AI Probability:</strong> {formatPercent(detection.ai_probability)}</p>
                  <p><strong className="text-[#F4F4F6]">Model:</strong> {detection.model_name} ({detection.model_version}) · {detection.calibration_status}</p>
                  {detection.limitations?.length > 0 && <p className="text-[11px] text-[#686D7A]">{detection.limitations[0]}</p>}
                </div>
              ) : (
                <p>Classifier unavailable ({detection?.status || "not run"}): {detection?.error || "No trained checkpoint configured."}</p>
              )}
            </AccordionBlock>

            <AccordionBlock title={`Supporting Evidence (${assessment.supporting_evidence.length})`}>
              {assessment.supporting_evidence.length === 0 ? (
                <p className="text-[#686D7A]">No supporting evidence items recorded.</p>
              ) : (
                <ul className="space-y-2">
                  {assessment.supporting_evidence.map((ev) => (
                    <li key={ev.evidence_id} className="p-2 rounded-lg bg-[#0D0E12] border border-[#23252F]">
                      <div className="flex items-center justify-between text-[11px] font-mono text-amber-300">
                        <span>{ev.evidence_id} · {ev.source_agent}</span>
                        <span>{ev.verification_status}</span>
                      </div>
                      <p className="mt-1 text-[#F4F4F6]">{ev.observation}</p>
                      {ev.limitations && <p className="mt-0.5 text-[11px] text-[#686D7A]">Limitation: {ev.limitations}</p>}
                    </li>
                  ))}
                </ul>
              )}
            </AccordionBlock>

            <AccordionBlock title={`Conflicting Evidence (${assessment.conflicting_evidence.length})`}>
              {assessment.conflicting_evidence.length === 0 ? (
                <p>No conflicting evidence was identified. Note: absence of conflict does not imply the investigation is conclusive.</p>
              ) : (
                <ul className="space-y-2">
                  {assessment.conflicting_evidence.map((ev) => (
                    <li key={ev.evidence_id} className="p-2 rounded-lg bg-amber-500/10 border border-amber-500/30">
                      <span className="font-mono text-[11px] text-amber-300">{ev.evidence_id} · {ev.source_agent}</span>
                      <p className="text-amber-100 mt-0.5">{ev.observation}</p>
                    </li>
                  ))}
                </ul>
              )}
            </AccordionBlock>

            <AccordionBlock title="Metadata Findings">
              <p>
                EXIF tags: {Object.keys(metadata?.exif || {}).length} · IPTC tags: {Object.keys(metadata?.iptc || {}).length} · XMP tags: {Object.keys(metadata?.xmp || {}).length}.
              </p>
              <p className="text-[11px] text-[#686D7A]">
                {metadata?.notice || "Embedded metadata headers represent unverified claims unless cryptographically signed."}
              </p>
            </AccordionBlock>

            <AccordionBlock title="Provenance Findings">
              <p><strong className="text-[#F4F4F6]">C2PA Manifest Status:</strong> {provenance?.manifest_status || "verification_unavailable"}</p>
              <p><strong className="text-[#F4F4F6]">Signature:</strong> {provenance?.signature_status || "unavailable"} · <strong className="text-[#F4F4F6]">Trust:</strong> {provenance?.trust_status || "unavailable"}</p>
            </AccordionBlock>

            <AccordionBlock title="Forensic Findings">
              {Object.keys(fStats).length > 0 || Object.keys(iStats).length > 0 ? (
                <p>
                  FFT band energy (low/mid/high): {fStats.low_frequency_energy_ratio ?? "—"} / {fStats.mid_frequency_energy_ratio ?? "—"} / {fStats.high_frequency_energy_ratio ?? "—"}. Laplacian variance: {String(iStats.laplacian_variance ?? "—")}, Entropy: {String(iStats.shannon_entropy ?? "—")}.
                </p>
              ) : (
                <p>No forensic measurements computed.</p>
              )}
            </AccordionBlock>

            <AccordionBlock title="Explainability Findings">
              {explainability?.status === "completed" ? (
                <p>
                  Grad-CAM ({explainability.target_layer}) highlighted: {explainability.influential_regions.join("; ")}. Highlighted regions reflect model attribution, not proof of synthetic forgery.
                </p>
              ) : (
                <p>Explainability status: {explainability?.status || "skipped"}.</p>
              )}
            </AccordionBlock>

            <AccordionBlock title="LLM Analysis">
              {explanation?.detailed_sections ? (
                <div className="space-y-1.5">
                  <p>{explanation.detailed_sections.final_interpretation}</p>
                  <p className="text-[11px] text-[#686D7A]">
                    Referenced Evidence IDs: {explanation.evidence_references.join(", ") || "None"}
                  </p>
                </div>
              ) : (
                <p>{explanation?.executive_summary || "No narrative explanation available."}</p>
              )}
            </AccordionBlock>

            <AccordionBlock title="Limitations">
              <ul className="list-disc list-inside space-y-0.5 text-[11px]">
                {assessment.limitations.map((lim, idx) => (
                  <li key={idx}>{lim}</li>
                ))}
              </ul>
            </AccordionBlock>
          </div>
        </div>
      )}
    </GlassCard>
  );
};
