import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Check,
  Columns,
  Download,
  History,
  Maximize2,
  Redo2,
  RotateCcw,
  ScanSearch,
  SlidersHorizontal,
  Sparkles,
  SplitSquareHorizontal,
  Undo2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import { ImageLightbox } from "@/components/shared/ImageLightbox";
import {
  EmptyState,
  GlassCard,
  GradientButton,
  PageHeader,
  SectionHeader,
  StatusPill,
} from "@/components/shared/UIPrimitives";
import { api, resolveApiAssetUrl } from "@/services/api";
import { useAppStore } from "@/stores/useAppStore";
import type { DetectionResult, ImageUploadResponse } from "@/types/api";
import { formatLocalDateTime, formatPercent } from "@/utils/format";

export const EnhancementPage: React.FC = () => {
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const {
    activeImage,
    setActiveImage,
    defaultComparisonMode,
    enhancementParams,
    enhancementUndoStack,
    enhancementRedoStack,
    updateEnhancementParams,
    undoEnhancement,
    redoEnhancement,
    resetEnhancementParams,
    selectedModelId,
  } = useAppStore();

  const [viewMode, setViewMode] = useState<"side_by_side" | "slider" | "enhanced_only">(
    defaultComparisonMode
  );
  const [dividerPct, setDividerPct] = useState(50);
  const [draggingDivider, setDraggingDivider] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [lightboxOpen, setLightboxOpen] = useState(false);

  const [previewUrl, setPreviewUrl] = useState<string>("");
  const [previewing, setPreviewing] = useState(false);
  const [srNotice, setSrNotice] = useState<string | null>(null);
  const [applying, setApplying] = useState(false);
  const [savedEnhanced, setSavedEnhanced] = useState<{
    enhanced_image_id: string;
    download_url: string;
    sha256: string;
    width: number;
    height: number;
    processing_duration: number;
  } | null>(null);

  const [comparison, setComparison] = useState<{
    original?: DetectionResult;
    enhanced?: DetectionResult;
  } | null>(null);
  const [comparing, setComparing] = useState(false);

  const sliderContainerRef = useRef<HTMLDivElement>(null);

  const { data: enhancementHistory, refetch: refetchHistory } = useQuery({
    queryKey: ["enhancements", activeImage?.image_id],
    queryFn: () => api.listImageEnhancements(activeImage!.image_id),
    enabled: Boolean(activeImage?.image_id),
  });

  // Debounced preview request with AbortController to cancel stale responses
  useEffect(() => {
    if (!activeImage) {
      setPreviewUrl("");
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setPreviewing(true);
      try {
        const res = await api.previewEnhancement(
          { ...enhancementParams, image_id: activeImage.image_id },
          controller.signal
        );
        setPreviewUrl(res.preview_data_url);
        setSrNotice(res.super_resolution_notice || null);
      } catch (err: unknown) {
        if ((err as { name?: string })?.name !== "CanceledError") {
          // Non-fatal
        }
      } finally {
        setPreviewing(false);
      }
    }, 240);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [activeImage, enhancementParams]);

  const handleUpload = async (file: File) => {
    try {
      const uploaded: ImageUploadResponse = await api.uploadImage(file);
      setActiveImage(uploaded);
      setSavedEnhanced(null);
      setComparison(null);
      toast.success(`Loaded ${uploaded.filename}`);
    } catch {
      toast.error("Failed to upload image.");
    }
  };

  const handleApply = async () => {
    if (!activeImage) return;
    setApplying(true);
    try {
      const res = await api.applyEnhancement({
        ...enhancementParams,
        image_id: activeImage.image_id,
      });
      setSavedEnhanced(res);
      refetchHistory();
      toast.success(`Enhanced derivative saved (${res.width}×${res.height})`);
    } catch {
      toast.error("Failed to apply enhancement.");
    } finally {
      setApplying(false);
    }
  };

  const handleAnalyzeEnhanced = async () => {
    if (!activeImage || !savedEnhanced) return;
    setComparing(true);
    try {
      const [origRes, enhRes] = await Promise.all([
        api.startAnalysis({
          image_id: activeImage.image_id,
          model_id: selectedModelId,
          image_variant: "original",
        }),
        api.startAnalysis({
          image_id: savedEnhanced.enhanced_image_id,
          model_id: selectedModelId,
          image_variant: "enhanced",
        }),
      ]);
      // Poll until both complete (max 20s)
      const poll = async (id: string) => {
        for (let i = 0; i < 20; i++) {
          const r = await api.getAnalysis(id);
          if (["completed", "partial", "failed"].includes(r.status)) return r.detection || undefined;
          await new Promise((res) => setTimeout(res, 1000));
        }
        return undefined;
      };
      const [origDet, enhDet] = await Promise.all([
        poll(origRes.analysis_id),
        poll(enhRes.analysis_id),
      ]);
      setComparison({ original: origDet, enhanced: enhDet });
      toast.success("Separate original & enhanced analyses completed.");
    } catch {
      toast.error("Failed to analyze enhanced image.");
    } finally {
      setComparing(false);
    }
  };

  const updateDividerFromClientX = (clientX: number) => {
    const el = sliderContainerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setDividerPct(Math.max(0, Math.min(100, pct)));
  };

  const origUrl = activeImage ? resolveApiAssetUrl(activeImage.preview_url) : "";
  const enhUrl = previewUrl || origUrl;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Non-Destructive Restoration"
        title="Image Enhancement"
        subtitle="Improve image clarity while preserving the original evidence."
        actions={
          <>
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
            <GradientButton
              variant="secondary"
              icon={<Upload className="w-4 h-4" />}
              onClick={() => fileRef.current?.click()}
            >
              Upload Image
            </GradientButton>
            <GradientButton
              variant="secondary"
              disabled={!activeImage}
              icon={<RotateCcw className="w-4 h-4" />}
              onClick={resetEnhancementParams}
            >
              Reset All
            </GradientButton>
            <GradientButton
              disabled={!activeImage}
              loading={applying}
              icon={<Check className="w-4 h-4" />}
              onClick={handleApply}
            >
              Apply Enhancement
            </GradientButton>
            {savedEnhanced && (
              <a
                href={resolveApiAssetUrl(savedEnhanced.download_url)}
                download
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#1E2028] border border-lime-500/40 text-sm font-medium text-lime-300 hover:bg-lime-500/15"
              >
                <Download className="w-4 h-4" /> Download Enhanced
              </a>
            )}
          </>
        }
      />

      {!activeImage ? (
        <GlassCard>
          <EmptyState
            icon={<SlidersHorizontal className="w-7 h-7 text-lime-400" />}
            title="No image selected for enhancement"
            description="Upload an image here or reuse the image uploaded on the Image Analysis page."
            action={
              <div className="flex gap-3">
                <GradientButton onClick={() => fileRef.current?.click()} icon={<Upload className="w-4 h-4" />}>
                  Upload Image
                </GradientButton>
                <GradientButton variant="secondary" onClick={() => navigate("/analysis")}>
                  Go to Image Analysis
                </GradientButton>
              </div>
            }
          />
        </GlassCard>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          {/* LEFT ~70% (8 cols): Image Workspace */}
          <div className="xl:col-span-8 space-y-4">
            <GlassCard>
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div className="flex items-center gap-1.5 bg-[#17181E] border border-[#23252F] rounded-xl p-1">
                  {[
                    { id: "side_by_side", label: "Side by Side", icon: Columns },
                    { id: "slider", label: "Before / After", icon: SplitSquareHorizontal },
                    { id: "enhanced_only", label: "Enhanced Only", icon: Sparkles },
                  ].map((m) => {
                    const Icon = m.icon;
                    return (
                      <button
                        key={m.id}
                        onClick={() => setViewMode(m.id as typeof viewMode)}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium ${
                          viewMode === m.id
                            ? "gradient-bg-theme text-white"
                            : "text-[#A1A6B3] hover:text-white"
                        }`}
                      >
                        <Icon className="w-3.5 h-3.5" /> {m.label}
                      </button>
                    );
                  })}
                </div>

                <div className="flex items-center gap-2">
                  {previewing && <StatusPill label="Updating preview..." status="running" />}
                  <button
                    onClick={() => setZoom((z) => (z === 1 ? 1.5 : 1))}
                    className="px-2.5 py-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-xs text-[#A1A6B3] hover:text-white"
                  >
                    {zoom === 1 ? "Zoom 150%" : "Fit 100%"}
                  </button>
                  <button
                    onClick={() => setLightboxOpen(true)}
                    className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#A1A6B3] hover:text-white"
                    title="Fullscreen preview"
                  >
                    <Maximize2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {viewMode === "side_by_side" && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="rounded-2xl bg-[#08080A] border border-[#23252F] p-3">
                    <span className="text-[11px] font-medium text-[#686D7A] block mb-2">
                      BEFORE (Original)
                    </span>
                    <div className="h-[380px] flex items-center justify-center overflow-hidden">
                      <img
                        src={origUrl}
                        alt="Original"
                        style={{ transform: `scale(${zoom})` }}
                        className="max-h-full max-w-full object-contain transition-transform"
                      />
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#08080A] border border-[#23252F] p-3">
                    <span className="text-[11px] font-medium text-lime-300 block mb-2">
                      AFTER (Enhanced Preview)
                    </span>
                    <div className="h-[380px] flex items-center justify-center overflow-hidden">
                      <img
                        src={enhUrl}
                        alt="Enhanced preview"
                        style={{ transform: `scale(${zoom})` }}
                        className="max-h-full max-w-full object-contain transition-transform"
                      />
                    </div>
                  </div>
                </div>
              )}

              {viewMode === "slider" && (
                <div
                  ref={sliderContainerRef}
                  tabIndex={0}
                  role="slider"
                  aria-label="Before and after comparison divider"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={Math.round(dividerPct)}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowLeft") setDividerPct((p) => Math.max(0, p - 4));
                    if (e.key === "ArrowRight") setDividerPct((p) => Math.min(100, p + 4));
                  }}
                  onMouseDown={(e) => {
                    setDraggingDivider(true);
                    updateDividerFromClientX(e.clientX);
                  }}
                  onMouseMove={(e) => {
                    if (draggingDivider) updateDividerFromClientX(e.clientX);
                  }}
                  onMouseUp={() => setDraggingDivider(false)}
                  onMouseLeave={() => setDraggingDivider(false)}
                  onTouchMove={(e) => {
                    if (e.touches[0]) updateDividerFromClientX(e.touches[0].clientX);
                  }}
                  className="relative h-[420px] rounded-2xl bg-[#08080A] border border-[#23252F] overflow-hidden select-none cursor-ew-resize"
                >
                  <img
                    src={enhUrl}
                    alt="After enhanced"
                    className="absolute inset-0 w-full h-full object-contain pointer-events-none"
                  />
                  <div
                    className="absolute inset-0 overflow-hidden pointer-events-none"
                    style={{ clipPath: `inset(0 ${100 - dividerPct}% 0 0)` }}
                  >
                    <img
                      src={origUrl}
                      alt="Before original"
                      className="w-full h-full object-contain"
                    />
                  </div>
                  <div
                    className="absolute top-0 bottom-0 w-0.5 bg-cyan-400 shadow-[0_0_12px_#F5B81C]"
                    style={{ left: `${dividerPct}%` }}
                  >
                    <div className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-7 h-7 rounded-full bg-[#121317] border-2 border-amber-400 flex items-center justify-center text-[10px] font-bold text-amber-300">
                      ↔
                    </div>
                  </div>
                  <span className="absolute top-3 left-3 px-2.5 py-1 rounded-lg bg-black/70 text-[11px] font-medium text-white">
                    Before
                  </span>
                  <span className="absolute top-3 right-3 px-2.5 py-1 rounded-lg bg-black/70 text-[11px] font-medium text-lime-300">
                    After
                  </span>
                </div>
              )}

              {viewMode === "enhanced_only" && (
                <div className="h-[420px] rounded-2xl bg-[#08080A] border border-[#23252F] flex items-center justify-center overflow-hidden p-3">
                  <img
                    src={enhUrl}
                    alt="Enhanced preview"
                    style={{ transform: `scale(${zoom})` }}
                    className="max-h-full max-w-full object-contain transition-transform"
                  />
                </div>
              )}

              {srNotice && (
                <div className="mt-3 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
                  {srNotice}
                </div>
              )}
            </GlassCard>

            {/* Saved Derivative + Compare Original vs Enhanced */}
            {savedEnhanced && (
              <GlassCard>
                <SectionHeader
                  title="Derivative Saved & Authenticity Impact Check"
                  dotColor="#A3E635"
                  right={
                    <GradientButton
                      loading={comparing}
                      icon={<ScanSearch className="w-4 h-4" />}
                      onClick={handleAnalyzeEnhanced}
                    >
                      Analyze Enhanced Version
                    </GradientButton>
                  }
                />
                <div className="text-xs text-[#A1A6B3] space-y-1">
                  <div>
                    Enhanced ID: <span className="font-mono text-[#F4F4F6]">{savedEnhanced.enhanced_image_id}</span> ·{" "}
                    Dimensions: <span className="font-mono text-[#F4F4F6]">{savedEnhanced.width}×{savedEnhanced.height}</span> ·{" "}
                    SHA-256: <span className="font-mono">{savedEnhanced.sha256.slice(0, 16)}...</span>
                  </div>
                  <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-3 py-2 flex items-center gap-2 text-amber-200 mt-2">
                    <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>
                      Image enhancement may introduce or amplify artifacts that affect AI-detection results. Enhancement does not prove authenticity.
                    </span>
                  </div>
                </div>

                {comparison && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-4 text-xs">
                    <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
                      <span className="text-[#686D7A] block">Original AI Prob</span>
                      <span className="text-lg font-bold font-mono text-[#F4F4F6]">
                        {formatPercent(comparison.original?.ai_probability)}
                      </span>
                      <span className="block text-[11px] text-[#A1A6B3]">
                        {comparison.original?.prediction || comparison.original?.status || "Unavailable"}
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
                      <span className="text-[#686D7A] block">Enhanced AI Prob</span>
                      <span className="text-lg font-bold font-mono text-[#F4F4F6]">
                        {formatPercent(comparison.enhanced?.ai_probability)}
                      </span>
                      <span className="block text-[11px] text-[#A1A6B3]">
                        {comparison.enhanced?.prediction || comparison.enhanced?.status || "Unavailable"}
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-[#17181E] border border-[#23252F]">
                      <span className="text-[#686D7A] block">Delta (pp)</span>
                      <span className="text-lg font-bold font-mono text-amber-300">
                        {comparison.original?.ai_probability != null && comparison.enhanced?.ai_probability != null
                          ? `${((comparison.enhanced.ai_probability - comparison.original.ai_probability) * 100).toFixed(1)} pp`
                          : "—"}
                      </span>
                      <span className="block text-[11px] text-[#A1A6B3]">{selectedModelId}</span>
                    </div>
                  </div>
                )}
              </GlassCard>
            )}
          </div>

          {/* RIGHT ~30% (4 cols): Enhancement Controls */}
          <div className="xl:col-span-4 space-y-4">
            <GlassCard className="space-y-5">
              <SectionHeader
                title="Enhancement Controls"
                dotColor="#A3E635"
                right={
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={undoEnhancement}
                      disabled={enhancementUndoStack.length === 0}
                      title="Undo"
                      className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#A1A6B3] hover:text-white disabled:opacity-40"
                    >
                      <Undo2 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={redoEnhancement}
                      disabled={enhancementRedoStack.length === 0}
                      title="Redo"
                      className="p-1.5 rounded-lg bg-[#1E2028] border border-[#23252F] text-[#A1A6B3] hover:text-white disabled:opacity-40"
                    >
                      <Redo2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                }
              />

              {/* Sharpening */}
              <div className="space-y-3 pb-4 border-b border-[#23252F]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#F4F4F6]">Sharpening</span>
                  <select
                    value={enhancementParams.sharpening_algorithm}
                    onChange={(e) =>
                      updateEnhancementParams({
                        sharpening_algorithm: e.target.value as "unsharp_mask" | "gaussian",
                      })
                    }
                    className="bg-[#17181E] border border-[#23252F] rounded-lg px-2 py-1 text-xs text-[#F4F4F6]"
                  >
                    <option value="unsharp_mask">Unsharp Mask</option>
                    <option value="gaussian">Gaussian Sharpen</option>
                  </select>
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Amount</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.sharpening_amount}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={300}
                    value={enhancementParams.sharpening_amount}
                    onChange={(e) => updateEnhancementParams({ sharpening_amount: Number(e.target.value) })}
                    className="w-full accent-lime-400"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Radius</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.radius} px</span>
                  </div>
                  <input
                    type="range"
                    min={0.1}
                    max={10}
                    step={0.1}
                    value={enhancementParams.radius}
                    onChange={(e) => updateEnhancementParams({ radius: Number(e.target.value) })}
                    className="w-full accent-lime-400"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Threshold</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.threshold}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={30}
                    value={enhancementParams.threshold}
                    onChange={(e) => updateEnhancementParams({ threshold: Number(e.target.value) })}
                    className="w-full accent-lime-400"
                  />
                </div>
              </div>

              {/* Tone & Denoise */}
              <div className="space-y-3 pb-4 border-b border-[#23252F]">
                <span className="text-xs font-semibold text-[#F4F4F6] block">Tone & Noise Reduction</span>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Brightness</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.brightness}%</span>
                  </div>
                  <input
                    type="range"
                    min={50}
                    max={150}
                    value={enhancementParams.brightness}
                    onChange={(e) => updateEnhancementParams({ brightness: Number(e.target.value) })}
                    className="w-full accent-amber-400"
                  />
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Contrast</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.contrast}%</span>
                  </div>
                  <input
                    type="range"
                    min={50}
                    max={150}
                    value={enhancementParams.contrast}
                    onChange={(e) => updateEnhancementParams({ contrast: Number(e.target.value) })}
                    className="w-full accent-amber-400"
                  />
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#A1A6B3]">Noise Reduction</span>
                    <span className="font-mono text-[#F4F4F6]">{enhancementParams.noise_reduction}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={enhancementParams.noise_reduction}
                    onChange={(e) => updateEnhancementParams({ noise_reduction: Number(e.target.value) })}
                    className="w-full accent-purple-400"
                  />
                </div>
              </div>

              {/* Resize & Super-Resolution */}
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#F4F4F6]">Resize & Super-Resolution</span>
                  <div className="flex items-center gap-1">
                    {[50, 75, 100, 150, 200].map((pct) => (
                      <button
                        key={pct}
                        type="button"
                        onClick={() =>
                          updateEnhancementParams({
                            resize_width: pct === 100 ? null : Math.max(16, Math.round((activeImage.width * pct) / 100)),
                            resize_height: pct === 100 ? null : Math.max(16, Math.round((activeImage.height * pct) / 100)),
                          })
                        }
                        className="px-1.5 py-0.5 rounded bg-[#17181E] border border-[#23252F] text-[10px] font-mono text-[#A1A6B3] hover:text-white hover:border-amber-400/50"
                      >
                        {pct}%
                      </button>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-[11px] text-[#686D7A] block mb-1">Width (px)</label>
                    <input
                      type="number"
                      placeholder={String(activeImage.width)}
                      value={enhancementParams.resize_width ?? ""}
                      onChange={(e) =>
                        updateEnhancementParams({
                          resize_width: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                      className="w-full rounded-lg bg-[#17181E] border border-[#23252F] px-2.5 py-1.5 font-mono text-[#F4F4F6]"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-[#686D7A] block mb-1">Height (px)</label>
                    <input
                      type="number"
                      placeholder={String(activeImage.height)}
                      value={enhancementParams.resize_height ?? ""}
                      onChange={(e) =>
                        updateEnhancementParams({
                          resize_height: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                      className="w-full rounded-lg bg-[#17181E] border border-[#23252F] px-2.5 py-1.5 font-mono text-[#F4F4F6]"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1">
                  <label className="flex items-center gap-2 text-[#A1A6B3]">
                    <input
                      type="checkbox"
                      checked={enhancementParams.preserve_aspect_ratio}
                      onChange={(e) => updateEnhancementParams({ preserve_aspect_ratio: e.target.checked })}
                      className="accent-amber-400"
                    />
                    Lock aspect ratio
                  </label>
                  <select
                    value={enhancementParams.interpolation}
                    onChange={(e) =>
                      updateEnhancementParams({
                        interpolation: e.target.value as "lanczos" | "bicubic" | "bilinear",
                      })
                    }
                    className="bg-[#17181E] border border-[#23252F] rounded-lg px-2 py-1 text-xs text-[#F4F4F6]"
                  >
                    <option value="lanczos">Lanczos</option>
                    <option value="bicubic">Bicubic</option>
                    <option value="bilinear">Bilinear</option>
                  </select>
                </div>

                <div className="pt-2">
                  <label className="text-[11px] text-[#686D7A] block mb-1">
                    Super-Resolution (Real-ESRGAN — optional)
                  </label>
                  <select
                    value={enhancementParams.optional_super_resolution || "none"}
                    onChange={(e) =>
                      updateEnhancementParams({
                        optional_super_resolution: e.target.value as "none" | "2x" | "4x",
                      })
                    }
                    className="w-full bg-[#17181E] border border-[#23252F] rounded-lg px-2.5 py-1.5 text-xs text-[#F4F4F6]"
                  >
                    <option value="none">Disabled</option>
                    <option value="2x">2× (if Real-ESRGAN configured)</option>
                    <option value="4x">4× (if Real-ESRGAN configured)</option>
                  </select>
                  <p className="text-[11px] text-[#686D7A] mt-1">
                    Note: Super-resolution synthesizes plausible detail and cannot guarantee recovery of original pixels.
                  </p>
                </div>
              </div>
            </GlassCard>

            {/* Saved Enhancement History */}
            <GlassCard>
              <SectionHeader
                title="Enhancement History"
                dotColor="#F5B81C"
                right={<History className="w-4 h-4 text-amber-400" />}
              />
              {!enhancementHistory || enhancementHistory.length === 0 ? (
                <p className="text-xs text-[#686D7A]">
                  No applied enhancement derivatives recorded for this image yet.
                </p>
              ) : (
                <div className="space-y-2 max-h-60 overflow-y-auto text-[11px]">
                  {(enhancementHistory as Array<{
                    enhancement_id: string;
                    enhanced_image_id: string;
                    parameters: Record<string, unknown>;
                    processing_duration: number;
                    created_at: string;
                  }>).map((item) => (
                    <div
                      key={item.enhancement_id}
                      className="p-2.5 rounded-xl bg-[#17181E] border border-[#23252F] space-y-1"
                    >
                      <div className="flex justify-between font-mono text-[#F4F4F6]">
                        <span>{item.enhanced_image_id}</span>
                        <span>{item.processing_duration} ms</span>
                      </div>
                      <div className="text-[#A1A6B3]">
                        {String(item.parameters.sharpening_algorithm)} ({String(item.parameters.sharpening_amount)}%, r={String(item.parameters.radius)}, t={String(item.parameters.threshold)}) · Bright {String(item.parameters.brightness)}% · Contrast {String(item.parameters.contrast)}% · Denoise {String(item.parameters.noise_reduction)}
                      </div>
                      <div className="text-[#686D7A]">{formatLocalDateTime(item.created_at)}</div>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>
          </div>
        </div>
      )}

      <ImageLightbox
        open={lightboxOpen}
        src={enhUrl}
        title="Enhanced Image Preview"
        onClose={() => setLightboxOpen(false)}
      />
    </div>
  );
};
