import React, { useEffect, useState } from "react";
import { Menu, Shield } from "lucide-react";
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
    <div className={cn("min-h-screen flex bg-[#090D16] text-[#F1F5F9]", reducedMotion && "reduced-motion")}>
      <Sidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0">
        {/* Mobile Top Bar */}
        <header className="lg:hidden flex items-center justify-between px-4 h-14 border-b border-[#283344] bg-[#0D111C]/90 backdrop-blur sticky top-0 z-30">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#22D3EE]" />
            <span className="font-bold text-sm">Shinigami</span>
          </div>
          <button
            onClick={() => setMobileOpen(true)}
            className="p-2 rounded-lg bg-[#1B2433] border border-[#283344] text-[#F1F5F9]"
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
