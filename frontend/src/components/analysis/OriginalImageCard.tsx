import React, { useRef, useState } from "react";
import {
  Download,
  FileImage,
  Info,
  Maximize2,
  RefreshCw,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { toast } from "sonner";
import { api, resolveApiAssetUrl } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { ImageLightbox } from "@/components/shared/ImageLightbox";
import { GlassCard, GradientButton, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import { formatBytes, formatLocalDateTime } from "@/utils/format";

const ALLOWED_EXTS = new Set(["jpg", "jpeg", "png", "webp"]);

export const OriginalImageCard: React.FC = () => {
  const { activeImage, setActiveImage } = useAppStore();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const handleFile = async (file: File) => {
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    if (!ALLOWED_EXTS.has(ext)) {
      toast.error("Unsupported file format. Please upload JPG, JPEG, PNG, or WEBP.");
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      toast.error("File exceeds the 20 MB upload limit.");
      return;
    }
    setUploading(true);
    setUploadPct(0);
    try {
      const uploaded = await api.uploadImage(file, setUploadPct);
      setActiveImage(uploaded);
      toast.success(`Uploaded ${uploaded.filename} (${uploaded.width}×${uploaded.height})`);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Image upload failed.";
      toast.error(msg);
    } finally {
      setUploading(false);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f) handleFile(f);
  };

  const previewUrl = activeImage ? resolveApiAssetUrl(activeImage.preview_url) : "";

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="1 · Original Image"
        dotColor="#F5B81C"
        right={
          activeImage && (
            <StatusPill
              label={activeImage.variant_type === "enhanced" ? "Enhanced Variant" : "Original Preserved"}
              status={activeImage.variant_type === "enhanced" ? "unverified" : "verified"}
            />
          )
        }
      />

      <input
        ref={inputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
          e.target.value = "";
        }}
      />

      {!activeImage ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex-1 min-h-[280px] rounded-2xl border-2 border-dashed flex flex-col items-center justify-center p-6 text-center transition-colors ${
            dragging
              ? "border-amber-400 bg-amber-500/10"
              : "border-[#23252F] bg-[#0D0E12]/70 hover:border-[#353847]"
          }`}
        >
          <div className="w-14 h-14 rounded-2xl bg-[#1E2028] border border-[#23252F] flex items-center justify-center mb-3 text-amber-400">
            <UploadCloud className="w-7 h-7" />
          </div>
          <p className="text-sm font-medium text-[#F4F4F6]">Drag and drop your image here</p>
          <p className="text-xs text-[#686D7A] mt-1">or browse files from your computer</p>

          <div className="mt-4">
            <GradientButton
              onClick={() => inputRef.current?.click()}
              loading={uploading}
              icon={<FileImage className="w-4 h-4" />}
            >
              {uploading ? `Uploading ${uploadPct}%` : "Browse Files"}
            </GradientButton>
          </div>

          <p className="text-[11px] text-[#686D7A] mt-4">
            Supported: JPG, JPEG, PNG, WEBP · Max 20 MB · Max 40 MP
          </p>
        </div>
      ) : (
        <div className="flex-1 flex flex-col justify-between gap-4">
          <div
            onClick={() => setLightboxOpen(true)}
            className="relative group rounded-2xl overflow-hidden bg-[#08080A] border border-[#23252F] h-56 flex items-center justify-center cursor-zoom-in"
          >
            <img
              src={previewUrl}
              alt={activeImage.filename}
              className="max-h-full max-w-full object-contain"
            />
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setLightboxOpen(true);
              }}
              className="absolute top-2.5 right-2.5 p-1.5 rounded-lg bg-black/65 border border-white/15 text-white opacity-0 group-hover:opacity-100 transition-opacity"
              aria-label="Fullscreen preview"
              title="Fullscreen preview"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex justify-between gap-2 py-1 border-b border-[#23252F]/60">
              <span className="text-[#686D7A]">File</span>
              <span className="font-mono text-[#F4F4F6] truncate max-w-[210px]" title={activeImage.filename}>
                {activeImage.filename}
              </span>
            </div>
            <div className="flex justify-between gap-2 py-1 border-b border-[#23252F]/60">
              <span className="text-[#686D7A]">Format · Size</span>
              <span className="font-mono text-[#F4F4F6]">
                {activeImage.format} · {formatBytes(activeImage.size_bytes)}
              </span>
            </div>
            <div className="flex justify-between gap-2 py-1 border-b border-[#23252F]/60">
              <span className="text-[#686D7A]">Dimensions</span>
              <span className="font-mono text-[#F4F4F6]">
                {activeImage.width} × {activeImage.height} ({activeImage.aspect_ratio})
              </span>
            </div>
            {detailsOpen && (
              <div className="space-y-2 pt-1 text-[11px]">
                <div className="flex justify-between gap-2">
                  <span className="text-[#686D7A]">SHA-256</span>
                  <span className="font-mono text-[#A1A6B3] truncate max-w-[190px]" title={activeImage.sha256}>
                    {activeImage.sha256}
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-[#686D7A]">Uploaded</span>
                  <span className="font-mono text-[#A1A6B3]">
                    {formatLocalDateTime(activeImage.created_at)}
                  </span>
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-amber-400/50"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Replace
            </button>
            <a
              href={previewUrl}
              download={activeImage.filename}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#F4F4F6] hover:border-amber-400/50"
            >
              <Download className="w-3.5 h-3.5" /> Original
            </a>
            <button
              type="button"
              onClick={() => setDetailsOpen((v) => !v)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#A1A6B3] hover:text-white"
            >
              <Info className="w-3.5 h-3.5" /> {detailsOpen ? "Less" : "Details"}
            </button>
            <button
              type="button"
              onClick={() => setActiveImage(null)}
              className="ml-auto inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 hover:bg-rose-500/20"
              title="Remove active image from workspace"
            >
              <Trash2 className="w-3.5 h-3.5" /> Remove
            </button>
          </div>
        </div>
      )}

      <ImageLightbox
        open={lightboxOpen}
        src={previewUrl}
        title={activeImage?.filename || "Original Image"}
        onClose={() => setLightboxOpen(false)}
      />
    </GlassCard>
  );
};
