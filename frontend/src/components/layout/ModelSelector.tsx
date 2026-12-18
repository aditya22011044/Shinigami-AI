import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Brain, Cpu, Image as ImageIcon } from "lucide-react";
import { api } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import { useAppStore } from "@/stores/useAppStore";
import type { ModelInfo } from "@/types/api";
import { cn } from "@/utils/format";

const IMAGE_SHORT_NAMES: Record<string, string> = {
  efficientnet_b0: "EfficientNet",
  convnext_tiny: "ConvNeXt",
  vit_b_16: "ViT",
};

export const ModelSelector: React.FC<{ collapsed?: boolean }> = ({ collapsed }) => {
  const {
    selectedModelId,
    setSelectedModelId,
    selectedVideoModelId,
    setSelectedVideoModelId,
  } = useAppStore();

  const { data: imageModels } = useQuery<ModelInfo[]>({
    queryKey: ["models"],
    queryFn: api.getModels,
    staleTime: 30_000,
    retry: 1,
  });

  const { data: videoData } = useQuery({
    queryKey: ["video-models"],
    queryFn: videoApi.getModels,
    staleTime: 30_000,
    retry: 1,
  });

  // Only configured (ready) models are surfaced. modern_ai (SwinV2) is used
  // internally as the cascade fallback, so it is never shown as a selectable model.
  const readyImages = (imageModels || []).filter(
    (m) => m.status === "ready" && m.model_id !== "modern_ai"
  );
  const readyVideos = (videoData?.models || []).filter((m) => m.checkpoint_available);

  const activeImage = readyImages.find((m) => m.model_id === selectedModelId) || readyImages[0];
  const activeVideo = readyVideos.find((m) => m.model_id === selectedVideoModelId) || readyVideos[0];

  if (collapsed) {
    return (
      <div
        className="p-2 rounded-xl bg-[#111827] border border-[#283344] flex flex-col items-center gap-1.5"
        title={`Image: ${activeImage?.display_name || "—"} · Video: ${activeVideo?.display_name || "—"}`}
      >
        <Cpu className="w-4 h-4 text-cyan-400" />
        <span className="flex items-center gap-1">
          <span className={cn("w-2 h-2 rounded-full", readyImages.length ? "bg-emerald-400" : "bg-rose-400")} />
          <span className={cn("w-2 h-2 rounded-full", readyVideos.length ? "bg-emerald-400" : "bg-rose-400")} />
        </span>
      </div>
    );
  }

  return (
    <div className="p-3 rounded-2xl bg-[#111827] border border-[#283344] space-y-2.5">
      {/* Image models */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            <ImageIcon className="w-3 h-3" /> Image Model
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#1B2433] text-[#A7B3C8] uppercase">
            {activeImage?.device || "cpu"}
          </span>
        </div>
        <div className="grid grid-cols-3 gap-1">
          {readyImages.map((m) => {
            const isSelected = m.model_id === selectedModelId;
            return (
              <button
                key={m.model_id}
                onClick={() => setSelectedModelId(m.model_id)}
                title={m.display_name}
                className={cn(
                  "px-1.5 py-1.5 rounded-lg text-[10px] font-medium transition-all truncate border",
                  isSelected
                    ? "gradient-bg-theme text-white border-transparent shadow-sm"
                    : "bg-[#1B2433] text-[#F1F5F9] border-[#283344] hover:border-[#3E4F69]"
                )}
              >
                {IMAGE_SHORT_NAMES[m.model_id] || m.model_id}
              </button>
            );
          })}
        </div>
        {activeImage && (
          <div className="text-[10px] text-[#A7B3C8] truncate">{activeImage.display_name}</div>
        )}
      </div>

      {/* Video models */}
      <div className="space-y-1.5 pt-2.5 border-t border-[#283344]/70">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            <Brain className="w-3 h-3" /> Video Model
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#1B2433] text-[#A7B3C8] uppercase">
            {activeVideo?.device || "cpu"}
          </span>
        </div>
        {readyVideos.map((m) => {
          const isSelected = m.model_id === selectedVideoModelId;
          return (
            <button
              key={m.model_id}
              onClick={() => setSelectedVideoModelId(m.model_id)}
              title={m.display_name}
              className={cn(
                "w-full text-left px-2 py-1.5 rounded-lg text-[11px] font-medium transition-all truncate border",
                isSelected
                  ? "gradient-bg-theme text-white border-transparent shadow-sm"
                  : "bg-[#1B2433] text-[#F1F5F9] border-[#283344] hover:border-[#3E4F69]"
              )}
            >
              {m.display_name}
            </button>
          );
        })}
      </div>
    </div>
  );
};
