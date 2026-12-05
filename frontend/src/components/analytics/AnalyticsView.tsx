"use client";

import React, { useState, useEffect, useMemo, useCallback } from "react";
import { motion } from "framer-motion";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { CashFlowMonth, CategorySpendStat, Transaction } from "@/types/finance";
import {
  finoraApi,
  AnalyticsOverview,
  CategorySpendingItem,
} from "@/lib/api";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency, formatCompactCurrency } from "@/lib/utils";
import {
  TrendingUp,
  ArrowUpRight,
  ArrowDownLeft,
  Layers,
  RefreshCw,
} from "lucide-react";

interface AnalyticsViewProps {
  cashFlow?: CashFlowMonth[];
  categoryStats?: CategorySpendStat[];
  transactions?: Transaction[];
}

type PeriodPreset = "month" | "6m" | "12m" | "custom";

function formatIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function computeDateRanges(
  preset: PeriodPreset,
  customStart: string,
  customEnd: string
): {
  startDate: string;
  endDate: string;
  prevStartDate: string;
  prevEndDate: string;
  groupBy: "day" | "month";
} {
  const today = new Date();
  let start: Date;
  let end: Date = new Date(today.getFullYear(), today.getMonth(), today.getDate());

  if (preset === "month") {
    start = new Date(today.getFullYear(), today.getMonth(), 1);
  } else if (preset === "6m") {
    start = new Date(today.getFullYear(), today.getMonth() - 5, 1);
  } else if (preset === "12m") {
    start = new Date(today.getFullYear(), today.getMonth() - 11, 1);
  } else {
    const parsedStart = customStart ? new Date(`${customStart}T00:00:00`) : new Date(today.getFullYear(), today.getMonth(), 1);
    const parsedEnd = customEnd ? new Date(`${customEnd}T00:00:00`) : end;
    start = Number.isNaN(parsedStart.getTime()) ? new Date(today.getFullYear(), today.getMonth(), 1) : parsedStart;
    end = Number.isNaN(parsedEnd.getTime()) ? end : parsedEnd;
    if (end < start) {
      end = start;
    }
  }

  const spanMs = Math.max(1, end.getTime() - start.getTime());
  const spanDays = Math.round(spanMs / 86_400_000) + 1;
  const prevEnd = new Date(start.getTime() - 86_400_000);
  const prevStart = new Date(prevEnd.getTime() - (spanDays - 1) * 86_400_000);

  return {
    startDate: formatIsoDate(start),
    endDate: formatIsoDate(end),
    prevStartDate: formatIsoDate(prevStart),
    prevEndDate: formatIsoDate(prevEnd),
    groupBy: spanDays <= 45 ? "day" : "month",
  };
}

