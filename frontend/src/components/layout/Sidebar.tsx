"use client";

import React from "react";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  ArrowLeftRight,
  BarChart3,
  Sparkles,
  PieChart,
  Target,
  Sliders,
  Settings,
  ChevronLeft,
  ChevronRight,
  TrendingUp,
  ShieldCheck,
} from "lucide-react";
import { NavTab } from "@/types/finance";
import { cn } from "@/lib/utils";

interface SidebarProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  insightsBadgeCount?: number;
}

interface NavItem {
  id: NavTab;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string | number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onTabChange,
  collapsed,
  onToggleCollapse,
  insightsBadgeCount = 3,
}) => {
  const navItems: NavItem[] = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "transactions", label: "Transactions", icon: ArrowLeftRight },
    { id: "analytics", label: "Analytics", icon: BarChart3 },
    { id: "insights", label: "Insights", icon: Sparkles, badge: insightsBadgeCount },
    { id: "budgets", label: "Budgets", icon: PieChart },
    { id: "goals", label: "Savings Goals", icon: Target },
    { id: "simulator", label: "Simulator", icon: Sliders },
    { id: "settings", label: "Settings", icon: Settings },
  ];

  return (
    <aside
      className={cn(
        "relative flex flex-col h-screen bg-[#090B10] border-r border-[#151C2A] text-slate-300 transition-all duration-300 select-none z-30 shrink-0",
        collapsed ? "w-20" : "w-64"
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-20 px-5 border-b border-[#141A28]">
        <div className="flex items-center gap-3 overflow-hidden cursor-pointer" onClick={() => onTabChange("overview")}>
          <div className="relative flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500/20 to-emerald-950/80 border border-emerald-500/30 text-emerald-400 shrink-0 shadow-[0_0_15px_-3px_rgba(16,185,129,0.2)]">
            <span className="font-bold text-lg tracking-wider">F</span>
            <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
          </div>

          {!collapsed && (
            <motion.div
              initial={{ opacity: 0, x: -6 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -6 }}
              className="flex flex-col truncate"
            >
              <div className="flex items-center gap-1.5">
                <span className="font-bold tracking-tight text-slate-100 text-base">FINORA</span>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-emerald-950/80 text-emerald-400 border border-emerald-800/40">
                  PRO
                </span>
              </div>
              <span className="text-[11px] text-slate-500 tracking-tight">Money, made clear.</span>
            </motion.div>
          )}
        </div>

        {/* Desktop Collapse Toggle */}
        <button
          onClick={onToggleCollapse}
          className="hidden md:flex items-center justify-center w-7 h-7 rounded-lg bg-[#111622] hover:bg-[#182030] text-slate-400 hover:text-slate-200 border border-[#1C2436] transition-colors"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Navigation Items */}
      <div className="flex-1 py-5 px-3 space-y-1.5 overflow-y-auto">
        <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          {!collapsed ? "Financial Workspace" : "•••"}
        </div>

        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;

          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={cn(
                "group relative flex items-center w-full rounded-xl transition-all duration-150 text-sm font-medium",
                collapsed ? "justify-center p-3" : "px-3.5 py-2.5 gap-3",
                isActive
                  ? "bg-[#111724] text-emerald-400 border border-emerald-500/20 shadow-[0_0_12px_-2px_rgba(16,185,129,0.15)]"
                  : "text-slate-400 hover:text-slate-100 hover:bg-[#111520] border border-transparent"
              )}
            >
              {isActive && (
                <motion.div
                  layoutId="activeTabIndicator"
                  className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-emerald-400"
                  transition={{ type: "spring", stiffness: 350, damping: 30 }}
                />
              )}

              <Icon
                className={cn(
                  "w-4 h-4 shrink-0 transition-colors",
                  isActive ? "text-emerald-400" : "text-slate-400 group-hover:text-slate-200"
                )}
              />

              {!collapsed && (
                <span className="flex-1 text-left truncate tracking-tight">{item.label}</span>
              )}

              {!collapsed && item.badge && (
                <span className="px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-950/70 text-emerald-400 border border-emerald-800/40">
                  {item.badge}
                </span>
              )}

              {/* Tooltip for collapsed view */}
              {collapsed && (
                <div className="absolute left-full ml-3 px-2.5 py-1 rounded-md bg-[#161D2B] text-slate-200 text-xs font-medium border border-[#232D42] opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity whitespace-nowrap shadow-xl z-50">
                  {item.label}
                  {item.badge && <span className="ml-1.5 text-emerald-400">({item.badge})</span>}
                </div>
              )}
            </button>
          );
        })}
      </div>

      {/* Pro Tier Mini Widget */}
      {!collapsed && (
        <div className="p-3 mx-3 mb-3 rounded-xl bg-gradient-to-b from-[#111723] to-[#0D121C] border border-[#1B2335]">
          <div className="flex items-center gap-2 mb-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            <span className="text-xs font-semibold text-slate-200">Intelligence Core</span>
          </div>
          <p className="text-[11px] text-slate-400 leading-relaxed">
            Deterministic calculations active. Zero cloud hallucination.
          </p>
          <div className="mt-2.5 flex items-center justify-between text-[10px] text-slate-500 font-medium">
            <span>Status: Verified</span>
            <span className="inline-flex items-center gap-1 text-emerald-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              Optimal
            </span>
          </div>
        </div>
      )}

      {/* Profile Area */}
      <div className="p-3 border-t border-[#141A28]">
        <div
          className={cn(
            "flex items-center gap-3 p-2 rounded-xl hover:bg-[#111622] transition-colors cursor-pointer",
            collapsed && "justify-center p-2"
          )}
          onClick={() => onTabChange("settings")}
        >
          <div className="w-8 h-8 rounded-full bg-[#182030] border border-[#25324A] flex items-center justify-center text-xs font-semibold text-slate-200 shrink-0">
            AL
          </div>
          {!collapsed && (
            <div className="flex flex-col truncate">
              <span className="text-xs font-semibold text-slate-200 truncate">Alexander Laurent</span>
              <span className="text-[11px] text-slate-500 truncate">alexander@finora.io</span>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
};
