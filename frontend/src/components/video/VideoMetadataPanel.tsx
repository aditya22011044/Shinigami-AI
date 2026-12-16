import React from "react";
import { FileVideo, ShieldQuestion } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { VideoMetadata, VideoProvenance } from "@/types/video";
import { formatBytes } from "@/utils/format";

interface VideoMetadataPanelProps {
  metadata?: VideoMetadata | null;
  provenance?: VideoProvenance | null;
  videoInfo?: Record<string, unknown> | null;
}

export const VideoMetadataPanel: React.FC<VideoMetadataPanelProps> = ({
  metadata,
  provenance,
  videoInfo,
}) => {
  if (!metadata && !videoInfo) {
    return (
      <GlassCard className="h-full flex flex-col">
        <SectionHeader title="Container Metadata" dotColor="#8B5CF6" />
        <EmptyState
          icon={<FileVideo className="w-5 h-5" />}
          title="No metadata"
          description="Container-level metadata is extracted from the uploaded video."
        />
      </GlassCard>
    );
  }

  const rows: Array<[string, React.ReactNode]> = [];
  const add = (label: string, value: React.ReactNode) => {
    if (value !== null && value !== undefined && value !== "" && value !== "—")
      rows.push([label, value]);
  };

  if (metadata) {
    add("Container", metadata.container_format);
    add("Video codec", metadata.video_codec);
    add("Audio codec", metadata.audio_codec);
    add(
      "Resolution",
      metadata.width && metadata.height ? `${metadata.width}×${metadata.height}` : null
    );
    add("Duration", metadata.duration != null ? `${metadata.duration.toFixed(2)} s` : null);
    add(
      "Frame rate",
      metadata.frame_rate != null ? `${metadata.frame_rate.toFixed(2)} fps` : null
    );
    add("Frame count", metadata.frame_count);
    add("Bitrate", metadata.bitrate != null ? `${Math.round(metadata.bitrate / 1000)} kbps` : null);
    add("Pixel format", metadata.pixel_format);
    add("Color", [metadata.color_space, metadata.color_range].filter(Boolean).join(" · "));
    add("Rotation", metadata.rotation != null ? `${metadata.rotation}°` : null);
    add("Encoder", metadata.encoder || metadata.encoding_software);
    add("Created", metadata.creation_time);
    add("Modified", metadata.modification_time);
    add("Streams", `${metadata.video_stream_count} video · ${metadata.audio_stream_count} audio`);
    add(
      "Audio",
      metadata.audio_sample_rate
        ? `${metadata.audio_sample_rate} Hz · ${metadata.audio_channels ?? "?"} ch`
        : null
    );
    add("File size", metadata.file_size != null ? formatBytes(metadata.file_size) : null);
  }

  if (videoInfo) {
    add("Stored file", videoInfo.original_filename as string);
    add("Format", (videoInfo.file_format as string)?.toUpperCase?.());
  }

  const sha = metadata?.sha256 || (videoInfo?.sha256 as string | undefined);

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Container Metadata"
        dotColor="#8B5CF6"
        right={
          <StatusPill
            label={metadata?.extraction_method || "unavailable"}
            status={metadata?.extraction_method === "opencv" || metadata ? "available" : "unavailable"}
          />
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-5 gap-y-2 text-xs">
        {rows.map(([label, value]) => (
          <div
            key={label}
            className="flex items-start justify-between gap-3 py-1 border-b border-[#283344]/50"
          >
            <span className="text-[#64748B] shrink-0">{label}</span>
            <span className="font-mono text-[#F1F5F9] text-right break-all">{value}</span>
          </div>
        ))}
      </div>

      {sha && (
        <div className="mt-3 rounded-xl bg-[#0D1320] border border-[#283344] p-2.5">
          <span className="text-[10px] uppercase tracking-wider text-[#64748B] block mb-0.5">
            SHA-256
          </span>
          <span className="font-mono text-[10px] text-[#A7B3C8] break-all">{sha}</span>
        </div>
      )}

      <div className="mt-4 pt-4 border-t border-[#283344]/70">
        <div className="flex items-center gap-2 mb-2">
          <ShieldQuestion className="w-4 h-4 text-[#64748B]" />
          <span className="text-[10px] uppercase tracking-wider text-[#64748B] font-semibold">
            Content Provenance (C2PA)
          </span>
        </div>
        {provenance && provenance.manifest_status !== "verification_unavailable" ? (
          <div className="space-y-1.5 text-xs">
            <Row label="Manifest" value={provenance.manifest_status} />
            <Row
              label="Signature"
              value={
                provenance.signature_valid === true
                  ? "valid"
                  : provenance.signature_valid === false
                  ? "invalid"
                  : "unknown"
              }
            />
            <Row label="Trust" value={provenance.trust_status || "—"} />
            {provenance.signer && <Row label="Signer" value={provenance.signer} />}
          </div>
        ) : (
          <p className="text-[11px] text-[#64748B] leading-relaxed">
            No C2PA / content-credentials manifest was found for this video. Absence of provenance
            does not indicate manipulation.
          </p>
        )}
      </div>
    </GlassCard>
  );
};

const Row: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="flex items-center justify-between gap-3 py-0.5">
    <span className="text-[#64748B]">{label}</span>
    <span className="font-mono text-[#F1F5F9] text-right break-all">{value}</span>
  </div>
);
