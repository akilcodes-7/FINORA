"use client";

import React from "react";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  TrendingUp,
  ShieldCheck,
  Sliders,
  Clock,
  Sparkles,
  Settings,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { NavTab } from "@/types/finance";
import { cn } from "@/lib/utils";

interface FigmaSidebarProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export const FigmaSidebar: React.FC<FigmaSidebarProps> = ({
  activeTab,
  onTabChange,
  collapsed,
  onToggleCollapse,
}) => {
  const navItems = [
    { id: "overview" as NavTab, label: "Overview", icon: LayoutDashboard },
    { id: "cashflow" as NavTab, label: "Cash flow", icon: TrendingUp },
    { id: "safetospend" as NavTab, label: "Safe to spend", icon: ShieldCheck },
    { id: "simulate" as NavTab, label: "Simulate", icon: Sliders },
    { id: "activity" as NavTab, label: "Activity", icon: Clock },
    { id: "aria" as NavTab, label: "ORION AI", icon: Sparkles, badge: "AI" },
    { id: "settings" as NavTab, label: "Settings", icon: Settings },
  ];

  return (
    <aside
      className={cn(
        "relative flex flex-col h-screen bg-[#060a08] border-r border-[#121f18] text-[#788f82] transition-all duration-300 select-none z-30 shrink-0",
        collapsed ? "w-20" : "w-60"
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-20 px-5 border-b border-[#121f18]">
        <div
          className="flex items-center gap-2.5 overflow-hidden cursor-pointer"
          onClick={() => onTabChange("overview")}
        >
          <div className="relative flex items-center justify-center w-8 h-8 rounded-lg bg-[#0e1a14] border border-[#1b3427] text-[#9be8ba] font-bold text-sm shadow-[0_0_12px_rgba(155,232,186,0.2)] shrink-0">
            F
            <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-[#9be8ba] animate-pulse" />
          </div>

          {!collapsed && (
            <div className="flex items-center gap-1.5 truncate">
              <span className="font-bold tracking-wider text-white text-base">FINORA</span>
            </div>
          )}
        </div>

        <button
          onClick={onToggleCollapse}
          className="hidden md:flex items-center justify-center w-6 h-6 rounded-lg bg-[#0e1712] hover:bg-[#14231b] text-[#788f82] hover:text-[#9be8ba] border border-[#17261e] transition-colors cursor-pointer"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronRight className="w-3.5 h-3.5" /> : <ChevronLeft className="w-3.5 h-3.5" />}
        </button>
      </div>

      {/* Navigation Items */}
      <div className="flex-1 py-5 px-3 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;

          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={cn(
                "group relative flex items-center w-full rounded-xl transition-all duration-150 text-xs font-medium cursor-pointer",
                collapsed ? "justify-center p-3" : "px-3.5 py-2.5 gap-3",
                isActive
                  ? "bg-[#13241b] text-[#9be8ba] border border-[#1f3a2c] shadow-[0_0_12px_-2px_rgba(155,232,186,0.15)]"
                  : "text-[#788f82] hover:text-white hover:bg-[#0c1410] border border-transparent"
              )}
            >
              {isActive && (
                <motion.div
                  layoutId="figmaActiveTabIndicator"
                  className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-[#9be8ba]"
                  transition={{ type: "spring", stiffness: 350, damping: 30 }}
                />
              )}

              <Icon
                className={cn(
                  "w-4 h-4 shrink-0 transition-colors",
                  isActive ? "text-[#9be8ba]" : "text-[#788f82] group-hover:text-white"
                )}
              />

              {!collapsed && (
                <span className="flex-1 text-left truncate tracking-tight">{item.label}</span>
              )}

              {!collapsed && item.badge && (
                <span className="px-1.5 py-0.2 rounded-full text-[9px] font-bold bg-[#172c21] text-[#9be8ba] border border-[#234232]">
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Bottom Profile Pill */}
      <div className="p-3 border-t border-[#121f18]">
        <div
          className={cn(
            "flex items-center gap-2.5 p-2 rounded-xl hover:bg-[#0c1410] transition-colors cursor-pointer",
            collapsed && "justify-center p-2"
          )}
          onClick={() => onTabChange("settings")}
        >
          <div className="w-7 h-7 rounded-full bg-[#122119] border border-[#1d3528] flex items-center justify-center text-[11px] font-semibold text-[#9be8ba] shrink-0">
            AL
          </div>
          {!collapsed && (
            <div className="flex flex-col truncate">
              <span className="text-xs font-medium text-white truncate">Alexander Laurent</span>
              <span className="text-[10px] text-[#556b60] truncate">Pro Membership</span>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
};
