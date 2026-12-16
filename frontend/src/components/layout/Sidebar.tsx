import React from "react";
import { NavLink } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  History,
  LayoutDashboard,
  Microscope,
  ScanSearch,
  Settings,
  Shield,
  SlidersHorizontal,
  Video,
  X,
} from "lucide-react";
import { ModelSelector } from "@/components/layout/ModelSelector";
import { ThemeSelector } from "@/components/layout/ThemeSelector";
import { useAppStore } from "@/stores/useAppStore";
import { cn } from "@/utils/format";

export const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, color: "#22D3EE" },
  { to: "/analysis", label: "Image Analysis", icon: ScanSearch, color: "#F472B6" },
  { to: "/video-analysis", label: "Video Analysis", icon: Video, color: "#A78BFA" },
  { to: "/enhancement", label: "Enhancement", icon: SlidersHorizontal, color: "#A3E635" },
  { to: "/forensics", label: "Forensics", icon: Microscope, color: "#FACC15" },
  { to: "/history", label: "History", icon: History, color: "#FB923C" },
  { to: "/settings", label: "Settings", icon: Settings, color: "#8B5CF6" },
];

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, onCloseMobile }) => {
  const { sidebarCollapsed, toggleSidebar } = useAppStore();

  const renderContent = (isMobile = false) => {
    const collapsed = !isMobile && sidebarCollapsed;
    return (
      <div className="flex flex-col h-full bg-[#0D111C] border-r border-[#283344] select-none">
        {/* Top Branding */}
        <div className="flex items-center justify-between px-4 h-16 border-b border-[#283344]/70 shrink-0">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-xl bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center shadow-[0_0_15px_rgba(34,211,238,0.25)] shrink-0">
              <Shield className="w-4 h-4 text-[#22D3EE]" />
            </div>
            {!collapsed && (
              <div className="leading-tight">
                <span className="font-bold text-base tracking-tight text-[#F1F5F9]">Shinigami</span>
                <span className="block text-[10px] text-[#64748B]">Forensic AI Suite</span>
              </div>
            )}
          </div>

          {isMobile ? (
            <button
              onClick={onCloseMobile}
              className="p-1.5 rounded-lg text-[#A7B3C8] hover:text-white hover:bg-[#1B2433]"
              aria-label="Close navigation menu"
            >
              <X className="w-4 h-4" />
            </button>
          ) : (
            <button
              onClick={toggleSidebar}
              className="p-1.5 rounded-lg text-[#64748B] hover:text-[#F1F5F9] hover:bg-[#1B2433] transition-colors"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 py-4 px-2.5 space-y-1.5 overflow-y-auto" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={isMobile ? onCloseMobile : undefined}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  cn(
                    "group relative flex items-center gap-3 px-3 py-2.5 rounded-r-xl rounded-l-md text-sm font-medium transition-all duration-150",
                    collapsed && "justify-center px-2 rounded-xl",
                    isActive
                      ? "text-[#F1F5F9] bg-[#151D2B]"
                      : "text-[#A7B3C8] hover:text-[#F1F5F9] hover:bg-[#151D2B]/60"
                  )
                }
                style={({ isActive }) =>
                  isActive
                    ? {
                        borderLeft: `3px solid ${item.color}`,
                        background: `linear-gradient(90deg, ${item.color}18 0%, rgba(21,29,43,0.4) 100%)`,
                      }
                    : { borderLeft: "3px solid transparent" }
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className="w-4 h-4 shrink-0 transition-transform group-hover:scale-105"
                      style={{ color: isActive ? item.color : undefined }}
                    />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                    {!collapsed && isActive && (
                      <span
                        className="ml-auto w-1.5 h-1.5 rounded-full"
                        style={{ backgroundColor: item.color, boxShadow: `0 0 8px ${item.color}` }}
                      />
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom Theme & Model Selectors */}
        <div className="p-2.5 space-y-2.5 border-t border-[#283344]/70 shrink-0">
          <ThemeSelector collapsed={collapsed} />
          <ModelSelector collapsed={collapsed} />
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden lg:block shrink-0 transition-all duration-200",
          sidebarCollapsed ? "w-[74px]" : "w-[228px]"
        )}
      >
        <div className="sticky top-0 h-screen">{renderContent(false)}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative w-64 max-w-[80vw] h-full z-10">{renderContent(true)}</div>
        </div>
      )}
    </>
  );
};
