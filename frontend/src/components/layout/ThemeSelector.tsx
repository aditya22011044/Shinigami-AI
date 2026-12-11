import React from "react";
import { useAppStore } from "@/stores/useAppStore";
import type { ThemeId } from "@/types/api";
import { cn } from "@/utils/format";

export const THEMES: Array<{
  id: ThemeId;
  name: string;
  gradient: string;
}> = [
  { id: "cyber-cyan", name: "Cyber Cyan", gradient: "linear-gradient(135deg, #22D3EE, #3B82F6, #8B5CF6)" },
  { id: "solar-orange", name: "Solar Orange", gradient: "linear-gradient(135deg, #FB923C, #F472B6, #FACC15)" },
  { id: "emerald-matrix", name: "Emerald Matrix", gradient: "linear-gradient(135deg, #34D399, #14B8A6, #22D3EE)" },
  { id: "violet-spectrum", name: "Violet Spectrum", gradient: "linear-gradient(135deg, #8B5CF6, #C084FC, #F472B6)" },
];

export const ThemeSelector: React.FC<{ collapsed?: boolean }> = ({ collapsed }) => {
  const { theme, setTheme } = useAppStore();

  if (collapsed) {
    return (
      <div className="p-2 rounded-xl bg-[#111827] border border-[#283344] flex flex-col items-center gap-2">
        {THEMES.map((t) => (
          <button
            key={t.id}
            onClick={() => setTheme(t.id)}
            title={t.name}
            aria-label={`Select ${t.name} theme`}
            style={{ background: t.gradient }}
            className={cn(
              "w-5 h-5 rounded-full transition-transform",
              theme === t.id ? "ring-2 ring-white scale-110" : "opacity-70 hover:opacity-100"
            )}
          />
        ))}
      </div>
    );
  }

  return (
    <div className="p-3 rounded-2xl bg-[#111827] border border-[#283344]">
      <div className="flex items-center justify-between mb-2.5">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
          Theme
        </span>
        <span className="text-[11px] text-[#A7B3C8]">
          {THEMES.find((t) => t.id === theme)?.name}
        </span>
      </div>
      <div className="flex items-center justify-between gap-2">
        {THEMES.map((t) => (
          <button
            key={t.id}
            onClick={() => setTheme(t.id)}
            title={t.name}
            aria-label={`Select ${t.name} theme`}
            style={{ background: t.gradient }}
            className={cn(
              "w-7 h-7 rounded-full transition-all duration-150",
              theme === t.id
                ? "ring-2 ring-white ring-offset-2 ring-offset-[#111827] scale-110"
                : "opacity-75 hover:opacity-100 hover:scale-105"
            )}
          />
        ))}
      </div>
    </div>
  );
};
