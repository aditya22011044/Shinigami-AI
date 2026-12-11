import React, { useState } from "react";
import { AlertTriangle, Download, Eye, Maximize2, RotateCcw, ZoomIn, ZoomOut } from "lucide-react";
import { resolveApiAssetUrl } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import { ImageLightbox } from "@/components/shared/ImageLightbox";
import { EmptyState, GlassCard, SectionHeader, StatusPill } from "@/components/shared/UIPrimitives";
import type { ExplainabilityResult } from "@/types/api";

interface GradCAMCardProps {
  explainability?: ExplainabilityResult | null;
  originalUrl?: string;
  onRegenerate?: (opts: { colormap: string; targetClass: string }) => Promise<void>;
  regenerating?: boolean;
}

export const GradCAMCard: React.FC<GradCAMCardProps> = ({
  explainability,
  originalUrl,
  onRegenerate,
  regenerating,
}) => {
  const { overlayOpacity, setOverlayOpacity, heatmapColormap, setHeatmapColormap } = useAppStore();
  const [syncZoom, setSyncZoom] = useState(1);
  const [targetClass, setTargetClass] = useState<"ai_generated" | "authentic">(
    (explainability?.target_class as "ai_generated" | "authentic") || "ai_generated"
  );
  const [lightbox, setLightbox] = useState<{ open: boolean; src: string; title: string }>({
    open: false,
    src: "",
    title: "",
  });

  const isCompleted = explainability?.status === "completed" && explainability.heatmap_url;
  const heatmapUrl = resolveApiAssetUrl(explainability?.heatmap_url);
  const overlayUrl = resolveApiAssetUrl(explainability?.overlay_url);

  const downloadCustomOpacityOverlay = async () => {
    if (!originalUrl || !heatmapUrl) return;
    try {
      const loadImg = (src: string) =>
        new Promise<HTMLImageElement>((resolve, reject) => {
          const im = new Image();
          im.crossOrigin = "anonymous";
          im.onload = () => resolve(im);
          im.onerror = reject;
          im.src = src;
        });

      const [origIm, heatIm] = await Promise.all([loadImg(originalUrl), loadImg(heatmapUrl)]);
      const canvas = document.createElement("canvas");
      canvas.width = origIm.naturalWidth;
      canvas.height = origIm.naturalHeight;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(origIm, 0, 0);
      ctx.globalAlpha = overlayOpacity / 100;
      ctx.drawImage(heatIm, 0, 0, canvas.width, canvas.height);
      const link = document.createElement("a");
      link.download = `aiguard_overlay_${overlayOpacity}pct.png`;
      link.href = canvas.toDataURL("image/png");
      link.click();
    } catch {
      window.open(overlayUrl, "_blank");
    }
  };

  return (
    <GlassCard>
      <SectionHeader
        title="3 · Explainability (Grad-CAM)"
        dotColor="#FB923C"
        right={
          <div className="flex flex-wrap items-center gap-2.5">
            {onRegenerate && (
              <>
                <select
                  aria-label="Target class"
                  disabled={!isCompleted || regenerating}
                  value={targetClass}
                  onChange={(e) => {
                    const next = e.target.value as "ai_generated" | "authentic";
                    setTargetClass(next);
                    onRegenerate({ colormap: heatmapColormap, targetClass: next });
                  }}
                  className="bg-[#151D2B] border border-[#283344] rounded-xl px-2.5 py-1.5 text-xs text-[#F1F5F9] disabled:opacity-40"
                >
                  <option value="ai_generated">Target: AI-Generated</option>
                  <option value="authentic">Target: Authentic</option>
                </select>
                <select
                  aria-label="Heatmap color map"
                  disabled={!isCompleted || regenerating}
                  value={heatmapColormap}
                  onChange={(e) => {
                    const next = e.target.value;
                    setHeatmapColormap(next);
                    onRegenerate({ colormap: next, targetClass });
                  }}
                  className="bg-[#151D2B] border border-[#283344] rounded-xl px-2.5 py-1.5 text-xs text-[#F1F5F9] disabled:opacity-40"
                >
                  <option value="inferno">Inferno</option>
                  <option value="viridis">Viridis</option>
                  <option value="plasma">Plasma</option>
                  <option value="jet">Jet</option>
                </select>
              </>
            )}

            <div className="flex items-center gap-1 bg-[#151D2B] border border-[#283344] rounded-xl px-2 py-1">
              <button
                type="button"
                disabled={!isCompleted}
                onClick={() => setSyncZoom((z) => Math.max(1, +(z - 0.25).toFixed(2)))}
                className="p-1 text-[#A7B3C8] hover:text-white disabled:opacity-40"
                title="Synchronized zoom out"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="text-[11px] font-mono text-[#F1F5F9] w-10 text-center">
                {Math.round(syncZoom * 100)}%
              </span>
              <button
                type="button"
                disabled={!isCompleted}
                onClick={() => setSyncZoom((z) => Math.min(3, +(z + 0.25).toFixed(2)))}
                className="p-1 text-[#A7B3C8] hover:text-white disabled:opacity-40"
                title="Synchronized zoom in"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="flex items-center gap-2 bg-[#151D2B] border border-[#283344] rounded-xl px-3 py-1.5">
              <span className="text-xs text-[#A7B3C8]">Overlay Opacity</span>
              <input
                type="range"
                min={0}
                max={100}
                value={overlayOpacity}
                onChange={(e) => setOverlayOpacity(Number(e.target.value))}
                disabled={!isCompleted}
                aria-label="Grad-CAM overlay opacity"
                className="w-24 accent-orange-400 cursor-pointer"
              />
              <span className="text-xs font-mono text-[#F1F5F9] w-9 text-right">
                {overlayOpacity}%
              </span>
              <button
                type="button"
                onClick={() => setOverlayOpacity(60)}
                disabled={!isCompleted}
                title="Reset opacity to 60%"
                className="text-[#64748B] hover:text-white disabled:opacity-40"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            </div>

            <a
              href={isCompleted ? heatmapUrl : undefined}
              download="gradcam_heatmap.png"
              aria-disabled={!isCompleted}
              onClick={(e) => {
                if (!isCompleted) e.preventDefault();
              }}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-medium ${
                isCompleted
                  ? "bg-[#1B2433] border-[#283344] text-[#F1F5F9] hover:border-orange-400/50"
                  : "bg-[#151D2B] border-[#283344] text-[#64748B] opacity-50 cursor-not-allowed"
              }`}
            >
              <Download className="w-3.5 h-3.5" /> Heatmap
            </a>
            <button
              type="button"
              onClick={downloadCustomOpacityOverlay}
              disabled={!isCompleted}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-medium ${
                isCompleted
                  ? "bg-[#1B2433] border-[#283344] text-[#F1F5F9] hover:border-orange-400/50"
                  : "bg-[#151D2B] border-[#283344] text-[#64748B] opacity-50 cursor-not-allowed"
              }`}
            >
              <Download className="w-3.5 h-3.5" /> Overlay
            </button>
          </div>
        }
      />

      {!isCompleted ? (
        <EmptyState
          icon={<Eye className="w-6 h-6" />}
          title={
            explainability?.status === "skipped" || explainability?.status === "unavailable"
              ? "Grad-CAM Explainability Unavailable"
              : "No Explainability Map Generated Yet"
          }
          description={
            explainability?.limitations?.[0] ||
            "Run an investigation with a configured detection model to generate genuine Grad-CAM spatial attribution maps."
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Panel 1: Original */}
            <div className="rounded-2xl bg-[#0D1320] border border-[#283344] p-3 flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-[#A7B3C8]">Original</span>
                <button
                  onClick={() => setLightbox({ open: true, src: originalUrl || "", title: "Original Image" })}
                  className="text-[#64748B] hover:text-white"
                  title="Enlarge original"
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="h-60 rounded-xl bg-[#090D16] flex items-center justify-center overflow-hidden">
                {originalUrl && (
                  <img
                    src={originalUrl}
                    alt="Original reference"
                    style={{ transform: `scale(${syncZoom})` }}
                    className="max-h-full max-w-full object-contain transition-transform duration-150"
                  />
                )}
              </div>
            </div>

            {/* Panel 2: Heatmap */}
            <div className="rounded-2xl bg-[#0D1320] border border-[#283344] p-3 flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-[#A7B3C8]">Grad-CAM Heatmap</span>
                <button
                  onClick={() => setLightbox({ open: true, src: heatmapUrl, title: "Grad-CAM Heatmap" })}
                  className="text-[#64748B] hover:text-white"
                  title="Enlarge heatmap"
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="h-60 rounded-xl bg-[#090D16] flex items-center justify-center overflow-hidden">
                <img
                  src={heatmapUrl}
                  alt="Grad-CAM activation heatmap"
                  style={{ transform: `scale(${syncZoom})` }}
                  className="max-h-full max-w-full object-contain transition-transform duration-150"
                />
              </div>
              <div className="flex items-center justify-between text-[10px] text-[#A7B3C8] mt-2 px-1">
                <span>Low influence</span>
                <div
                  className="h-1.5 flex-1 mx-2 rounded-full"
                  style={{ background: "linear-gradient(90deg, #000004, #781C6D, #ED6925, #FCFFA4)" }}
                />
                <span>High influence</span>
              </div>
            </div>

            {/* Panel 3: Live Opacity Overlay */}
            <div className="rounded-2xl bg-[#0D1320] border border-[#283344] p-3 flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-[#A7B3C8]">
                  Overlay ({overlayOpacity}%)
                </span>
                <div className="flex items-center gap-2">
                  <StatusPill label={explainability.target_layer || "Grad-CAM"} status="info" />
                  <button
                    onClick={() => setLightbox({ open: true, src: overlayUrl || heatmapUrl, title: "Grad-CAM Overlay" })}
                    className="text-[#64748B] hover:text-white"
                    title="Enlarge overlay"
                  >
                    <Maximize2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              <div className="relative h-60 rounded-xl bg-[#090D16] flex items-center justify-center overflow-hidden">
                {originalUrl && (
                  <img
                    src={originalUrl}
                    alt="Overlay base"
                    style={{ transform: `scale(${syncZoom})` }}
                    className="max-h-full max-w-full object-contain transition-transform duration-150"
                  />
                )}
                <img
                  src={heatmapUrl}
                  alt="Grad-CAM overlay layer"
                  style={{ opacity: overlayOpacity / 100, transform: `scale(${syncZoom})` }}
                  className="absolute inset-0 w-full h-full object-contain pointer-events-none transition-transform duration-150"
                />
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-4 py-2.5 flex items-center gap-2.5 text-xs text-amber-200">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span>
              The heatmap represents regions influencing the model prediction. It does not independently prove that these regions are AI-generated.
            </span>
          </div>
        </div>
      )}

      <ImageLightbox
        open={lightbox.open}
        src={lightbox.src}
        title={lightbox.title}
        onClose={() => setLightbox({ open: false, src: "", title: "" })}
      />
    </GlassCard>
  );
};
