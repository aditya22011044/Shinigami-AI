import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { EnhancementParameters, ImageUploadResponse, ThemeId } from "@/types/api";

export const DEFAULT_ENHANCEMENT_PARAMS: Omit<EnhancementParameters, "image_id"> = {
  sharpening_algorithm: "unsharp_mask",
  sharpening_amount: 100,
  radius: 1.5,
  threshold: 3,
  brightness: 100,
  contrast: 100,
  noise_reduction: 0,
  resize_width: null,
  resize_height: null,
  preserve_aspect_ratio: true,
  interpolation: "lanczos",
  optional_super_resolution: "none",
};

interface AppState {
  theme: ThemeId;
  setTheme: (theme: ThemeId) => void;

  sidebarCollapsed: boolean;
  setSidebarCollapsed: (collapsed: boolean) => void;
  toggleSidebar: () => void;

  reducedMotion: boolean;
  setReducedMotion: (val: boolean) => void;

  defaultComparisonMode: "side_by_side" | "slider" | "enhanced_only";
  setDefaultComparisonMode: (mode: "side_by_side" | "slider" | "enhanced_only") => void;

  selectedModelId: string;
  setSelectedModelId: (modelId: string) => void;

  selectedVideoModelId: string;
  setSelectedVideoModelId: (modelId: string) => void;

  activeImage: ImageUploadResponse | null;
  setActiveImage: (img: ImageUploadResponse | null) => void;

  activeAnalysisId: string | null;
  setActiveAnalysisId: (id: string | null) => void;

  overlayOpacity: number;
  setOverlayOpacity: (opacity: number) => void;

  heatmapColormap: string;
  setHeatmapColormap: (cmap: string) => void;

  enhancementParams: Omit<EnhancementParameters, "image_id">;
  enhancementUndoStack: Array<Omit<EnhancementParameters, "image_id">>;
  enhancementRedoStack: Array<Omit<EnhancementParameters, "image_id">>;
  updateEnhancementParams: (patch: Partial<Omit<EnhancementParameters, "image_id">>) => void;
  undoEnhancement: () => void;
  redoEnhancement: () => void;
  resetEnhancementParams: () => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      theme: "shinigami-gold",
      setTheme: (theme) => {
        document.documentElement.setAttribute("data-theme", theme);
        set({ theme });
      },

      sidebarCollapsed: false,
      setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),

      reducedMotion: false,
      setReducedMotion: (reducedMotion) => set({ reducedMotion }),

      defaultComparisonMode: "slider",
      setDefaultComparisonMode: (defaultComparisonMode) => set({ defaultComparisonMode }),

      selectedModelId: "efficientnet_b0",
      setSelectedModelId: (selectedModelId) => set({ selectedModelId }),

      selectedVideoModelId: "efficientnet_bilstm",
      setSelectedVideoModelId: (selectedVideoModelId) => set({ selectedVideoModelId }),

      activeImage: null,
      setActiveImage: (activeImage) =>
        set({
          activeImage,
          activeAnalysisId: null,
          overlayOpacity: 60,
        }),

      activeAnalysisId: null,
      setActiveAnalysisId: (activeAnalysisId) => set({ activeAnalysisId }),

      overlayOpacity: 60,
      setOverlayOpacity: (overlayOpacity) => set({ overlayOpacity }),

      heatmapColormap: "inferno",
      setHeatmapColormap: (heatmapColormap) => set({ heatmapColormap }),

      enhancementParams: { ...DEFAULT_ENHANCEMENT_PARAMS },
      enhancementUndoStack: [],
      enhancementRedoStack: [],

      updateEnhancementParams: (patch) => {
        const cur = get().enhancementParams;
        const next = { ...cur, ...patch };
        set((s) => ({
          enhancementParams: next,
          enhancementUndoStack: [...s.enhancementUndoStack.slice(-24), cur],
          enhancementRedoStack: [],
        }));
      },

      undoEnhancement: () => {
        const stack = get().enhancementUndoStack;
        if (stack.length === 0) return;
        const prev = stack[stack.length - 1];
        const cur = get().enhancementParams;
        set((s) => ({
          enhancementParams: prev,
          enhancementUndoStack: stack.slice(0, -1),
          enhancementRedoStack: [...s.enhancementRedoStack, cur],
        }));
      },

      redoEnhancement: () => {
        const rStack = get().enhancementRedoStack;
        if (rStack.length === 0) return;
        const next = rStack[rStack.length - 1];
        const cur = get().enhancementParams;
        set((s) => ({
          enhancementParams: next,
          enhancementUndoStack: [...s.enhancementUndoStack, cur],
          enhancementRedoStack: rStack.slice(0, -1),
        }));
      },

      resetEnhancementParams: () =>
        set((s) => ({
          enhancementParams: { ...DEFAULT_ENHANCEMENT_PARAMS },
          enhancementUndoStack: [...s.enhancementUndoStack.slice(-24), s.enhancementParams],
          enhancementRedoStack: [],
        })),
    }),
    {
      name: "shinigami-ui-preferences",
      partialize: (state) => ({
        theme: state.theme,
        sidebarCollapsed: state.sidebarCollapsed,
        reducedMotion: state.reducedMotion,
        defaultComparisonMode: state.defaultComparisonMode,
        selectedModelId: state.selectedModelId,
        selectedVideoModelId: state.selectedVideoModelId,
      }),
    }
  )
);
