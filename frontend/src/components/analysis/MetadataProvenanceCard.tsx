import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Eye, EyeOff, FileCode, Microscope, ShieldCheck, X } from "lucide-react";
import { GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { FullAnalysisResponse } from "@/types/api";

interface MetadataProvenanceCardProps {
  analysis?: FullAnalysisResponse | null;
  standaloneMetadata?: FullAnalysisResponse["metadata"] | null;
  standaloneProvenance?: FullAnalysisResponse["provenance"] | null;
  imageId?: string;
}

export const MetadataProvenanceCard: React.FC<MetadataProvenanceCardProps> = ({
  analysis,
  standaloneMetadata,
  standaloneProvenance,
  imageId,
}) => {
  const navigate = useNavigate();
  const [revealGps, setRevealGps] = useState(false);
  const [modalMode, setModalMode] = useState<"none" | "metadata" | "provenance">("none");

  const meta = analysis?.metadata || standaloneMetadata;
  const prov = analysis?.provenance || standaloneProvenance;
  const pills = meta?.summary_pills;
  const exif = meta?.exif || {};

  const gpsSummary =
    pills?.gps?.status === "available"
      ? revealGps
        ? `${exif.GPSLatitude ?? exif["GPS:GPSLatitude"] ?? "?"} , ${exif.GPSLongitude ?? exif["GPS:GPSLongitude"] ?? "?"}`
        : "Present (masked)"
      : pills?.gps?.label || "Not available";

  const leftRows = [
    { label: "Camera", pill: pills?.camera || { label: "Not available", status: "not_available" } },
    { label: "Capture date", pill: pills?.capture_date || { label: "Not available", status: "not_available" } },
    { label: "Editing software", pill: pills?.editing_software || { label: "Not available", status: "not_available" } },
    {
      label: "GPS",
      pill: { label: gpsSummary, status: pills?.gps?.status || "not_available" },
      isGps: pills?.gps?.status === "available",
    },
  ];

  const rightRows = [
    { label: "C2PA manifest", pill: pills?.c2pa_manifest || { label: "Not available", status: "not_available" } },
    { label: "Digital signature", pill: pills?.digital_signature || { label: "Not available", status: "not_available" } },
    { label: "IPTC / XMP", pill: pills?.iptc_xmp || { label: "Not available", status: "not_available" } },
    { label: "Source", pill: pills?.source || { label: "Unverified", status: "unverified" } },
  ];

  const downloadMetadataJson = () => {
    if (!meta) return;
    const blob = new Blob([JSON.stringify({ metadata: meta, provenance: prov }, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `metadata_${imageId || "image"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="5 · Metadata and Provenance"
        dotColor="#A3E635"
        right={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setModalMode("metadata")}
              disabled={!meta}
              className="px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-lime-400/50 disabled:opacity-40"
            >
              View All Metadata
            </button>
            <button
              type="button"
              onClick={() => setModalMode("provenance")}
              disabled={!prov}
              className="px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-lime-400/50 disabled:opacity-40"
            >
              Provenance Details
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 flex-1">
        <div className="space-y-2.5">
          {leftRows.map((row) => (
            <div
              key={row.label}
              className="flex items-center justify-between gap-2 px-3 py-2.5 rounded-xl bg-[#17181E] border border-[#23252F]"
            >
              <span className="text-xs text-[#A1A6B3]">{row.label}</span>
              <div className="flex items-center gap-1.5">
                {row.isGps && (
                  <button
                    type="button"
                    onClick={() => setRevealGps((v) => !v)}
                    className="text-[#686D7A] hover:text-white"
                    title={revealGps ? "Mask GPS" : "Reveal GPS"}
                  >
                    {revealGps ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  </button>
                )}
                <StatusPill label={row.pill.label} status={row.pill.status} className="max-w-[180px] truncate" />
              </div>
            </div>
          ))}
        </div>

        <div className="space-y-2.5">
          {rightRows.map((row) => (
            <div
              key={row.label}
              className="flex items-center justify-between gap-2 px-3 py-2.5 rounded-xl bg-[#17181E] border border-[#23252F]"
            >
              <span className="text-xs text-[#A1A6B3]">{row.label}</span>
              <StatusPill label={row.pill.label} status={row.pill.status} className="max-w-[180px] truncate" />
            </div>
          ))}
        </div>
      </div>

      {meta?.notice && (
        <p className="mt-4 text-xs text-[#A1A6B3] bg-[#0D0E12] border border-[#23252F] rounded-xl px-3.5 py-2.5">
          {meta.notice}
        </p>
      )}
      {!meta && (
        <p className="mt-4 text-xs text-[#686D7A] bg-[#0D0E12] border border-[#23252F] rounded-xl px-3.5 py-2.5">
          Upload an image to inspect embedded EXIF, IPTC, XMP headers and C2PA digital provenance.
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 mt-4 pt-3 border-t border-[#23252F]/60">
        <span className="text-[11px] text-[#686D7A]">
          {pills?.source?.status !== "verified"
            ? "Original source could not be independently verified."
            : "C2PA cryptographic signer verified."}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={downloadMetadataJson}
            disabled={!meta}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-lime-400/50 disabled:opacity-40"
          >
            <Download className="w-3.5 h-3.5" /> Metadata JSON
          </button>
          <button
            type="button"
            onClick={() => navigate("/forensics")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-yellow-400/50"
          >
            <Microscope className="w-3.5 h-3.5 text-yellow-400" /> Open Forensics Page
          </button>
        </div>
      </div>

      {/* Modal for Full Metadata or Provenance */}
      {modalMode !== "none" && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="aiguard-card max-w-2xl w-full max-h-[80vh] flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-[#23252F]">
              <div className="flex items-center gap-2">
                {modalMode === "metadata" ? (
                  <FileCode className="w-4 h-4 text-lime-400" />
                ) : (
                  <ShieldCheck className="w-4 h-4 text-amber-400" />
                )}
                <h3 className="text-sm font-semibold text-[#F4F4F6]">
                  {modalMode === "metadata" ? "All Extracted Metadata (Untrusted Claims)" : "C2PA Content Credentials"}
                </h3>
              </div>
              <button
                onClick={() => setModalMode("none")}
                className="p-1 rounded-lg text-[#686D7A] hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 overflow-y-auto text-xs font-mono text-[#A1A6B3]">
              <pre className="whitespace-pre-wrap break-all">
                {JSON.stringify(modalMode === "metadata" ? meta : prov, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </GlassCard>
  );
};
