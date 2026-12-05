"use client";

import React, { useMemo, useState } from "react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { formatCompactCurrency, formatCurrency } from "@/lib/utils";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

export interface CashFlowPoint {
  period: string;
  currency: string;
  income: number;
  expenses: number;
  net: number;
  transaction_count?: number;
}

interface CashFlowChartProps {
  currency: string;
  series: CashFlowPoint[];
  range: "3m" | "6m" | "12m";
  onRangeChange: (r: "3m" | "6m" | "12m") => void;
  groupBy: "day" | "week" | "month";
  onGroupByChange: (g: "day" | "week" | "month") => void;
  isLoading?: boolean;
  onDrillDownPeriod?: (filter: TransactionInitialFilter) => void;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: Array<{ payload: CashFlowPoint }>;
  currency: string;
}

const CustomCashFlowTooltip: React.FC<CustomTooltipProps> = ({ active, payload, currency }) => {
  if (!active || !payload || payload.length === 0) return null;
  const pt = payload[0].payload;
  return (
    <div className="rounded-xl bg-[#0F172A] text-white border border-slate-700/80 shadow-xl px-3.5 py-2.5 text-xs space-y-1.5 min-w-[190px]">
      <div className="font-semibold text-slate-200 border-b border-slate-700 pb-1">
        {pt.period}
      </div>
      <div className="flex justify-between gap-4">
        <span className="text-slate-300 flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-[#3B82F6]" /> Income
        </span>
        <span className="font-bold tabular-nums text-white">
          {formatCurrency(pt.income, true, currency)}
        </span>
      </div>
      <div className="flex justify-between gap-4">
        <span className="text-slate-300 flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-[#FB7185]" /> Expenses
        </span>
        <span className="font-bold tabular-nums text-white">
          {formatCurrency(pt.expenses, true, currency)}
        </span>
      </div>
      <div className="flex justify-between gap-4 pt-1 border-t border-slate-700">
        <span className="text-slate-300">Net Cash Flow</span>
        <span className={`font-bold tabular-nums ${pt.net >= 0 ? "text-[#2DD4BF]" : "text-[#FDA4AF]"}`}>
          {pt.net >= 0 ? "+" : "−"}{formatCurrency(Math.abs(pt.net), true, currency)}
        </span>
      </div>
    </div>
  );
};

