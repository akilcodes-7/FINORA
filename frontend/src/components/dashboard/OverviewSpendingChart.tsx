"use client";

import React, { useEffect, useMemo, useState } from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { ArrowUpRight, PieChart as PieChartIcon, Layers, Store } from "lucide-react";
import { finoraApi } from "@/lib/api";
import { formatCurrency } from "@/lib/utils";

type PeriodPreset = "this_month" | "last_month" | "3m" | "6m" | "12m" | "custom";
type BreakdownMode = "category" | "merchant";

interface OverviewSpendingChartProps {
  defaultCurrency?: string;
  onDrillDownTransactions?: (filter: {
    category?: string;
    merchant?: string;
    startDate?: string;
    endDate?: string;
  }) => void;
}

const CHART_COLORS = [
  "#2563EB",
  "#0EA5E9",
  "#10B981",
  "#F59E0B",
  "#8B5CF6",
  "#EC4899",
  "#14B8A6",
  "#64748B",
];

function toIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function getPresetDates(preset: PeriodPreset, customStart: string, customEnd: string): { start: string; end: string } {
  const now = new Date();
  if (preset === "this_month") {
    return { start: toIso(new Date(now.getFullYear(), now.getMonth(), 1)), end: toIso(now) };
  }
  if (preset === "last_month") {
    const start = new Date(now.getFullYear(), now.getMonth() - 1, 1);
    const end = new Date(now.getFullYear(), now.getMonth(), 0);
    return { start: toIso(start), end: toIso(end) };
  }
  if (preset === "3m") {
    return { start: toIso(new Date(now.getFullYear(), now.getMonth() - 2, 1)), end: toIso(now) };
  }
  if (preset === "6m") {
    return { start: toIso(new Date(now.getFullYear(), now.getMonth() - 5, 1)), end: toIso(now) };
  }
  if (preset === "12m") {
    return { start: toIso(new Date(now.getFullYear(), now.getMonth() - 11, 1)), end: toIso(now) };
  }
  return {
    start: customStart || toIso(new Date(now.getFullYear(), now.getMonth(), 1)),
    end: customEnd || toIso(now),
  };
}

