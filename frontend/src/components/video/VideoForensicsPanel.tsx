import React, { useState } from "react";
import { ChevronDown, ChevronUp, Microscope } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { VideoForensicSection, VideoForensics } from "@/types/video";
import { cn } from "@/utils/format";

interface VideoForensicsPanelProps {
  forensics?: VideoForensics | null;
}

const SECTION_LABELS: Array<{ key: keyof Omit<VideoForensics, "limitations">; label: string }> = [
  { key: "temporal_consistency", label: "Temporal Consistency" },
  { key: "optical_flow", label: "Optical Flow" },
  { key: "facial_consistency", label: "Facial Consistency" },
  { key: "frequency_domain", label: "Frequency Domain (FFT)" },
  { key: "compression", label: "Compression Artifacts" },
  { key: "quality", label: "Quality / Sharpness" },
];

export const VideoForensicsPanel: React.FC<VideoForensicsPanelProps> = ({ forensics }) => {
  if (!forensics) {
    return (
      <GlassCard className="h-full flex flex-col">
        <SectionHeader title="Forensic Measurements" dotColor="#8B5CF6" />
        <EmptyState
          icon={<Microscope className="w-5 h-5" />}
          title="No forensic results"
          description="Temporal, optical-flow, facial and frequency-domain measurements appear after analysis."
        />
      </GlassCard>
    );
  }

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Forensic Measurements"
        dotColor="#8B5CF6"
        subtitle="Signal-level measurements. Heuristic observations are not alone proof of manipulation."
      />
      <div className="space-y-2.5 overflow-y-auto pr-1">
        {SECTION_LABELS.map(({ key, label }) => {
          const section = forensics[key] as VideoForensicSection | undefined;
          if (!section) return null;
          return <ForensicSectionCard key={key} label={label} section={section} />;
        })}
      </div>
      {forensics.limitations && forensics.limitations.length > 0 && (
        <ul className="mt-3 list-disc list-inside text-[11px] text-[#64748B] space-y-0.5">
          {forensics.limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}
    </GlassCard>
  );
};

const ForensicSectionCard: React.FC<{ label: string; section: VideoForensicSection }> = ({
  label,
  section,
}) => {
  const [open, setOpen] = useState(false);
  const measurements = Object.entries(section.measurements || {});
  const statusLabel =
    section.status === "completed" ? "measured" : section.status.replace(/_/g, " ");

  return (
    <div className="rounded-xl border border-[#283344] bg-[#151D2B]">
      <button
        type="button"
        onClick={() => setOpen((s) => !s)}
        className="w-full flex items-center justify-between gap-3 px-3 py-2.5 text-left"
      >
        <div className="min-w-0">
          <p className="text-sm font-medium text-[#F1F5F9]">{label}</p>
          {section.summary && (
            <p className="text-[11px] text-[#A7B3C8] truncate mt-0.5">{section.summary}</p>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <StatusPill
            label={statusLabel}
            status={section.status === "completed" ? "available" : section.status}
          />
          {open ? (
            <ChevronUp className="w-4 h-4 text-[#64748B]" />
          ) : (
            <ChevronDown className="w-4 h-4 text-[#64748B]" />
          )}
        </div>
      </button>

      {open && (
        <div className="px-3 pb-3 space-y-2 border-t border-[#283344]/60 pt-2.5">
          {measurements.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
              {measurements.map(([k, v]) => (
                <div key={k} className="flex items-center justify-between gap-2">
                  <span className="text-[#64748B]">{k.replace(/_/g, " ")}</span>
                  <span className="font-mono text-[#F1F5F9] text-right">
                    {formatMeasurement(v)}
                  </span>
                </div>
              ))}
            </div>
          )}
          {section.heuristic_notes && section.heuristic_notes.length > 0 && (
            <ul className="list-disc list-inside text-[11px] text-[#A7B3C8] space-y-0.5">
              {section.heuristic_notes.map((n, i) => (
                <li key={i}>{n}</li>
              ))}
            </ul>
          )}
          {section.limitations && section.limitations.length > 0 && (
            <ul
              className={cn(
                "list-disc list-inside text-[10px] text-[#64748B] space-y-0.5 pt-1 border-t border-[#283344]/50"
              )}
            >
              {section.limitations.map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};

function formatMeasurement(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(4);
  if (typeof v === "boolean") return v ? "true" : "false";
  if (Array.isArray(v)) return v.map((x) => formatMeasurement(x)).join(", ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}
