import React from "react";
import { Film } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader } from "@/components/shared/UIPrimitives";
import { resolveApiAssetUrl } from "@/services/api";

interface VideoPlayerProps {
  streamUrl?: string | null;
  title?: string;
}

export const VideoPlayer: React.FC<VideoPlayerProps> = ({ streamUrl, title }) => {
  const src = resolveApiAssetUrl(streamUrl);
  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader title="Source Video" dotColor="#8B5CF6" />
      {src ? (
        <div className="flex-1 flex flex-col items-center justify-center gap-2">
          <video
            key={src}
            src={src}
            controls
            playsInline
            preload="metadata"
            className="w-full max-h-[320px] rounded-xl bg-black border border-[#283344]"
          />
          {title && <p className="text-[11px] text-[#64748B] font-mono truncate">{title}</p>}
        </div>
      ) : (
        <EmptyState
          icon={<Film className="w-5 h-5" />}
          title="No video loaded"
          description="Upload a video to preview it here. Playback uses the browser-playable preview stream."
        />
      )}
    </GlassCard>
  );
};
