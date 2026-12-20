import React, { useEffect, useState } from "react";
import { Menu } from "lucide-react";
import shiniLogo from "@images/shini-logo.png";
import { Sidebar } from "@/components/layout/Sidebar";
import { useAppStore } from "@/stores/useAppStore";
import { cn } from "@/utils/format";

export const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { theme, reducedMotion } = useAppStore();

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  return (
    <div
      className={cn(
        "min-h-screen flex bg-[#08080A] text-[#F4F4F6]",
        reducedMotion && "reduced-motion"
      )}
    >
      <Sidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0">
        {/* Mobile Top Bar */}
        <header className="lg:hidden flex items-center justify-between px-4 h-14 border-b border-[#23252F] bg-[#0C0C0F]/95 backdrop-blur sticky top-0 z-30">
          <div className="flex items-center gap-2.5">
            <img
              src={shiniLogo}
              alt="Shinigami AI"
              className="w-7 h-7 rounded-full object-cover ring-1 ring-amber-400/60"
            />
            <span className="font-display font-bold text-sm tracking-[0.08em]">SHINIGAMI</span>
          </div>
          <button
            onClick={() => setMobileOpen(true)}
            className="p-2 rounded-lg bg-[#17181E] border border-[#23252F] text-[#F4F4F6]"
            aria-label="Open navigation menu"
          >
            <Menu className="w-4 h-4" />
          </button>
        </header>

        <main className="flex-1 w-full max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6">
          {children}
        </main>
      </div>
    </div>
  );
};