export const OverviewSpendingChart: React.FC<OverviewSpendingChartProps> = ({
  defaultCurrency = "INR",
  onDrillDownTransactions,
}) => {
  const [preset, setPreset] = useState<PeriodPreset>("this_month");
  const [mode, setMode] = useState<BreakdownMode>("category");
  const [customStart, setCustomStart] = useState<string>(() =>
    toIso(new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  );
  const [customEnd, setCustomEnd] = useState<string>(() => toIso(new Date()));
  const [selectedCurrency, setSelectedCurrency] = useState<string>("");
  const [availableCurrencies, setAvailableCurrencies] = useState<string[]>([]);
  const [activeIndex, setActiveIndex] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [slices, setSlices] = useState<
    Array<{ name: string; amount: number; count: number; percentage: number; color: string }>
  >([]);

  const { start, end } = useMemo(
    () => getPresetDates(preset, customStart, customEnd),
    [preset, customStart, customEnd]
  );

  useEffect(() => {
    let cancelled = false;
    async function load() {
      if (end < start) return;
      setLoading(true);
      setError(null);
      try {
        const summary = await finoraApi.getTransactionsSummary({
          startDate: start,
          endDate: end,
          currency: selectedCurrency || undefined,
        });
        if (cancelled) return;
        const ccys: string[] = summary.currencies || [];
        setAvailableCurrencies((prev) => (ccys.length > prev.length ? ccys : prev.length ? prev : ccys));

        const targetCcy = selectedCurrency || (ccys.length === 1 ? ccys[0] : ccys[0] || defaultCurrency);
        if (!selectedCurrency && ccys.length > 1) {
          setSelectedCurrency(ccys[0]);
          return;
        }

        if (mode === "category") {
          const rows = (summary.category_breakdown || []).filter(
            (r: { currency: string; net_expense: number }) =>
              r.currency === targetCcy && Number(r.net_expense) > 0
          );
          const total = rows.reduce((s: number, r: { net_expense: number }) => s + Number(r.net_expense), 0);
          setSlices(
            rows.map((r: { category: string; net_expense: number; count: number }, idx: number) => ({
              name: r.category,
              amount: Number(r.net_expense),
              count: Number(r.count || 0),
              percentage: total > 0 ? (Number(r.net_expense) / total) * 100 : 0,
              color: CHART_COLORS[idx % CHART_COLORS.length],
            }))
          );
        } else {
          const mRes = await finoraApi.getMerchantSummaries({
            startDate: start,
            endDate: end,
            currency: targetCcy,
            limit: 8,
          });
          if (cancelled) return;
          const rows = (mRes.items || []).filter((r: { net_spend: number }) => Number(r.net_spend) > 0);
          const total = rows.reduce((s: number, r: { net_spend: number }) => s + Number(r.net_spend), 0);
          setSlices(
            rows.map(
              (r: { merchant: string; net_spend: number; transaction_count: number }, idx: number) => ({
                name: r.merchant,
                amount: Number(r.net_spend),
                count: Number(r.transaction_count || 0),
                percentage: total > 0 ? (Number(r.net_spend) / total) * 100 : 0,
                color: CHART_COLORS[idx % CHART_COLORS.length],
              })
            )
          );
        }
        setActiveIndex(0);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load spending distribution.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [start, end, mode, selectedCurrency, defaultCurrency]);

  const activeCurrency = selectedCurrency || availableCurrencies[0] || defaultCurrency;
  const totalSpend = useMemo(() => slices.reduce((s, x) => s + x.amount, 0), [slices]);
  const selectedSlice = slices[activeIndex] || slices[0] || null;

  return (
    <div className="p-5 sm:p-6 rounded-2xl bg-[var(--surface)] border border-[var(--border)] shadow-sm space-y-5">
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-[var(--blue-tint)] flex items-center justify-center text-[var(--blue-primary)]">
            <PieChartIcon className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-base font-bold text-[var(--text-primary)]">
              Spending Distribution
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              Refund-adjusted net expenses · Transfers &amp; Needs-Review excluded
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Category vs Merchant switch */}
          <div className="inline-flex rounded-xl bg-[var(--surface-2)] p-1 border border-[var(--border)] text-xs">
            <button
              type="button"
              onClick={() => setMode("category")}
              className={`px-2.5 py-1 rounded-lg font-semibold flex items-center gap-1 cursor-pointer transition-colors ${
                mode === "category"
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Layers className="w-3.5 h-3.5" /> Category
            </button>
            <button
              type="button"
              onClick={() => setMode("merchant")}
              className={`px-2.5 py-1 rounded-lg font-semibold flex items-center gap-1 cursor-pointer transition-colors ${
                mode === "merchant"
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              <Store className="w-3.5 h-3.5" /> Merchant
            </button>
          </div>

          {/* Currency selector when multiple currencies exist */}
          {availableCurrencies.length > 1 && (
            <select
              value={activeCurrency}
              onChange={(e) => setSelectedCurrency(e.target.value)}
              aria-label="Spending chart currency"
              className="px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)]"
            >
              {availableCurrencies.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          )}

          {/* Time-period selector */}
          <select
            value={preset}
            onChange={(e) => setPreset(e.target.value as PeriodPreset)}
            aria-label="Spending chart time period"
            className="px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)]"
          >
            <option value="this_month">This Month</option>
            <option value="last_month">Last Month</option>
            <option value="3m">3 Months</option>
            <option value="6m">6 Months</option>
            <option value="12m">12 Months</option>
            <option value="custom">Custom</option>
          </select>
        </div>
      </div>

      {preset === "custom" && (
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <label className="flex items-center gap-1.5 text-[var(--text-secondary)]">
            From:
            <input
              type="date"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
              className="px-2.5 py-1 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-[var(--text-primary)]"
            />
          </label>
          <label className="flex items-center gap-1.5 text-[var(--text-secondary)]">
            To:
            <input
              type="date"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
              className="px-2.5 py-1 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-[var(--text-primary)]"
            />
          </label>
        </div>
      )}

      {error ? (
        <div className="p-4 rounded-xl bg-[var(--danger-bg)] text-[var(--danger-text)] text-xs font-medium">
          {error}
        </div>
      ) : loading ? (
        <div className="h-64 flex items-center justify-center text-xs text-[var(--text-muted)]">
          Loading verified spending distribution...
        </div>
      ) : slices.length === 0 ? (
        <div className="h-56 flex flex-col items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] p-6">
          <PieChartIcon className="w-7 h-7 text-[var(--text-muted)] mb-2" />
          <div className="text-sm font-semibold text-[var(--text-primary)]">
            No verified expense data for this period
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1 max-w-sm">
            Try expanding the date range or importing a bank statement to see {mode}-wise spending distribution.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          {/* Interactive Donut Chart */}
          <div className="lg:col-span-5 relative h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={slices}
                  dataKey="amount"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={64}
                  outerRadius={92}
                  paddingAngle={2}
                  onMouseEnter={(_, idx) => setActiveIndex(idx)}
                  onClick={(entry) => {
                    if (!onDrillDownTransactions || !entry?.name) return;
                    onDrillDownTransactions({
                      category: mode === "category" ? entry.name : undefined,
                      merchant: mode === "merchant" ? entry.name : undefined,
                      startDate: start,
                      endDate: end,
                    });
                  }}
                  className="cursor-pointer outline-none"
                >
                  {slices.map((s, idx) => (
                    <Cell
                      key={s.name}
                      fill={s.color}
                      stroke={idx === activeIndex ? "var(--surface)" : "transparent"}
                      strokeWidth={idx === activeIndex ? 3 : 0}
                      opacity={idx === activeIndex ? 1 : 0.82}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value: unknown) => formatCurrency(Number(value || 0), true, activeCurrency)}
                />
              </PieChart>
            </ResponsiveContainer>

            {/* Center Label */}
            {selectedSlice && (
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none px-8 text-center">
                <span className="text-[11px] font-semibold text-[var(--text-muted)] truncate max-w-[110px]">
                  {selectedSlice.name}
                </span>
                <span className="text-sm font-extrabold text-[var(--text-primary)] tabular-nums mt-0.5">
                  {formatCurrency(selectedSlice.amount, false, activeCurrency)}
                </span>
                <span className="text-[11px] font-bold text-[var(--blue-primary)] tabular-nums">
                  {selectedSlice.percentage.toFixed(1)}% · {selectedSlice.count} tx
                </span>
              </div>
            )}
          </div>

          {/* Adjacent Breakdown & Drill-down Panel */}
          <div className="lg:col-span-7 space-y-2">
            <div className="flex items-center justify-between text-xs text-[var(--text-muted)] pb-1 border-b border-[var(--border)]">
              <span>Total Net Spend ({activeCurrency})</span>
              <span className="font-bold text-[var(--text-primary)] tabular-nums">
                {formatCurrency(totalSpend, true, activeCurrency)}
              </span>
            </div>

            <div className="max-h-52 overflow-y-auto space-y-1.5 pr-1">
              {slices.map((s, idx) => (
                <button
                  key={s.name}
                  type="button"
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={() => {
                    setActiveIndex(idx);
                    if (onDrillDownTransactions) {
                      onDrillDownTransactions({
                        category: mode === "category" ? s.name : undefined,
                        merchant: mode === "merchant" ? s.name : undefined,
                        startDate: start,
                        endDate: end,
                      });
                    }
                  }}
                  className={`w-full flex items-center justify-between gap-3 px-3 py-2 rounded-xl text-left transition-colors cursor-pointer ${
                    idx === activeIndex
                      ? "bg-[var(--surface-2)] border border-[var(--border)]"
                      : "hover:bg-[var(--surface-2)] border border-transparent"
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: s.color }}
                    />
                    <span className="text-xs font-semibold text-[var(--text-primary)] truncate">
                      {s.name}
                    </span>
                    <span className="text-[11px] text-[var(--text-muted)] shrink-0">
                      ({s.count} tx)
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-xs font-bold text-[var(--text-primary)] tabular-nums">
                      {formatCurrency(s.amount, true, activeCurrency)}
                    </span>
                    <span className="text-[11px] font-semibold text-[var(--text-muted)] w-11 text-right tabular-nums">
                      {s.percentage.toFixed(1)}%
                    </span>
                    {onDrillDownTransactions && (
                      <ArrowUpRight className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                    )}
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
