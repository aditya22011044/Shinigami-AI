import React from "react";
import { ImageOff } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader } from "@/components/shared/UIPrimitives";
import { resolveApiAssetUrl } from "@/services/api";
import type { VideoFrame } from "@/types/video";
import { cn } from "@/utils/format";

interface FrameGalleryProps {
  frames: VideoFrame[];
  selectedIndex: number | null;
  onSelect: (index: number) => void;
  isRunning?: boolean;
}

export const FrameGallery: React.FC<FrameGalleryProps> = ({
  frames,
  selectedIndex,
  onSelect,
  isRunning,
}) => {
  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Sampled Frames"
        dotColor="#8B5CF6"
        subtitle={`${frames.length} frame(s) retained for explainability`}
      />
      {frames.length === 0 ? (
        <EmptyState
          icon={<ImageOff className="w-5 h-5" />}
          title={isRunning ? "Sampling frames…" : "No frames sampled"}
          description="Frames are retained when Grad-CAM explainability is enabled for a supported model."
        />
      ) : (
        <div className="grid grid-cols-3 sm:grid-cols-4 gap-2.5 overflow-y-auto max-h-[420px] pr-1">
          {frames.map((f, i) => {
            const url = resolveApiAssetUrl(f.url || f.thumbnail_url);
            const selected = selectedIndex === i;
            return (
              <button
                key={f.frame_id}
                type="button"
                onClick={() => onSelect(i)}
                className={cn(
                  "group relative rounded-lg overflow-hidden border transition-all",
                  selected
                    ? "border-violet-400/80 ring-2 ring-violet-400/40"
                    : "border-[#283344] hover:border-violet-400/50"
                )}
              >
                {url ? (
                  <img
                    src={url}
                    alt={`Frame at ${f.timestamp ?? f.frame_index}`}
                    className="w-full h-20 object-cover bg-black"
                    loading="lazy"
                  />
                ) : (
                  <div className="w-full h-20 bg-[#151D2B] flex items-center justify-center">
                    <ImageOff className="w-4 h-4 text-[#475569]" />
                  </div>
                )}
                <span className="absolute bottom-0 inset-x-0 bg-black/65 text-[9px] font-mono text-[#E2E8F0] px-1 py-0.5 text-center">
                  {f.timestamp != null ? `${f.timestamp.toFixed(2)}s` : `#${f.frame_index}`}
                </span>
                {f.explainability_available && (
                  <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-violet-400 shadow-[0_0_6px_rgba(167,139,250,0.9)]" />
                )}
              </button>
            );
          })}
        </div>
      )}
    </GlassCard>
  );
};
