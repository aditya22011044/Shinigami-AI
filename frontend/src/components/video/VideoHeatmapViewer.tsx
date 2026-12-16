import React from "react";
import { Flame } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader } from "@/components/shared/UIPrimitives";
import { resolveApiAssetUrl } from "@/services/api";
import type { VideoFrame } from "@/types/video";

interface VideoHeatmapViewerProps {
  frame?: VideoFrame | null;
  embedded?: boolean;
}

export const VideoHeatmapViewer: React.FC<VideoHeatmapViewerProps> = ({ frame, embedded }) => {
  const ex = frame?.explainability || null;
  const frameUrl = resolveApiAssetUrl(frame?.url);
  const heatmapUrl = resolveApiAssetUrl(ex?.heatmap_url);
  const overlayUrl = resolveApiAssetUrl(ex?.overlay_url);
  const hasXai = Boolean(frame?.explainability_available && (heatmapUrl || overlayUrl));

  const body = (
    <>
      {!frame ? (
        <EmptyState
          icon={<Flame className="w-5 h-5" />}
          title="No frame selected"
          description="Select a sampled frame from the gallery to inspect its Grad-CAM heatmap and overlay."
        />
      ) : !hasXai ? (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-[11px] text-amber-200">
          Grad-CAM is not available for this frame. This can happen when the model does not support
          explainability (e.g. the Modern-AI / VideoMAE detectors) or explainability is disabled.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <Panel title="Frame" url={frameUrl} />
          <Panel title="Grad-CAM Heatmap" url={heatmapUrl} />
          <Panel title="Overlay" url={overlayUrl} />
        </div>
      )}
      {hasXai && (
        <p className="text-[10px] text-[#64748B] mt-3 leading-relaxed">
          Highlighted regions indicate model influence for the target class. They do not
          independently establish that the content is manipulated or AI-generated.
        </p>
      )}
    </>
  );

  if (embedded) {
    return <div className="space-y-3">{body}</div>;
  }

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="Frame Explainability"
        dotColor="#8B5CF6"
        subtitle={ex?.target_layer ? `Target layer: ${ex.target_layer}` : undefined}
      />
      {body}
    </GlassCard>
  );
};

const Panel: React.FC<{ title: string; url: string }> = ({ title, url }) => (
  <div className="rounded-xl border border-[#283344] overflow-hidden bg-black">
    <div className="aspect-square flex items-center justify-center">
      {url ? (
        <img src={url} alt={title} className="w-full h-full object-contain" />
      ) : (
        <span className="text-[10px] text-[#475569]">Unavailable</span>
      )}
    </div>
    <p className="text-[10px] text-[#A7B3C8] px-2 py-1.5 bg-[#151D2B] border-t border-[#283344] text-center">
      {title}
    </p>
  </div>
);