export const AnalyticsView: React.FC<AnalyticsViewProps> = () => {
  const todayStr = formatIsoDate(new Date());
  const firstOfMonthStr = formatIsoDate(
    new Date(new Date().getFullYear(), new Date().getMonth(), 1)
  );

  const [period, setPeriod] = useState<PeriodPreset>("6m");
  const [customStart, setCustomStart] = useState<string>(firstOfMonthStr);
  const [customEnd, setCustomEnd] = useState<string>(todayStr);
  const [metricView, setMetricView] = useState<"net" | "split">("split");

  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [prevOverview, setPrevOverview] = useState<AnalyticsOverview | null>(null);
  const [cfData, setCfData] = useState<CashFlowMonth[]>([]);
  const [categories, setCategories] = useState<CategorySpendingItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const displayCurrency = overview?.currency || "INR";
  const formatCurrency = (val: number, showDecimals: boolean = true) =>
    baseFormatCurrency(val, showDecimals, displayCurrency);

  const range = useMemo(
    () => computeDateRanges(period, customStart, customEnd),
    [period, customStart, customEnd]
  );

  const loadAnalytics = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [curOv, prevOv, cf, cats] = await Promise.all([
        finoraApi.getOverview(range.startDate, range.endDate),
        finoraApi.getOverview(range.prevStartDate, range.prevEndDate),
        finoraApi.getCashFlowRange(range.startDate, range.endDate, range.groupBy),
        finoraApi.getSpendingByCategory(range.startDate, range.endDate),
      ]);
      setOverview(curOv);
      setPrevOverview(prevOv);
      setCfData(cf);
      setCategories(cats);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load analytics data."
      );
      setOverview(null);
      setPrevOverview(null);
      setCfData([]);
      setCategories([]);
    } finally {
      setIsLoading(false);
    }
  }, [range]);

  useEffect(() => {
    let cancelled = false;
    async function fetchRange() {
      try {
        const [curOv, prevOv, cf, cats] = await Promise.all([
          finoraApi.getOverview(range.startDate, range.endDate),
          finoraApi.getOverview(range.prevStartDate, range.prevEndDate),
          finoraApi.getCashFlowRange(range.startDate, range.endDate, range.groupBy),
          finoraApi.getSpendingByCategory(range.startDate, range.endDate),
        ]);
        if (cancelled) return;
        setOverview(curOv);
        setPrevOverview(prevOv);
        setCfData(cf);
        setCategories(cats);
        setError(null);
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof Error ? err.message : "Failed to load analytics data."
        );
        setOverview(null);
        setPrevOverview(null);
        setCfData([]);
        setCategories([]);
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }
    void fetchRange();
    return () => {
      cancelled = true;
    };
  }, [range]);

  const totalIncome = overview?.total_income ?? 0;
  const totalExpenses = overview?.total_expenses ?? 0;
  const netSavings = overview?.net_savings ?? 0;
  const savingsRate = overview?.savings_rate ?? null;
  const transactionCount = overview?.transaction_count ?? 0;

  const incomeDelta =
    overview && prevOverview && overview.total_income !== null && prevOverview.total_income !== null
      ? (Math.round(overview.total_income * 100) -
          Math.round(prevOverview.total_income * 100)) /
        100
      : null;
  const expenseDelta =
    overview && prevOverview && overview.total_expenses !== null && prevOverview.total_expenses !== null
      ? (Math.round(overview.total_expenses * 100) -
          Math.round(prevOverview.total_expenses * 100)) /
        100
      : null;
  const netDelta =
    overview && prevOverview && overview.net_savings !== null && prevOverview.net_savings !== null
      ? (Math.round(overview.net_savings * 100) -
          Math.round(prevOverview.net_savings * 100)) /
        100
      : null;

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6"
    >
      {/* Header & Period Selectors */}
      <motion.div
        variants={cardVariants}
        className="flex flex-col lg:flex-row lg:items-center justify-between gap-4"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Cash Flow &amp; Analytical Engine
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            {range.startDate} to {range.endDate} · {transactionCount}{" "}
            {transactionCount === 1 ? "transaction" : "transactions"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* View Toggle */}
          <div className="flex items-center p-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
            <button
              onClick={() => setMetricView("split")}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                metricView === "split"
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)]"
              }`}
            >
              Income vs Expenses
            </button>
            <button
              onClick={() => setMetricView("net")}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                metricView === "net"
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)]"
              }`}
            >
              Net Margin
            </button>
          </div>

          {/* Time range */}
          <div className="flex items-center p-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
            {(
              [
                { id: "month", label: "This Month" },
                { id: "6m", label: "6 Months" },
                { id: "12m", label: "12 Months" },
                { id: "custom", label: "Custom" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                onClick={() => setPeriod(opt.id)}
                className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                  period === opt.id
                    ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                    : "text-[var(--text-muted)]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </motion.div>

      {/* Custom Date Range Inputs */}
      {period === "custom" && (
        <motion.div
          variants={cardVariants}
          className="card p-4 flex flex-wrap items-end gap-4"
        >
          <div>
            <label
              htmlFor="analytics-start-date"
              className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
            >
              Start Date
            </label>
            <input
              id="analytics-start-date"
              type="date"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs text-[var(--text-primary)]"
            />
          </div>
          <div>
            <label
              htmlFor="analytics-end-date"
              className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
            >
              End Date
            </label>
            <input
              id="analytics-end-date"
              type="date"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs text-[var(--text-primary)]"
            />
          </div>
        </motion.div>
      )}

      {error && (
        <div
          role="alert"
          className="px-4 py-3 rounded-xl border text-xs font-medium flex items-center justify-between gap-3"
          style={{
            background: "var(--danger-light)",
            borderColor: "var(--danger)",
            color: "var(--danger-text)",
          }}
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => void loadAnalytics()}
            className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text-primary)] font-semibold flex items-center gap-1 cursor-pointer shrink-0"
          >
            <RefreshCw className="w-3 h-3" />
            Retry
          </button>
        </div>
      )}

      {/* Summary KPI Strip */}
      <motion.div
        variants={cardVariants}
        className="grid grid-cols-2 lg:grid-cols-4 gap-4"
      >
        {/* Metric 1: Period Income */}
        <div className="card p-5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Period Inflow
            </span>
            <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-[var(--blue-light)] text-[var(--blue-primary)]">
              <ArrowUpRight className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[var(--text-primary)] tabular-nums">
            {isLoading ? "..." : formatCurrency(totalIncome)}
          </div>
          <div className="text-xs text-[var(--text-muted)] font-medium mt-1">
            {incomeDelta !== null
              ? `${incomeDelta >= 0 ? "+" : "−"}${formatCurrency(
                  Math.abs(incomeDelta)
                )} vs prior period`
              : "Current period"}
          </div>
        </div>

        {/* Metric 2: Period Expenses */}
        <div className="card p-5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Period Outflow
            </span>
            <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-[var(--danger-light)] text-[var(--danger)]">
              <ArrowDownLeft className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[var(--text-primary)] tabular-nums">
            {isLoading ? "..." : formatCurrency(totalExpenses)}
          </div>
          <div className="text-xs text-[var(--text-muted)] font-medium mt-1">
            {expenseDelta !== null
              ? `${expenseDelta >= 0 ? "+" : "−"}${formatCurrency(
                  Math.abs(expenseDelta)
                )} vs prior period`
              : "Current period"}
          </div>
        </div>

        {/* Metric 3: Net Retained */}
        <div className="card p-5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Net Retained Margin
            </span>
            <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-[var(--success-light)] text-[var(--success)]">
              <TrendingUp className="w-4 h-4" />
            </div>
          </div>
          <div
            className={`text-2xl font-bold tabular-nums ${
              netSavings >= 0 ? "text-[var(--success)]" : "text-[var(--danger)]"
            }`}
          >
            {isLoading
              ? "..."
              : `${netSavings >= 0 ? "+" : "−"}${formatCurrency(
                  Math.abs(netSavings)
                )}`}
          </div>
          <div className="text-xs text-[var(--text-muted)] font-medium mt-1">
            {netDelta !== null
              ? `${netDelta >= 0 ? "+" : "−"}${formatCurrency(
                  Math.abs(netDelta)
                )} vs prior period`
              : "Net savings"}
          </div>
        </div>

        {/* Metric 4: Savings Rate */}
        <div className="card p-5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              Savings Rate
            </span>
            <div className="w-7 h-7 rounded-lg flex items-center justify-center bg-[var(--blue-light)] text-[var(--blue-primary)]">
              <Layers className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[var(--blue-primary)] tabular-nums">
            {isLoading
              ? "..."
              : savingsRate !== null
              ? `${savingsRate.toFixed(1)}%`
              : "—"}
          </div>
          <div className="text-xs text-[var(--text-muted)] font-medium mt-1">
            {transactionCount} verified{" "}
            {transactionCount === 1 ? "entry" : "entries"}
          </div>
        </div>
      </motion.div>

      {/* Main Chart Section */}
      <motion.div variants={cardVariants} className="card p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
          <div>
            <h2 className="text-base font-bold text-[var(--text-primary)]">
              {metricView === "split"
                ? "Income & Expenditure Trajectory"
                : "Net Retained Cash Margin"}
            </h2>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5">
              Verified {range.groupBy === "day" ? "daily" : "monthly"} ledger
              aggregations
            </p>
          </div>

          <div className="flex items-center gap-4 text-xs">
            {metricView === "split" ? (
              <>
                <span className="flex items-center gap-1.5 font-medium text-[var(--text-secondary)]">
                  <span className="w-2.5 h-2.5 rounded-full inline-block bg-[var(--blue-primary)]" />{" "}
                  Income
                </span>
                <span className="flex items-center gap-1.5 font-medium text-[var(--text-secondary)]">
                  <span className="w-2.5 h-2.5 rounded-full inline-block bg-[var(--danger)]" />{" "}
                  Expenses
                </span>
              </>
            ) : (
              <span className="flex items-center gap-1.5 font-medium text-[var(--text-secondary)]">
                <span className="w-2.5 h-2.5 rounded-full inline-block bg-[var(--success)]" />{" "}
                Net Savings
              </span>
            )}
          </div>
        </div>

        {cfData.length === 0 ? (
          <div className="w-full h-[280px] flex flex-col items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
            <p className="text-sm font-semibold text-[var(--text-primary)]">
              {isLoading
                ? "Loading cash flow trends..."
                : "No cash flow data for this period"}
            </p>
            <p className="text-xs text-[var(--text-muted)] mt-1 max-w-md">
              Adjust the date range or record transactions to see income and expense trends.
            </p>
          </div>
        ) : (
          <div className="w-full h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              {metricView === "split" ? (
                <AreaChart
                  data={cfData}
                  margin={{ top: 5, right: 10, left: -20, bottom: 0 }}
                >
                  <defs>
                    <linearGradient id="anaIncome" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="5%"
                        stopColor="var(--blue-primary)"
                        stopOpacity={0.2}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--blue-primary)"
                        stopOpacity={0}
                      />
                    </linearGradient>
                    <linearGradient id="anaExpense" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="5%"
                        stopColor="var(--danger)"
                        stopOpacity={0.15}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--danger)"
                        stopOpacity={0}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="var(--border)"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => formatCompactCurrency(Number(v), displayCurrency)}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      borderColor: "var(--border)",
                      borderRadius: 12,
                      boxShadow: "var(--shadow-md)",
                      fontSize: 12,
                      color: "var(--text-primary)",
                    }}
                    formatter={(val, name) => [
                      formatCurrency(Number(val)),
                      name === "income" ? "Income" : "Expenses",
                    ]}
                  />
                  <Area
                    type="monotone"
                    dataKey="income"
                    stroke="var(--blue-primary)"
                    strokeWidth={2.5}
                    fill="url(#anaIncome)"
                    dot={false}
                  />
                  <Area
                    type="monotone"
                    dataKey="expenses"
                    stroke="var(--danger)"
                    strokeWidth={2}
                    fill="url(#anaExpense)"
                    dot={false}
                  />
                </AreaChart>
              ) : (
                <BarChart
                  data={cfData}
                  margin={{ top: 5, right: 10, left: -20, bottom: 0 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="var(--border)"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => formatCompactCurrency(Number(v), displayCurrency)}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      borderColor: "var(--border)",
                      borderRadius: 12,
                      boxShadow: "var(--shadow-md)",
                      fontSize: 12,
                      color: "var(--text-primary)",
                    }}
                    formatter={(val) => [
                      formatCurrency(Number(val)),
                      "Net Saved",
                    ]}
                  />
                  <Bar
                    dataKey="netSavings"
                    fill="var(--success)"
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        )}
      </motion.div>

      {/* Bottom Grid: Category Breakdown + Period Comparison Table */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Category Breakdown Bar Chart */}
        <motion.div variants={cardVariants} className="card p-6">
          <h2 className="text-sm font-bold text-[var(--text-primary)] mb-1">
            Category Spending Distribution
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mb-5">
            Backend-verified expense totals and shares for the selected range
          </p>

          {categories.length === 0 ? (
            <div className="w-full h-[180px] flex flex-col items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
              <p className="text-xs font-semibold text-[var(--text-primary)]">
                {isLoading
                  ? "Loading category breakdown..."
                  : "No expense categories in this period"}
              </p>
            </div>
          ) : (
            <div className="w-full h-[180px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={categories}
                  layout="vertical"
                  margin={{ top: 0, right: 20, left: 30, bottom: 0 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="var(--border)"
                    horizontal={false}
                  />
                  <XAxis
                    type="number"
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(v) => formatCompactCurrency(Number(v), displayCurrency)}
                  />
                  <YAxis
                    type="category"
                    dataKey="category"
                    tick={{ fontSize: 11, fill: "var(--text-primary)" }}
                    axisLine={false}
                    tickLine={false}
                    width={110}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--surface)",
                      borderColor: "var(--border)",
                      borderRadius: 12,
                      fontSize: 12,
                    }}
                    formatter={(val, _name, item) => {
                      const row = item?.payload as CategorySpendingItem | undefined;
                      const extra = row
                        ? ` (${row.percentage.toFixed(1)}% · ${row.transaction_count} tx)`
                        : "";
                      return [`${formatCurrency(Number(val))}${extra}`, "Spent"];
                    }}
                  />
                  <Bar
                    dataKey="total_amount"
                    fill="var(--blue-primary)"
                    radius={[0, 6, 6, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </motion.div>

        {/* Chronological Ledger Pacing Table */}
        <motion.div variants={cardVariants} className="card p-6 overflow-hidden">
          <h2 className="text-sm font-bold text-[var(--text-primary)] mb-1">
            Chronological Ledger Pacing
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mb-4">
            Audited {range.groupBy === "day" ? "daily" : "monthly"} totals with
            net savings efficiency
          </p>

          {cfData.length === 0 ? (
            <div className="w-full h-[180px] flex flex-col items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
              <p className="text-xs font-semibold text-[var(--text-primary)]">
                {isLoading
                  ? "Loading ledger pacing..."
                  : "No chronological entries for this period"}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--text-muted)] text-left">
                    <th className="py-2.5 font-semibold">Period</th>
                    <th className="py-2.5 font-semibold">Inflow</th>
                    <th className="py-2.5 font-semibold">Outflow</th>
                    <th className="py-2.5 font-semibold">Net Retained</th>
                    <th className="py-2.5 font-semibold text-right">Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {cfData.slice(-6).map((m) => {
                    const rate =
                      m.income > 0
                        ? `${((m.netSavings / m.income) * 100).toFixed(1)}%`
                        : "—";
                    return (
                      <tr
                        key={m.month}
                        className="hover:bg-[var(--surface-2)] transition-colors"
                      >
                        <td className="py-2.5 font-semibold text-[var(--text-primary)]">
                          {m.month}
                        </td>
                        <td className="py-2.5 text-[var(--text-primary)] tabular-nums">
                          {formatCurrency(m.income)}
                        </td>
                        <td className="py-2.5 text-[var(--text-primary)] tabular-nums">
                          {formatCurrency(m.expenses)}
                        </td>
                        <td
                          className={`py-2.5 font-semibold tabular-nums ${
                            m.netSavings >= 0
                              ? "text-[var(--success)]"
                              : "text-[var(--danger)]"
                          }`}
                        >
                          {m.netSavings >= 0 ? "+" : "−"}
                          {formatCurrency(Math.abs(m.netSavings))}
                        </td>
                        <td className="py-2.5 font-bold text-[var(--blue-primary)] text-right tabular-nums">
                          {rate}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </motion.div>
      </div>
    </motion.div>
  );
};
