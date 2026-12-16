import React from "react";
import { Clock, ScanFace, X } from "lucide-react";
import { VideoHeatmapViewer } from "@/components/video/VideoHeatmapViewer";
import { StatusPill } from "@/components/shared/UIPrimitives";
import { resolveApiAssetUrl } from "@/services/api";
import type { VideoFrame } from "@/types/video";
import { formatPercent } from "@/utils/format";

interface FrameDetailViewerProps {
  frame: VideoFrame | null;
  onClose: () => void;
}

export const FrameDetailViewer: React.FC<FrameDetailViewerProps> = ({ frame, onClose }) => {
  if (!frame) return null;
  const frameUrl = resolveApiAssetUrl(frame.url);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      onClick={onClose}
    >
      <div
        className="aiguard-card max-w-3xl w-full max-h-[88vh] overflow-y-auto p-5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-semibold text-[#F1F5F9]">
              Frame #{frame.frame_index}
              {frame.timestamp != null && (
                <span className="text-[#A7B3C8] font-mono text-sm ml-2">
                  @ {frame.timestamp.toFixed(2)}s
                </span>
              )}
            </h3>
            <div className="flex flex-wrap items-center gap-3 mt-2 text-[11px] text-[#A7B3C8]">
              <span className="inline-flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                clip {frame.clip_index ?? "—"}
              </span>
              <span className="inline-flex items-center gap-1">
                <ScanFace className="w-3.5 h-3.5" />
                {frame.face_detected
                  ? `face detected${frame.face_confidence != null ? ` (${formatPercent(frame.face_confidence, 0)})` : ""}`
                  : "no face detected"}
              </span>
              <StatusPill
                label={frame.explainability_available ? "Grad-CAM ready" : "no Grad-CAM"}
                status={frame.explainability_available ? "completed" : "unavailable"}
              />
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#64748B] hover:text-white hover:bg-[#222D40] shrink-0"
            aria-label="Close frame detail"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-[#283344] overflow-hidden bg-black">
            {frameUrl ? (
              <img src={frameUrl} alt="Selected frame" className="w-full object-contain max-h-64" />
            ) : (
              <div className="h-48 flex items-center justify-center text-[11px] text-[#475569]">
                Frame image unavailable
              </div>
            )}
          </div>
          <VideoHeatmapViewer frame={frame} embedded />
        </div>
      </div>
    </div>
  );
};
