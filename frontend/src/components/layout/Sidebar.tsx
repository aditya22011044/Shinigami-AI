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
  SlidersHorizontal,
  Video,
  X,
} from "lucide-react";
import shiniLogo from "@images/shini-logo.png";
import shiniLeftBg from "@/assets/shini-left.png";
import { ModelSelector } from "@/components/layout/ModelSelector";
import { ThemeSelector } from "@/components/layout/ThemeSelector";
import { useAppStore } from "@/stores/useAppStore";
import { cn } from "@/utils/format";

export const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/analysis", label: "Image Analysis", icon: ScanSearch },
  { to: "/video-analysis", label: "Video Analysis", icon: Video },
  { to: "/enhancement", label: "Enhancement", icon: SlidersHorizontal },
  { to: "/forensics", label: "Forensics", icon: Microscope },
  { to: "/history", label: "History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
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
      <div className="relative flex flex-col h-full bg-[#0C0C0F] border-r border-[#23252F] select-none overflow-hidden">
        {/* Shinigami-Left Subtle Atmospheric Backdrop */}
        {!collapsed && (
          <div
            className="pointer-events-none absolute inset-x-0 top-14 bottom-24 z-0 overflow-hidden"
            aria-hidden="true"
          >
            <div
              className="absolute inset-0"
              style={{
                background:
                  "radial-gradient(ellipse at 50% 38%, rgba(255,255,255,0.055) 0%, rgba(12,12,15,0) 72%)",
              }}
            />
            <img
              src={shiniLeftBg}
              alt=""
              className="w-full h-full object-cover object-top opacity-[0.17] grayscale contrast-125 brightness-110 scale-[1.06]"
            />
            <div className="absolute inset-0 bg-gradient-to-b from-[#0C0C0F]/80 via-transparent to-[#0C0C0F]/95" />
          </div>
        )}

        {/* Top Branding with shini-logo */}
        <div className="relative z-10 flex items-center justify-between px-4 h-[70px] border-b border-[#23252F]/80 shrink-0 bg-[#0C0C0F]/75 backdrop-blur-sm">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-10 h-10 rounded-full ring-2 ring-amber-400/65 shadow-[0_0_18px_var(--theme-glow)] overflow-hidden bg-[#09090B] shrink-0">
              <img
                src={shiniLogo}
                alt="Shinigami AI Logo"
                className="w-full h-full object-cover scale-110"
              />
            </div>
            {!collapsed && (
              <div className="leading-tight min-w-0">
                <span className="font-display font-bold text-[15px] tracking-[0.1em] text-[#F4F4F6] block truncate">
                  SHINIGAMI
                </span>
                <span className="block text-[11px] text-[#8E93A1] tracking-wide">
                  Forensic AI Suite
                </span>
              </div>
            )}
          </div>

          {isMobile ? (
            <button
              onClick={onCloseMobile}
              className="p-1.5 rounded-lg text-[#A1A6B3] hover:text-white hover:bg-[#1E2028]"
              aria-label="Close navigation menu"
            >
              <X className="w-4 h-4" />
            </button>
          ) : (
            <button
              onClick={toggleSidebar}
              className="p-1.5 rounded-lg text-[#686D7A] hover:text-[#F4F4F6] hover:bg-[#1E2028] transition-colors"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>
          )}
        </div>

        {/* Navigation Links */}
        <nav
          className="relative z-10 flex-1 py-4 px-3 space-y-1.5 overflow-y-auto"
          aria-label="Primary Navigation"
        >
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
                    "group relative flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-[13.5px] transition-all duration-150",
                    collapsed && "justify-center px-2",
                    isActive
                      ? "gradient-bg-theme font-semibold shadow-[0_4px_20px_var(--theme-glow)]"
                      : "text-[#B4B9C5] font-medium hover:text-[#F4F4F6] hover:bg-white/[0.06]"
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={cn(
                        "w-4 h-4 shrink-0 transition-transform duration-150 group-hover:scale-105",
                        isActive ? "stroke-[2.3]" : "text-[#8E93A1] group-hover:text-[#F4F4F6]"
                      )}
                    />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom Model & Theme Selectors */}
        <div className="relative z-10 p-3 space-y-2.5 border-t border-[#23252F]/80 shrink-0 bg-[#0C0C0F]/85 backdrop-blur-md">
          <ModelSelector collapsed={collapsed} />
          <ThemeSelector collapsed={collapsed} />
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
          sidebarCollapsed ? "w-[74px]" : "w-[238px]"
        )}
      >
        <div className="sticky top-0 h-screen">{renderContent(false)}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative w-64 max-w-[82vw] h-full z-10">{renderContent(true)}</div>
        </div>
      )}
    </>
  );
};
