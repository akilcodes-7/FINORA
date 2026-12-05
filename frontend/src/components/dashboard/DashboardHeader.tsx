"use client";

import React from "react";
import { Calendar, Plus, Sparkles, RefreshCw } from "lucide-react";
import type { DashboardPeriodPreset } from "./DashboardPeriodUtils";

interface DashboardHeaderProps {
  periodLabel: string;
  preset: DashboardPeriodPreset;
  onPresetChange: (p: DashboardPeriodPreset) => void;
  customStart: string;
  customEnd: string;
  onCustomStartChange: (v: string) => void;
  onCustomEndChange: (v: string) => void;
  currencies: string[];
  activeCurrency: string;
  onCurrencyChange: (c: string) => void;
  lastUpdated: string | null;
  isLoading?: boolean;
  onRefresh?: () => void;
  onOpenAddTransaction?: () => void;
  onOpenAriaChat: () => void;
}

export const DashboardHeader: React.FC<DashboardHeaderProps> = ({
  periodLabel,
  preset,
  onPresetChange,
  customStart,
  customEnd,
  onCustomStartChange,
  onCustomEndChange,
  currencies,
  activeCurrency,
  onCurrencyChange,
  lastUpdated,
  isLoading = false,
  onRefresh,
  onOpenAddTransaction,
  onOpenAriaChat,
}) => {
  return (
    <div className="space-y-2.5 pb-3 border-b border-[var(--border)]">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
            <Calendar className="w-3.5 h-3.5 text-[var(--blue-primary)]" />
            {periodLabel}
          </span>
          <span className="text-[var(--text-muted)]">·</span>
          <span className="px-2 py-0.5 rounded-md bg-[var(--blue-tint)] text-[var(--blue-primary)] text-[11px] font-bold tracking-wide">
            {activeCurrency}
          </span>
          {lastUpdated && (
            <>
              <span className="text-[var(--text-muted)]">·</span>
              <span className="text-[11px] text-[var(--text-muted)]">Synced {lastUpdated}</span>
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {currencies.length > 1 && (
            <select
              value={activeCurrency}
              onChange={(e) => onCurrencyChange(e.target.value)}
              aria-label="Active dashboard currency"
              className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)] focus:outline-none focus:border-[var(--blue-primary)]"
            >
              {currencies.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          )}

          <select
            value={preset}
            onChange={(e) => onPresetChange(e.target.value as DashboardPeriodPreset)}
            aria-label="Reporting period"
            className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)] focus:outline-none focus:border-[var(--blue-primary)]"
          >
            <option value="this_month">This Month</option>
            <option value="last_month">Last Month</option>
            <option value="3m">Last 3 Months</option>
            <option value="6m">Last 6 Months</option>
            <option value="this_year">This Year</option>
            <option value="overall">Overall</option>
            <option value="custom">Custom Range</option>
          </select>

          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={isLoading}
              title="Refresh verified ledger data"
              className="p-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin" : ""}`} />
            </button>
          )}

          {onOpenAddTransaction && (
            <button
              type="button"
              onClick={onOpenAddTransaction}
              className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white text-xs font-semibold cursor-pointer flex items-center gap-1.5 transition-colors"
            >
              <Plus className="w-3.5 h-3.5" /> Add Transaction
            </button>
          )}

          <button
            type="button"
            onClick={onOpenAriaChat}
            className="px-3 py-1.5 rounded-lg bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-xs font-semibold text-[var(--blue-primary)] cursor-pointer flex items-center gap-1.5 transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5" /> ORION
          </button>
        </div>
      </div>

      {preset === "custom" && (
        <div className="flex flex-wrap items-center gap-2 text-xs pt-1">
          <span className="text-[var(--text-muted)]">Range:</span>
          <input
            type="date"
            value={customStart}
            onChange={(e) => onCustomStartChange(e.target.value)}
            aria-label="Custom start date"
            className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)]"
          />
          <span className="text-[var(--text-muted)]">to</span>
          <input
            type="date"
            value={customEnd}
            onChange={(e) => onCustomEndChange(e.target.value)}
            aria-label="Custom end date"
            className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)]"
          />
        </div>
      )}
    </div>
  );
};
