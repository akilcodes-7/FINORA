"use client";

import React from "react";
import {
  Menu,
  Bell,
  Search,
  Plus,
  Calendar,
  Sparkles,
} from "lucide-react";
import { NavTab } from "@/types/finance";
import { Button } from "@/components/common/Button";

interface HeaderProps {
  activeTab: NavTab;
  onOpenMobileMenu: () => void;
  onOpenAddTransaction: () => void;
  onOpenQuickSearch: () => void;
  onOpenNotifications: () => void;
  unreadNotificationsCount?: number;
}

export const Header: React.FC<HeaderProps> = ({
  activeTab,
  onOpenMobileMenu,
  onOpenAddTransaction,
  onOpenQuickSearch,
  onOpenNotifications,
  unreadNotificationsCount = 2,
}) => {
  const tabTitles: Partial<Record<NavTab, { title: string; subtitle: string }>> = {
    overview: {
      title: "Executive Overview",
      subtitle: "Holistic view of capital, burn rates, and financial health",
    },
    transactions: {
      title: "Ledger & Transactions",
      subtitle: "Verified transaction history, recurring classification, and audits",
    },
    analytics: {
      title: "Financial Analytics",
      subtitle: "In-depth cash flow pacing, category variance, and merchant velocity",
    },
    insights: {
      title: "Financial Intelligence",
      subtitle: "Actionable anomalies, subscription audits, and wealth accelerators",
    },
    budgets: {
      title: "Budget Allocations",
      subtitle: "Real-time expense caps and category threshold monitoring",
    },
    goals: {
      title: "Savings & Capital Goals",
      subtitle: "Deterministic milestone projections and monthly contribution pacing",
    },
    simulator: {
      title: "Scenario Simulator",
      subtitle: "Interactive what-if simulations, spending reductions, and wealth compounding",
    },
    settings: {
      title: "Platform Settings",
      subtitle: "Currency preferences, export formats, and security rules",
    },
  };

  const activeInfo = tabTitles[activeTab] || tabTitles.overview || {
    title: "Executive Overview",
    subtitle: "Holistic view of capital, burn rates, and financial health",
  };
  const { title, subtitle } = activeInfo;

  return (
    <header className="sticky top-0 z-20 flex items-center justify-between h-20 px-4 sm:px-8 bg-[#090B10]/85 backdrop-blur-md border-b border-[#141A28]">
      {/* Left: Mobile hamburger + Titles */}
      <div className="flex items-center gap-3 sm:gap-4 overflow-hidden">
        <button
          onClick={onOpenMobileMenu}
          className="md:hidden p-2 rounded-xl bg-[#111622] text-slate-300 hover:text-white border border-[#1E273A]"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="flex flex-col truncate">
          <div className="flex items-center gap-2">
            <h1 className="text-lg sm:text-xl font-semibold tracking-tight text-slate-100 truncate">
              {title}
            </h1>
          </div>
          <p className="hidden sm:block text-xs text-slate-400 truncate mt-0.5">{subtitle}</p>
        </div>
      </div>

      {/* Right: Date context + Quick search + Notifications + Add Transaction */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Live Backend Connection Indicator */}
        <div className="hidden xl:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#091712] border border-emerald-500/30 text-xs text-emerald-400 font-medium">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
          </span>
          <span>FastAPI Live</span>
          <span className="text-emerald-500/70 font-mono text-[10px]">:8000</span>
        </div>

        {/* Date Context Pill */}
        <div className="hidden lg:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#0F131D] border border-[#1A2232] text-xs text-slate-400 font-medium">
          <Calendar className="w-3.5 h-3.5 text-emerald-400" />
          <span>November 2026</span>
          <span className="w-1 h-1 rounded-full bg-slate-600" />
          <span className="text-emerald-400">Cycle Active</span>
        </div>

        {/* Global Quick Search Button */}
        <button
          onClick={onOpenQuickSearch}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#0F131D] hover:bg-[#151B29] border border-[#1A2232] hover:border-[#26334A] text-slate-400 hover:text-slate-200 text-xs transition-colors cursor-pointer"
          title="Search transactions, budgets, insights (⌘K)"
        >
          <Search className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Search</span>
          <kbd className="hidden sm:inline-block px-1.5 py-0.5 rounded text-[10px] bg-[#161D2B] border border-[#232E42] text-slate-400 font-mono">
            ⌘K
          </kbd>
        </button>

        {/* Notifications Button */}
        <button
          onClick={onOpenNotifications}
          className="relative p-2 rounded-xl bg-[#0F131D] hover:bg-[#151B29] border border-[#1A2232] hover:border-[#26334A] text-slate-400 hover:text-slate-200 transition-colors cursor-pointer"
          aria-label="View financial notifications"
        >
          <Bell className="w-4 h-4" />
          {unreadNotificationsCount > 0 && (
            <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-emerald-400 ring-4 ring-[#090B10]" />
          )}
        </button>

        {/* Add Transaction Button */}
        <Button
          variant="primary"
          size="sm"
          icon={<Plus className="w-3.5 h-3.5 stroke-[2.5]" />}
          onClick={onOpenAddTransaction}
        >
          <span className="hidden sm:inline">Add Transaction</span>
          <span className="sm:hidden">Add</span>
        </Button>
      </div>
    </header>
  );
};
