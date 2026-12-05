"use client";

import React from "react";
import { Menu, Sparkles, Clock, Search } from "lucide-react";
import { AnimatedCounter } from "@/components/common/AnimatedCounter";

interface FigmaHeaderProps {
  onOpenMobileMenu: () => void;
  onOpenActivityModal: () => void;
  onOpenAriaChat: () => void;
  totalBalance?: number;
  monthlyIncome?: number;
  monthlyExpenses?: number;
  savingsRate?: number;
}

export const FigmaHeader: React.FC<FigmaHeaderProps> = ({
  onOpenMobileMenu,
  onOpenActivityModal,
  onOpenAriaChat,
  totalBalance = 48562.0,
  monthlyIncome = 8400.0,
  monthlyExpenses = 3210.0,
  savingsRate = 61.8,
}) => {
  return (
    <header className="sticky top-0 z-20 bg-[#080e0b]/90 backdrop-blur-md border-b border-[#13221b] px-4 sm:px-8 py-4 space-y-4">
      {/* Top Title Bar */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button
            onClick={onOpenMobileMenu}
            className="md:hidden p-2 rounded-xl bg-[#0d1612] text-[#788f82] hover:text-white border border-[#17271f]"
            aria-label="Open navigation menu"
          >
            <Menu className="w-5 h-5" />
          </button>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white">
              Your money, in focus.
            </h1>
          </div>
        </div>

        {/* Right actions */}
        <div className="flex items-center gap-2.5">
          {/* Activity Modal Trigger */}
          <button
            onClick={onOpenActivityModal}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#101b15] hover:bg-[#16271e] text-[#9be8ba] border border-[#1b3125] text-xs font-semibold transition-colors cursor-pointer"
          >
            <Clock className="w-3.5 h-3.5" />
            <span>Activity</span>
          </button>

          {/* ORION trigger */}
          <button
            onClick={onOpenAriaChat}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#13241b] hover:bg-[#192f23] text-[#9be8ba] border border-[#1f3a2c] text-xs font-semibold transition-colors cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>ORION AI</span>
          </button>
        </div>
      </div>

      {/* 4 Metric Strips Matching Figma Top Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4 pt-1">
        {/* Metric 1: Net Worth */}
        <div className="p-3.5 sm:p-4 rounded-2xl bg-[#0c1410] border border-[#16271e] hover:border-[#213b2c] transition-colors">
          <div className="flex items-center justify-between text-xs text-[#788f82] mb-1">
            <span className="font-medium text-[11px] uppercase tracking-wider">Total Net Worth</span>
            <span className="px-1.5 py-0.2 rounded-full text-[10px] font-semibold bg-[#13241b] text-[#9be8ba] border border-[#1f3a2c]">
              +18%
            </span>
          </div>
          <div className="text-xl sm:text-2xl font-bold tracking-tight text-white">
            <AnimatedCounter value={totalBalance} format="currency" />
          </div>
        </div>

        {/* Metric 2: Monthly Inflow */}
        <div className="p-3.5 sm:p-4 rounded-2xl bg-[#0c1410] border border-[#16271e] hover:border-[#213b2c] transition-colors">
          <div className="flex items-center justify-between text-xs text-[#788f82] mb-1">
            <span className="font-medium text-[11px] uppercase tracking-wider">Monthly Inflow</span>
            <span className="text-[10px] text-[#556b60]">Salary</span>
          </div>
          <div className="text-xl sm:text-2xl font-bold tracking-tight text-[#9be8ba]">
            <AnimatedCounter value={monthlyIncome} format="currency" />
          </div>
        </div>

        {/* Metric 3: Monthly Outflow */}
        <div className="p-3.5 sm:p-4 rounded-2xl bg-[#0c1410] border border-[#16271e] hover:border-[#213b2c] transition-colors">
          <div className="flex items-center justify-between text-xs text-[#788f82] mb-1">
            <span className="font-medium text-[11px] uppercase tracking-wider">Monthly Outflow</span>
            <span className="text-[10px] text-[#556b60]">Pacing</span>
          </div>
          <div className="text-xl sm:text-2xl font-bold tracking-tight text-slate-200">
            <AnimatedCounter value={monthlyExpenses} format="currency" />
          </div>
        </div>

        {/* Metric 4: Savings Rate */}
        <div className="p-3.5 sm:p-4 rounded-2xl bg-[#0c1410] border border-[#16271e] hover:border-[#213b2c] transition-colors">
          <div className="flex items-center justify-between text-xs text-[#788f82] mb-1">
            <span className="font-medium text-[11px] uppercase tracking-wider">Savings Rate</span>
            <span className="px-1.5 py-0.2 rounded-full text-[10px] font-semibold bg-[#13241b] text-[#9be8ba] border border-[#1f3a2c]">
              Target Met
            </span>
          </div>
          <div className="text-xl sm:text-2xl font-bold tracking-tight text-white">
            <AnimatedCounter value={savingsRate} format="percent" />
          </div>
        </div>
      </div>
    </header>
  );
};
