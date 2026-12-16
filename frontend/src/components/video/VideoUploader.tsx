import React, { useCallback, useRef, useState } from "react";
import { Film, UploadCloud, X } from "lucide-react";
import { toast } from "sonner";
import { GlassCard, GradientButton, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import { videoApi } from "@/services/videoApi";
import type { VideoUploadResponse } from "@/types/video";
import { cn, formatBytes } from "@/utils/format";

interface VideoUploaderProps {
  video: VideoUploadResponse | null;
  onUploaded: (video: VideoUploadResponse) => void;
  onClear: () => void;
  disabled?: boolean;
}

export const VideoUploader: React.FC<VideoUploaderProps> = ({
  video,
  onUploaded,
  onClear,
  disabled,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);

  const handleFile = useCallback(
    async (file: File) => {
      setUploading(true);
      setProgress(0);
      try {
        const resp = await videoApi.uploadVideo(file, setProgress);
        onUploaded(resp);
        if (resp.warnings && resp.warnings.length > 0) {
          resp.warnings.forEach((w) => toast.warning(w));
        } else {
          toast.success(`Uploaded ${resp.original_filename}`);
        }
      } catch (err: unknown) {
        const msg =
          (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          "Video upload failed.";
        toast.error(msg);
      } finally {
        setUploading(false);
        setProgress(0);
      }
    },
    [onUploaded]
  );

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (disabled || uploading) return;
    const file = e.dataTransfer.files?.[0];
    if (file) void handleFile(file);
  };

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="1 · Video Upload"
        dotColor="#8B5CF6"
        right={
          video ? (
            <StatusPill label={video.validation_status} status={video.validation_status} />
          ) : undefined
        }
      />

      {video ? (
        <div className="space-y-3">
          <div className="flex items-start gap-3 rounded-xl bg-[#151D2B] border border-[#283344] p-3">
            <div className="w-10 h-10 rounded-xl bg-violet-500/15 border border-violet-400/40 flex items-center justify-center shrink-0">
              <Film className="w-5 h-5 text-violet-300" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-[#F1F5F9] truncate">{video.original_filename}</p>
              <p className="text-[11px] text-[#64748B] font-mono mt-0.5">
                {video.file_format.toUpperCase()} · {video.width ?? "?"}×{video.height ?? "?"} ·{" "}
                {video.frame_count ?? "?"} frames · {formatBytes(video.file_size)}
              </p>
              <p className="text-[10px] text-[#475569] font-mono mt-0.5 truncate">
                SHA-256: {video.sha256}
              </p>
            </div>
            <button
              onClick={onClear}
              className="p-1.5 rounded-lg text-[#64748B] hover:text-white hover:bg-[#222D40] shrink-0"
              aria-label="Remove video"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <p className="text-[11px] text-[#64748B]">
            The original file is stored unmodified and is never overwritten.
          </p>
        </div>
      ) : (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled && !uploading) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => !disabled && !uploading && inputRef.current?.click()}
          className={cn(
            "flex-1 flex flex-col items-center justify-center text-center rounded-2xl border-2 border-dashed transition-colors py-10 px-6 cursor-pointer",
            dragging
              ? "border-violet-400/70 bg-violet-500/10"
              : "border-[#283344] bg-[#0D1320]/60 hover:border-violet-400/50 hover:bg-violet-500/5",
            (disabled || uploading) && "opacity-60 cursor-not-allowed"
          )}
        >
          <div className="w-14 h-14 rounded-2xl bg-violet-500/15 border border-violet-400/40 flex items-center justify-center mb-3">
            {uploading ? (
              <span className="text-sm font-mono text-violet-200">{progress}%</span>
            ) : (
              <UploadCloud className="w-6 h-6 text-violet-300" />
            )}
          </div>
          <p className="text-sm font-semibold text-[#F1F5F9]">
            {uploading ? "Uploading video…" : "Drop a video here or click to browse"}
          </p>
          <p className="text-xs text-[#A7B3C8] mt-1.5 max-w-sm leading-relaxed">
            MP4, MOV, AVI, MKV or WebM. Short clips (≤ 2 min) recommended for temporal analysis.
          </p>
          {uploading && (
            <div className="w-full max-w-xs mt-4 h-2 rounded-full bg-[#1B2433] overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{
                  width: `${progress}%`,
                  background: "linear-gradient(90deg, #6D28D9, #A78BFA)",
                }}
              />
            </div>
          )}
        </div>
      )}

      <input
        ref={inputRef}
        type="file"
        accept="video/*"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) void handleFile(file);
          e.target.value = "";
        }}
      />

      {!video && !uploading && (
        <div className="mt-3 flex justify-center">
          <GradientButton
            variant="secondary"
            icon={<UploadCloud className="w-4 h-4" />}
            disabled={disabled}
            onClick={() => inputRef.current?.click()}
          >
            Select Video File
          </GradientButton>
        </div>
      )}
    </GlassCard>
  );
};