export const CashFlowChart: React.FC<CashFlowChartProps> = ({
  currency,
  series,
  range,
  onRangeChange,
  groupBy,
  onGroupByChange,
  isLoading = false,
  onDrillDownPeriod,
}) => {
  const [showIncome, setShowIncome] = useState(true);
  const [showExpenses, setShowExpenses] = useState(true);
  const [showNet, setShowNet] = useState(false);

  const highlights = useMemo(() => {
    if (series.length < 2) return null;
    const highInc = series.reduce((a, b) => (b.income > a.income ? b : a), series[0]);
    const highExp = series.reduce((a, b) => (b.expenses > a.expenses ? b : a), series[0]);
    const bestNet = series.reduce((a, b) => (b.net > a.net ? b : a), series[0]);
    return { highInc, highExp, bestNet };
  }, [series]);

  const drillPeriod = (p: string) => {
    if (!onDrillDownPeriod) return;
    if (/^\d{4}-\d{2}-\d{2}$/.test(p)) {
      onDrillDownPeriod({ startDate: p, endDate: p });
    } else if (/^\d{4}-\d{2}$/.test(p)) {
      const [y, m] = p.split("-").map(Number);
      const lastDay = new Date(y, m, 0).getDate();
      onDrillDownPeriod({ startDate: `${p}-01`, endDate: `${p}-${String(lastDay).padStart(2, "0")}` });
    }
  };

  return (
    <div className="p-5 sm:p-6 rounded-2xl bg-[var(--surface)] border border-[var(--border)] flex flex-col justify-between h-full min-h-[420px]">
      <div className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">Cash Flow</h2>
            <p className="text-xs text-[var(--text-muted)]">
              Historical trend ({range.toUpperCase()} · {groupBy})
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {/* Independent Chart Range Selector */}
            <div className="inline-flex rounded-lg bg-[var(--surface-2)] p-0.5 border border-[var(--border)] text-[11px]">
              {(["3m", "6m", "12m"] as const).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => onRangeChange(r)}
                  className={`px-2 py-1 rounded-md font-semibold uppercase cursor-pointer transition-colors ${
                    range === r
                      ? "bg-[var(--surface)] text-[var(--blue-primary)] shadow-xs"
                      : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>

            {/* Granularity Selector */}
            <div className="inline-flex rounded-lg bg-[var(--surface-2)] p-0.5 border border-[var(--border)] text-[11px]">
              {(["day", "week", "month"] as const).map((g) => (
                <button
                  key={g}
                  type="button"
                  onClick={() => onGroupByChange(g)}
                  className={`px-2 py-1 rounded-md font-semibold capitalize cursor-pointer transition-colors ${
                    groupBy === g
                      ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Interactive Series Legend */}
        <div className="flex flex-wrap items-center gap-4 text-[11px]">
          {[
            { key: "inc", label: "Income", color: "#2563EB", active: showIncome, toggle: () => setShowIncome((v) => !v) },
            { key: "exp", label: "Expenses", color: "#F43F5E", active: showExpenses, toggle: () => setShowExpenses((v) => !v) },
            { key: "net", label: "Net Cash Flow", color: "#0D9488", active: showNet, toggle: () => setShowNet((v) => !v) },
          ].map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={item.toggle}
              className={`inline-flex items-center gap-1.5 font-medium cursor-pointer transition-opacity ${
                item.active ? "text-[var(--text-primary)] opacity-100" : "text-[var(--text-muted)] opacity-40 line-through"
              }`}
            >
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* Time-Series Area/Line Chart */}
      <div className={`flex-1 mt-4 min-h-[240px] transition-opacity duration-200 ${isLoading ? "opacity-55" : "opacity-100"}`}>
        {series.length === 0 && !isLoading ? (
          <div className="h-60 flex items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-6 text-xs text-[var(--text-muted)]">
            Your cash flow history will appear here after verified transactions are available.
          </div>
        ) : (
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={series}
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                onClick={(state) => {
                  const lbl = state?.activeLabel;
                  if (lbl) drillPeriod(String(lbl));
                }}
              >
                <defs>
                  <linearGradient id="finoraIncomeFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2563EB" stopOpacity={0.18} />
                    <stop offset="95%" stopColor="#2563EB" stopOpacity={0.01} />
                  </linearGradient>
                  <linearGradient id="finoraExpenseFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F43F5E" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#F43F5E" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" strokeOpacity={0.65} vertical={false} />
                <XAxis
                  dataKey="period"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                  dy={8}
                />
                <YAxis
                  axisLine={false}
                  tickLine={false}
                  tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                  tickFormatter={(v) => formatCompactCurrency(Number(v || 0), currency)}
                  width={62}
                />
                <Tooltip
                  cursor={{ stroke: "var(--border-strong)", strokeWidth: 1, strokeDasharray: "3 3" }}
                  content={<CustomCashFlowTooltip currency={currency} />}
                />
                {showIncome && (
                  <Area
                    type="linear"
                    dataKey="income"
                    name="Income"
                    stroke="#2563EB"
                    strokeWidth={2.25}
                    fill="url(#finoraIncomeFill)"
                    dot={{ r: 3.5, fill: "#2563EB", stroke: "#FFFFFF", strokeWidth: 1.5 }}
                    activeDot={{ r: 5.5, fill: "#2563EB", stroke: "#FFFFFF", strokeWidth: 2 }}
                  />
                )}
                {showExpenses && (
                  <Area
                    type="linear"
                    dataKey="expenses"
                    name="Expenses"
                    stroke="#F43F5E"
                    strokeWidth={2.25}
                    fill="url(#finoraExpenseFill)"
                    dot={{ r: 3.5, fill: "#F43F5E", stroke: "#FFFFFF", strokeWidth: 1.5 }}
                    activeDot={{ r: 5.5, fill: "#F43F5E", stroke: "#FFFFFF", strokeWidth: 2 }}
                  />
                )}
                {showNet && (
                  <Area
                    type="linear"
                    dataKey="net"
                    name="Net Cash Flow"
                    stroke="#0D9488"
                    strokeWidth={2}
                    fillOpacity={0}
                    dot={{ r: 3, fill: "#0D9488", stroke: "#FFFFFF", strokeWidth: 1.5 }}
                    activeDot={{ r: 5, fill: "#0D9488" }}
                  />
                )}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Clickable Highlights or Single-Period Note */}
      <div className="pt-3 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-secondary)]">
        {highlights ? (
          <>
            <button type="button" onClick={() => drillPeriod(highlights.highInc.period)} className="hover:text-[var(--blue-primary)] cursor-pointer">
              Peak income: <strong className="tabular-nums">{highlights.highInc.period}</strong> ({formatCompactCurrency(highlights.highInc.income, currency)})
            </button>
            <button type="button" onClick={() => drillPeriod(highlights.highExp.period)} className="hover:text-[var(--danger)] cursor-pointer">
              Peak spend: <strong className="tabular-nums">{highlights.highExp.period}</strong> ({formatCompactCurrency(highlights.highExp.expenses, currency)})
            </button>
            <button type="button" onClick={() => drillPeriod(highlights.bestNet.period)} className="hover:text-[var(--success)] cursor-pointer">
              Best net: <strong className="tabular-nums">{highlights.bestNet.period}</strong> ({formatCompactCurrency(highlights.bestNet.net, currency)})
            </button>
          </>
        ) : series.length === 1 ? (
          <span className="text-[var(--text-muted)]">
            Single period available ({series[0].period}). Import additional months or switch to Day view for multi-point trends.
          </span>
        ) : (
          <span className="text-[var(--text-muted)]">No multi-period cash flow history yet.</span>
        )}
      </div>
    </div>
  );
};
