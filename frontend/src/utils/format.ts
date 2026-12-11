import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatBytes(bytes?: number | null): string {
  if (bytes === undefined || bytes === null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatDurationMs(ms?: number | null): string {
  if (ms === undefined || ms === null) return "—";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function formatLocalDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatPercent(prob?: number | null, digits = 1): string {
  if (prob === undefined || prob === null || Number.isNaN(prob)) return "—";
  return `${(prob * 100).toFixed(digits)}%`;
}

export function getAssessmentMeta(assessment?: string | null) {
  switch (assessment) {
    case "likely_ai_generated":
      return {
        label: "Likely AI-Generated",
        shortLabel: "AI-GENERATED",
        badgeClass: "bg-pink-500/15 text-pink-300 border-pink-500/40",
        dotColor: "#F472B6",
      };
    case "likely_authentic":
      return {
        label: "Likely Authentic",
        shortLabel: "AUTHENTIC",
        badgeClass: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
        dotColor: "#34D399",
      };
    default:
      return {
        label: "Inconclusive",
        shortLabel: "INCONCLUSIVE",
        badgeClass: "bg-amber-500/15 text-amber-300 border-amber-500/40",
        dotColor: "#FACC15",
      };
  }
}
