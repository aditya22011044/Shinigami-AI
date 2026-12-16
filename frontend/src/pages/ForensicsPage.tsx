import React, { useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Copy,
  Download,
  Film,
  Microscope,
  Play,
  Search,
  ShieldCheck,
  Upload,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import {
  EmptyState,
  GlassCard,
  GradientButton,
  PageHeader,
  SectionHeader,
  StatusPill,
} from "@/components/shared/UIPrimitives";
import { api, resolveApiAssetUrl } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import { VideoForensicsPanel } from "@/components/video/VideoForensicsPanel";
import { VideoMetadataPanel } from "@/components/video/VideoMetadataPanel";
import type { VideoHistoryItem } from "@/types/video";
import { useAppStore } from "@/stores/useAppStore";
import { formatBytes, formatLocalDateTime } from "@/utils/format";

export const ForensicsPage: React.FC = () => {
  const fileRef = useRef<HTMLInputElement>(null);
  const { activeImage, setActiveImage } = useAppStore();
  const [searchTerm, setSearchTerm] = useState("");
  const [nsFilter, setNsFilter] = useState("ALL");
  const [runningForensics, setRunningForensics] = useState(false);
  const [forensicData, setForensicData] = useState<Record<string, unknown> | null>(null);
  const [mediaType, setMediaType] = useState<"image" | "video">("image");
  const [selectedInvestigationId, setSelectedInvestigationId] = useState("");

  const { data: metadata } = useQuery({
    queryKey: ["metadata", activeImage?.image_id],
    queryFn: () => api.getMetadata(activeImage!.image_id),
    enabled: Boolean(activeImage?.image_id),
  });

  const { data: history } = useQuery({
    queryKey: ["history-forensics-picker"],
    queryFn: () => api.getHistory({ page: 1, page_size: 20 }),
    staleTime: 20000,
  });

  const { data: videoHistory } = useQuery({
    queryKey: ["video-history-forensics-picker"],
    queryFn: () => videoApi.getHistory({ page: 1, page_size: 20 }),
    enabled: mediaType === "video",
    staleTime: 20000,
  });

  const { data: selectedVideoInvestigation } = useQuery({
    queryKey: ["video-investigation-forensics", selectedInvestigationId],
    queryFn: () => videoApi.getInvestigation(selectedInvestigationId),
    enabled: mediaType === "video" && Boolean(selectedInvestigationId),
  });

  const handleUpload = async (file: File) => {
    try {
      const uploaded = await api.uploadImage(file);
      setActiveImage(uploaded);
      setForensicData(null);
      toast.success(`Loaded ${uploaded.filename}`);
    } catch {
      toast.error("Failed to upload image.");
    }
  };

  const handleSelectExisting = async (imageId: string) => {
    if (!imageId) return;
    try {
      const info = await api.getImageInfo(imageId);
      setActiveImage(info);
      setForensicData(null);
      toast.info(`Switched to ${info.filename}`);
    } catch {
      toast.error("Failed to load selected image.");
    }
  };

  const handleRunForensics = async () => {
    if (!activeImage) return;
    setRunningForensics(true);
    try {
      const res = await api.runForensics(activeImage.image_id);
      setForensicData(res);
      toast.success("Forensic signal analysis completed.");
    } catch {
      toast.error("Forensic analysis failed.");
    } finally {
      setRunningForensics(false);
    }
  };

  const exportFindings = () => {
    if (!metadata && !forensicData) return;
    const blob = new Blob([JSON.stringify({ metadata, forensics: forensicData }, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `forensics_${activeImage?.image_id || "export"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const filteredFields = useMemo(() => {
    const fields = (metadata?.all_fields || []) as Array<{
      field: string;
      value: unknown;
      namespace: string;
      availability: string;
    }>;
    return fields.filter((f) => {
      if (nsFilter !== "ALL" && f.namespace !== nsFilter) return false;
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase();
        return (
          f.field.toLowerCase().includes(q) ||
          String(f.value).toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [metadata?.all_fields, nsFilter, searchTerm]);

  const exifMap = (metadata?.exif || {}) as Record<string, unknown>;
  const iptcMap = (metadata?.iptc || {}) as Record<string, unknown>;
  const xmpMap = (metadata?.xmp || {}) as Record<string, unknown>;

  const keyExifSummary = [
    { label: "Camera Make", val: exifMap.Make },
    { label: "Camera Model", val: exifMap.Model },
    { label: "Lens Make / Model", val: [exifMap.LensMake, exifMap.LensModel].filter(Boolean).join(" ") || undefined },
    { label: "DateTimeOriginal", val: exifMap.DateTimeOriginal || exifMap.CreateDate },
    { label: "ISO", val: exifMap.ISO || exifMap.ISOSpeedRatings },
    { label: "Exposure Time", val: exifMap.ExposureTime },
    { label: "Aperture (FNumber)", val: exifMap.FNumber },
    { label: "Focal Length", val: exifMap.FocalLength },
    { label: "Orientation", val: exifMap.Orientation },
    { label: "White Balance", val: exifMap.WhiteBalance },
    { label: "Flash", val: exifMap.Flash },
    { label: "Editing Software", val: exifMap.Software },
  ];

  const fftObj = (forensicData?.fft || {}) as Record<string, unknown>;
  const radialProfile = (fftObj.radial_profile || []) as Array<{
    radius_norm: number;
    mean_log_magnitude: number;
  }>;
  const freqStats = (forensicData?.frequency_statistics || {}) as Record<string, number>;
  const compAnalysis = (forensicData?.compression_analysis || {}) as Record<string, unknown>;
  const qTables = (compAnalysis.quantization_tables || {}) as Record<
    string,
    { length: number; min: number; max: number; mean: number; preview: number[] }
  >;
  const imgStats = (forensicData?.image_statistics || {}) as Record<string, unknown>;
  const histograms = (imgStats.histograms || {}) as {
    red?: number[];
    green?: number[];
    blue?: number[];
  };
  const artifacts = (forensicData?.artifacts || {}) as Record<string, string | null>;
  const categorized = (forensicData?.categorized_findings || {}) as Record<string, string[]>;

  const rgbHistogramData = useMemo(() => {
    if (!histograms.red) return [];
    return histograms.red.map((_, idx) => ({
      bin: idx * 8,
      Red: histograms.red?.[idx] || 0,
      Green: histograms.green?.[idx] || 0,
      Blue: histograms.blue?.[idx] || 0,
    }));
  }, [histograms]);

  const prov = metadata?.provenance;

  const mediaToggle = (
    <div className="flex items-center rounded-xl border border-[#283344] overflow-hidden">
      {(["image", "video"] as const).map((m) => (
        <button
          key={m}
          type="button"
          onClick={() => setMediaType(m)}
          className={
            mediaType === m
              ? "px-3 py-2 text-xs font-medium bg-cyan-500/20 text-cyan-200"
              : "px-3 py-2 text-xs font-medium text-[#A7B3C8] hover:text-white"
          }
        >
          {m === "image" ? "Image" : "Video"}
        </button>
      ))}
    </div>
  );

  if (mediaType === "video") {
    const videoItems: VideoHistoryItem[] = videoHistory?.items || [];
    return (
      <div className="space-y-5">
        <PageHeader
          title="Digital Video Forensics"
          subtitle="Select an analyzed video to inspect its temporal, optical-flow, frequency and compression forensic signals."
          actions={
            <>
              {mediaToggle}
              {videoItems.length > 0 && (
                <select
                  aria-label="Select analyzed video"
                  value={selectedInvestigationId}
                  onChange={(e) => setSelectedInvestigationId(e.target.value)}
                  className="px-3 py-2 rounded-xl bg-[#111827] border border-[#283344] text-xs text-[#F1F5F9] max-w-[240px]"
                >
                  <option value="">Recent videos...</option>
                  {videoItems.map((v) => (
                    <option key={v.investigation_id} value={v.investigation_id}>
                      {v.original_filename} ({v.status})
                    </option>
                  ))}
                </select>
              )}
            </>
          }
        />

        {!selectedInvestigationId ? (
          <GlassCard>
            <EmptyState
              icon={<Film className="w-7 h-7 text-violet-400" />}
              title="No video selected for forensic inspection"
              description="Analyze a video on the Video Analysis page, then return here to inspect its temporal consistency, optical-flow, frequency-domain and compression forensic measurements."
            />
          </GlassCard>
        ) : (
          <>
            <VideoMetadataPanel
              metadata={selectedVideoInvestigation?.metadata}
              provenance={selectedVideoInvestigation?.provenance}
              videoInfo={selectedVideoInvestigation?.video_info}
            />
            <VideoForensicsPanel forensics={selectedVideoInvestigation?.forensics} />
          </>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Digital Image Forensics"
        subtitle="Inspect image metadata, provenance and measurable forensic characteristics."
        actions={
          <>
            {mediaToggle}
            <input
              ref={fileRef}
              type="file"
              accept=".jpg,.jpeg,.png,.webp"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleUpload(f);
                e.target.value = "";
              }}
            />
            {history && history.items.length > 0 && (
              <select
                aria-label="Select existing investigation image"
                value={activeImage?.image_id || ""}
                onChange={(e) => handleSelectExisting(e.target.value)}
                className="px-3 py-2 rounded-xl bg-[#111827] border border-[#283344] text-xs text-[#F1F5F9] max-w-[200px]"
              >
                <option value="">Recent images...</option>
                {history.items.map((h) => (
                  <option key={h.analysis_id} value={h.image_id}>
                    {h.filename} ({h.image_variant})
                  </option>
                ))}
              </select>
            )}
            <GradientButton
              variant="secondary"
              icon={<Upload className="w-4 h-4" />}
              onClick={() => fileRef.current?.click()}
            >
              Select Image
            </GradientButton>
            <GradientButton
              disabled={!activeImage}
              loading={runningForensics}
              icon={<Play className="w-4 h-4" />}
              onClick={handleRunForensics}
            >
              Run Forensic Analysis
            </GradientButton>
            <GradientButton
              variant="secondary"
              disabled={!metadata && !forensicData}
              icon={<Download className="w-4 h-4" />}
              onClick={exportFindings}
            >
              Export Findings
            </GradientButton>
          </>
        }
      />

      {!activeImage ? (
        <GlassCard>
          <EmptyState
            icon={<Microscope className="w-7 h-7 text-yellow-400" />}
            title="No image loaded for forensic inspection"
            description="Select an existing investigation or upload an image to examine EXIF/IPTC/XMP headers, C2PA credentials, 2D FFT spectrum, and compression metrics."
            action={
              <GradientButton onClick={() => fileRef.current?.click()} icon={<Upload className="w-4 h-4" />}>
                Select Image
              </GradientButton>
            }
          />
        </GlassCard>
      ) : (
        <>
          {/* File Info & C2PA Provenance */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <GlassCard className="lg:col-span-6">
              <SectionHeader title="File Integrity & Properties" dotColor="#22D3EE" />
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div>
                  <span className="text-[#64748B] block">Filename</span>
                  <span className="font-mono text-[#F1F5F9] truncate block">{activeImage.filename}</span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Format / MIME</span>
                  <span className="font-mono text-[#F1F5F9]">{activeImage.format} · {activeImage.mime_type}</span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Dimensions</span>
                  <span className="font-mono text-[#F1F5F9]">
                    {activeImage.width} × {activeImage.height} ({activeImage.megapixels} MP)
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">File Size · Aspect</span>
                  <span className="font-mono text-[#F1F5F9]">
                    {formatBytes(activeImage.size_bytes)} · {activeImage.aspect_ratio}
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Color Mode · Bit Depth</span>
                  <span className="font-mono text-[#F1F5F9]">
                    {String(metadata?.file_information?.color_mode || "RGB")} ·{" "}
                    {metadata?.file_information?.bit_depth ? `${metadata.file_information.bit_depth}-bit` : "N/A"}
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">DPI · Uploaded (Local)</span>
                  <span className="font-mono text-[#F1F5F9] truncate block">
                    {String(metadata?.file_information?.dpi || "Not recorded")} · {formatLocalDateTime(activeImage.created_at)}
                  </span>
                </div>
              </div>
              <div className="mt-3 pt-3 border-t border-[#283344] flex items-center justify-between gap-2 text-xs">
                <div className="min-w-0">
                  <span className="text-[#64748B] block">SHA-256 Digest</span>
                  <span className="font-mono text-[#A7B3C8] truncate block">{activeImage.sha256}</span>
                </div>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(activeImage.sha256);
                    toast.success("SHA-256 copied to clipboard");
                  }}
                  className="p-2 rounded-lg bg-[#1B2433] border border-[#283344] text-[#F1F5F9] hover:border-cyan-400/50 shrink-0"
                  title="Copy SHA-256"
                >
                  <Copy className="w-3.5 h-3.5" />
                </button>
              </div>
            </GlassCard>

            <GlassCard className="lg:col-span-6">
              <SectionHeader
                title="C2PA Content Credentials"
                dotColor="#34D399"
                right={
                  <StatusPill
                    label={prov?.manifest_status?.replace(/_/g, " ") || "checking..."}
                    status={prov?.manifest_status || "unverified"}
                  />
                }
              />
              {prov ? (
                <div className="space-y-2.5 text-xs">
                  <div className="grid grid-cols-2 gap-2.5">
                    <div className="p-2.5 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[#64748B] block">Signature Validity</span>
                      <span className="font-mono text-[#F1F5F9]">{prov.signature_status}</span>
                    </div>
                    <div className="p-2.5 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[#64748B] block">Asset Binding</span>
                      <span className="font-mono text-[#F1F5F9]">{prov.asset_binding_status}</span>
                    </div>
                    <div className="p-2.5 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[#64748B] block">Trust Evaluation</span>
                      <span className="font-mono text-[#F1F5F9]">{prov.trust_status}</span>
                    </div>
                    <div className="p-2.5 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[#64748B] block">Verifier</span>
                      <span className="font-mono text-[#F1F5F9]">{prov.verifier_version || "Not installed"}</span>
                    </div>
                  </div>
                  {prov.validation_errors?.length > 0 && (
                    <div className="p-2.5 rounded-xl bg-[#0D1320] border border-[#283344] text-[11px] text-[#A7B3C8]">
                      {prov.validation_errors.join(" ")}
                    </div>
                  )}
                  <p className="text-[11px] text-[#64748B]">
                    Missing C2PA credentials do not indicate AI generation; valid signatures prove manifest integrity rather than truth of depicted scenes.
                  </p>
                </div>
              ) : (
                <div className="text-xs text-[#64748B]">Loading provenance inspection...</div>
              )}
            </GlassCard>
          </div>

          {/* Key EXIF Summary + IPTC/XMP Viewer */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <GlassCard className="lg:col-span-7">
              <SectionHeader title="Key Camera & Capture EXIF Fields (Unverified Claims)" dotColor="#A3E635" />
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
                {keyExifSummary.map((item) => (
                  <div key={item.label} className="p-2.5 rounded-xl bg-[#151D2B] border border-[#283344]">
                    <span className="text-[10px] text-[#64748B] block">{item.label}</span>
                    <span className="font-mono text-[#F1F5F9] truncate block">
                      {item.val !== undefined && item.val !== null && String(item.val).trim() !== ""
                        ? String(item.val)
                        : "Not available"}
                    </span>
                  </div>
                ))}
              </div>
            </GlassCard>

            <GlassCard className="lg:col-span-5">
              <SectionHeader title="IPTC & XMP Viewer" dotColor="#22D3EE" />
              {Object.keys(iptcMap).length === 0 && Object.keys(xmpMap).length === 0 ? (
                <p className="text-xs text-[#A7B3C8]">
                  No IPTC or XMP headers were extracted from this file. All embedded metadata headers are treated as untrusted claims unless verified via C2PA.
                </p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
                  {Object.entries(iptcMap).map(([k, v]) => (
                    <div key={`iptc-${k}`} className="flex justify-between gap-2 py-1 border-b border-[#283344]/60">
                      <span className="font-mono text-cyan-300">IPTC:{k}</span>
                      <span className="font-mono text-[#F1F5F9] truncate max-w-[220px]">{String(v)}</span>
                    </div>
                  ))}
                  {Object.entries(xmpMap).map(([k, v]) => (
                    <div key={`xmp-${k}`} className="flex justify-between gap-2 py-1 border-b border-[#283344]/60">
                      <span className="font-mono text-purple-300">XMP:{k}</span>
                      <span className="font-mono text-[#F1F5F9] truncate max-w-[220px]">{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>
          </div>

          {/* Searchable All Metadata Table */}
          <GlassCard>
            <SectionHeader
              title="Searchable Metadata Table (All Extracted Fields)"
              dotColor="#A3E635"
              right={
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-[#64748B] absolute left-2.5 top-2" />
                    <input
                      type="text"
                      placeholder="Search fields..."
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                      className="pl-8 pr-3 py-1.5 rounded-lg bg-[#151D2B] border border-[#283344] text-xs text-[#F1F5F9]"
                    />
                  </div>
                  <select
                    value={nsFilter}
                    onChange={(e) => setNsFilter(e.target.value)}
                    className="px-2.5 py-1.5 rounded-lg bg-[#151D2B] border border-[#283344] text-xs text-[#F1F5F9]"
                  >
                    <option value="ALL">All Namespaces</option>
                    <option value="EXIF">EXIF</option>
                    <option value="IPTC">IPTC</option>
                    <option value="XMP">XMP</option>
                  </select>
                </div>
              }
            />

            {filteredFields.length === 0 ? (
              <p className="text-xs text-[#A7B3C8] py-4">
                No matching embedded EXIF, IPTC, or XMP tags were extracted.
              </p>
            ) : (
              <div className="max-h-60 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#283344] text-[#64748B] text-[11px] uppercase">
                      <th className="pb-2 pr-3">Namespace</th>
                      <th className="pb-2 pr-3">Field</th>
                      <th className="pb-2 pr-3">Extracted Value</th>
                      <th className="pb-2 text-right">Copy</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#283344]/50">
                    {filteredFields.map((item, idx) => (
                      <tr key={idx} className="hover:bg-[#151D2B]/60">
                        <td className="py-2 pr-3 font-mono text-[11px] text-lime-300">{item.namespace}</td>
                        <td className="py-2 pr-3 font-medium text-[#F1F5F9]">{item.field}</td>
                        <td className="py-2 pr-3 font-mono text-[#A7B3C8] break-all">{String(item.value)}</td>
                        <td className="py-2 text-right">
                          <button
                            onClick={() => {
                              navigator.clipboard.writeText(String(item.value));
                              toast.success(`Copied ${item.field}`);
                            }}
                            className="p-1 rounded text-[#64748B] hover:text-white"
                          >
                            <Copy className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>

          {/* Signal Forensics Section */}
          {!forensicData ? (
            <GlassCard>
              <EmptyState
                icon={<ShieldCheck className="w-6 h-6 text-yellow-400" />}
                title="Run Forensic Signal Measurements"
                description="Compute 2D FFT magnitude spectrum, radial frequency energy ratios, JPEG compression inspection, ELA heuristic map, and RGB pixel statistics."
                action={
                  <GradientButton loading={runningForensics} onClick={handleRunForensics} icon={<Play className="w-4 h-4" />}>
                    Run Forensic Analysis
                  </GradientButton>
                }
              />
            </GlassCard>
          ) : (
            <div className="space-y-5">
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <GlassCard className="lg:col-span-5">
                  <SectionHeader title="2D FFT Magnitude Spectrum" dotColor="#FACC15" />
                  <div className="grid grid-cols-2 gap-3 mb-3">
                    <div className="rounded-xl bg-[#090D16] border border-[#283344] p-2 h-44 flex items-center justify-center">
                      <img
                        src={resolveApiAssetUrl(activeImage.preview_url)}
                        alt="Original"
                        className="max-h-full max-w-full object-contain"
                      />
                    </div>
                    <div className="rounded-xl bg-[#090D16] border border-[#283344] p-2 h-44 flex items-center justify-center">
                      {artifacts.fft_url ? (
                        <img
                          src={resolveApiAssetUrl(artifacts.fft_url)}
                          alt="2D FFT spectrum"
                          className="max-h-full max-w-full object-contain"
                        />
                      ) : (
                        <span className="text-xs text-[#64748B]">FFT disabled</span>
                      )}
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-xs">
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Low-Freq</span>
                      <span className="font-mono text-[#F1F5F9]">
                        {freqStats.low_frequency_energy_ratio ?? "—"}
                      </span>
                    </div>
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Mid-Freq</span>
                      <span className="font-mono text-[#F1F5F9]">
                        {freqStats.mid_frequency_energy_ratio ?? "—"}
                      </span>
                    </div>
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">High-Freq</span>
                      <span className="font-mono text-[#F1F5F9]">
                        {freqStats.high_frequency_energy_ratio ?? "—"}
                      </span>
                    </div>
                  </div>
                </GlassCard>

                <GlassCard className="lg:col-span-7">
                  <SectionHeader title="Radial Frequency Profile" dotColor="#22D3EE" />
                  <div className="h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={radialProfile}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#283344" />
                        <XAxis dataKey="radius_norm" stroke="#64748B" fontSize={11} />
                        <YAxis stroke="#64748B" fontSize={11} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#111827",
                            borderColor: "#283344",
                            borderRadius: "12px",
                            fontSize: "12px",
                          }}
                        />
                        <Area
                          type="monotone"
                          dataKey="mean_log_magnitude"
                          name="Mean Log Magnitude"
                          stroke="#FACC15"
                          fill="#FACC15"
                          fillOpacity={0.2}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="text-[11px] text-[#64748B] mt-2">
                    {String(fftObj.explanation || "")}
                  </p>
                </GlassCard>
              </div>

              {/* Compression + Image Statistics */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <GlassCard className="lg:col-span-5">
                  <SectionHeader title="Compression & Heuristic ELA" dotColor="#FB923C" />
                  <div className="space-y-2 text-xs">
                    <div className="flex justify-between py-1 border-b border-[#283344]/60">
                      <span className="text-[#A7B3C8]">Format Support</span>
                      <span className="font-mono text-[#F1F5F9]">
                        {compAnalysis.supported ? "JPEG Quantization Available" : String(compAnalysis.unsupported_reason || "Non-JPEG")}
                      </span>
                    </div>
                    {Boolean(compAnalysis.supported) && (
                      <>
                        <div className="flex justify-between py-1 border-b border-[#283344]/60">
                          <span className="text-[#A7B3C8]">Progressive / Subsampling</span>
                          <span className="font-mono text-[#F1F5F9]">
                            {String(compAnalysis.progressive)} / {String(compAnalysis.chroma_subsampling)}
                          </span>
                        </div>
                        {Object.entries(qTables).map(([tid, tbl]) => (
                          <div key={tid} className="p-2 rounded-lg bg-[#151D2B] border border-[#283344] text-[11px]">
                            <span className="font-mono text-cyan-300">QTable {tid}</span>: mean={tbl.mean} (min={tbl.min}, max={tbl.max})
                          </div>
                        ))}
                      </>
                    )}
                    <div className="flex justify-between py-1 border-b border-[#283344]/60">
                      <span className="text-[#A7B3C8]">8×8 Block Boundary Ratio</span>
                      <span className="font-mono text-[#F1F5F9]">
                        {String(compAnalysis.block_boundary_ratio ?? "—")}
                      </span>
                    </div>
                    {artifacts.ela_url && (
                      <div className="pt-2">
                        <span className="text-[11px] text-[#64748B] block mb-1.5">
                          Heuristic ELA Visualization (Not a forgery mask)
                        </span>
                        <div className="h-44 rounded-xl bg-[#090D16] border border-[#283344] flex items-center justify-center p-2">
                          <img
                            src={resolveApiAssetUrl(artifacts.ela_url)}
                            alt="ELA heuristic map"
                            className="max-h-full max-w-full object-contain"
                          />
                        </div>
                      </div>
                    )}
                  </div>
                </GlassCard>

                <GlassCard className="lg:col-span-7">
                  <SectionHeader title="RGB Histograms & Spatial Statistics" dotColor="#F472B6" />
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3 text-xs">
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Mean Intensity</span>
                      <span className="font-mono text-[#F1F5F9]">{String(imgStats.mean_intensity ?? "—")}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Shannon Entropy</span>
                      <span className="font-mono text-[#F1F5F9]">{String(imgStats.shannon_entropy ?? "—")}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Edge Density</span>
                      <span className="font-mono text-[#F1F5F9]">{String(imgStats.edge_density ?? "—")}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-[#151D2B] border border-[#283344]">
                      <span className="text-[10px] text-[#64748B] block">Laplacian Var</span>
                      <span className="font-mono text-[#F1F5F9]">{String(imgStats.laplacian_variance ?? "—")}</span>
                    </div>
                  </div>
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={rgbHistogramData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#283344" />
                        <XAxis dataKey="bin" stroke="#64748B" fontSize={10} />
                        <YAxis stroke="#64748B" fontSize={10} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#111827",
                            borderColor: "#283344",
                            borderRadius: "12px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="Red" fill="#FB7185" fillOpacity={0.75} />
                        <Bar dataKey="Green" fill="#34D399" fillOpacity={0.75} />
                        <Bar dataKey="Blue" fill="#3B82F6" fillOpacity={0.75} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </GlassCard>
              </div>

              <GlassCard>
                <SectionHeader title="Categorized Forensic Findings & Limitations" dotColor="#8B5CF6" />
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
                    <span className="font-semibold text-cyan-300 block mb-1.5">Direct Measurements</span>
                    <ul className="space-y-1 text-[#A7B3C8] list-disc list-inside">
                      {(categorized.direct_measurements || []).map((x, i) => (
                        <li key={i}>{x}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
                    <span className="font-semibold text-amber-300 block mb-1.5">Heuristic Observations</span>
                    <ul className="space-y-1 text-[#A7B3C8] list-disc list-inside">
                      {(categorized.heuristic_observations || []).map((x, i) => (
                        <li key={i}>{x}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="p-3 rounded-xl bg-[#151D2B] border border-[#283344]">
                    <span className="font-semibold text-purple-300 block mb-1.5">Limitations</span>
                    <ul className="space-y-1 text-[#A7B3C8] list-disc list-inside">
                      {(categorized.limitations || []).map((x, i) => (
                        <li key={i}>{x}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </GlassCard>
            </div>
          )}
        </>
      )}
    </div>
  );
};
