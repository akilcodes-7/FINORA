"use client";

import React, { useState, useEffect, useMemo, useCallback } from "react";
import { motion } from "framer-motion";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency, formatCompactCurrency } from "@/lib/utils";
import {
  finoraApi,
  SimulationCategoryInput,
  SimulationResponse,
} from "@/lib/api";
import type {
  BudgetCategory,
  CategorySpendStat,
  SavingsGoal,
} from "@/types/finance";
import {
  Sliders,
  TrendingUp,
  Plus,
  RefreshCw,
  Target,
  Zap,
} from "lucide-react";

interface SimulatorViewProps {
  categoryStats?: CategorySpendStat[];
  budgets?: BudgetCategory[];
  goals?: SavingsGoal[];
  currency?: string;
}

export const SimulatorView: React.FC<SimulatorViewProps> = ({
  categoryStats = [],
  budgets = [],
  goals = [],
  currency = "INR",
}) => {
  const formatCurrency = (v: number, showDecimals: boolean = true) =>
    baseFormatCurrency(v, showDecimals, currency);
  // Derive initial baseline categories strictly from user's real backend spend/budgets
  const derivedCategories = useMemo<SimulationCategoryInput[]>(() => {
    if (categoryStats.length > 0) {
      return categoryStats.slice(0, 5).map((c) => ({
        category: c.category,
        current_monthly_spending: Math.max(0, Number(c.amount || 0)),
        reduction_percentage: 20,
      }));
    }
    if (budgets.length > 0) {
      return budgets.slice(0, 5).map((b) => ({
        category: b.category,
        current_monthly_spending: Math.max(0, Number(b.spent || b.allocated || 0)),
        reduction_percentage: 20,
      }));
    }
    return [];
  }, [categoryStats, budgets]);

  const [customCategories, setCustomCategories] = useState<
    SimulationCategoryInput[]
  >([]);
  const [reductions, setReductions] = useState<Record<string, number>>({});
  const [projectionMonths, setProjectionMonths] = useState<number>(60);
  const [newCatName, setNewCatName] = useState("");
  const [newCatSpend, setNewCatSpend] = useState("500");

  const [result, setResult] = useState<SimulationResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const activeInputs = useMemo<SimulationCategoryInput[]>(() => {
    const base =
      derivedCategories.length > 0 ? derivedCategories : customCategories;
    return base.map((c) => ({
      category: c.category,
      current_monthly_spending: c.current_monthly_spending,
      reduction_percentage:
        reductions[c.category] ?? c.reduction_percentage,
    }));
  }, [derivedCategories, customCategories, reductions]);

  const runSimulation = useCallback(async () => {
    if (activeInputs.length === 0) {
      setResult(null);
      setError(null);
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const sim = await finoraApi.simulateSavings(activeInputs, projectionMonths);
      setResult(sim);
    } catch (err) {
      setResult(null);
      setError(
        err instanceof Error ? err.message : "Failed to run simulation."
      );
    } finally {
      setIsLoading(false);
    }
  }, [activeInputs, projectionMonths]);

  useEffect(() => {
    let cancelled = false;
    async function execute() {
      if (activeInputs.length === 0) {
        setResult(null);
        setError(null);
        return;
      }
      try {
        const sim = await finoraApi.simulateSavings(activeInputs, projectionMonths);
        if (cancelled) return;
        setResult(sim);
        setError(null);
      } catch (err) {
        if (cancelled) return;
        setResult(null);
        setError(
          err instanceof Error ? err.message : "Failed to run simulation."
        );
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }
    void execute();
    return () => {
      cancelled = true;
    };
  }, [activeInputs, projectionMonths]);

  const handleAddHypotheticalCategory = (e: React.FormEvent) => {
    e.preventDefault();
    const spend = parseFloat(newCatSpend);
    if (!newCatName.trim() || isNaN(spend) || spend < 0) return;
    setCustomCategories((prev) => [
      ...prev,
      {
        category: newCatName.trim(),
        current_monthly_spending: Math.round(spend * 100) / 100,
        reduction_percentage: 20,
      },
    ]);
    setNewCatName("");
    setNewCatSpend("500");
  };

  const chartData = useMemo(() => {
    if (!result) return [];
    const points = [];
    const totalMonths = result.projection_months;
    const stepMonths = totalMonths <= 12 ? 1 : 12;
    for (let m = stepMonths; m <= totalMonths; m += stepMonths) {
      const val = Math.round(result.monthly_savings * m * 100) / 100;
      points.push({
        label: totalMonths <= 12 ? `Mo ${m}` : `Yr ${Math.round(m / 12)}`,
        value: val,
      });
    }
    if (
      points.length === 0 ||
      points[points.length - 1].value !== result.projected_savings
    ) {
      points.push({
        label:
          totalMonths <= 12
            ? `Mo ${totalMonths}`
            : `Yr ${(totalMonths / 12).toFixed(1)}`,
        value: result.projected_savings,
      });
    }
    return points;
  }, [result]);

  const activeGoal = useMemo(
    () =>
      goals.find(
        (g) => (g.remainingAmount ?? g.targetAmount - g.currentAmount) > 0
      ) ?? null,
    [goals]
  );

  const goalComparison = useMemo(() => {
    if (!activeGoal || !result) return null;
    const remaining = Math.max(
      0,
      activeGoal.remainingAmount ??
        activeGoal.targetAmount - activeGoal.currentAmount
    );
    const baselineMonthly = activeGoal.monthlyContribution;
    const simulatedMonthly = baselineMonthly + result.monthly_savings;
    const baselineMonths =
      baselineMonthly > 0 ? Math.ceil(remaining / baselineMonthly) : null;
    const simulatedMonths =
      simulatedMonthly > 0 ? Math.ceil(remaining / simulatedMonthly) : null;
    return {
      title: activeGoal.title,
      remaining,
      baselineMonths,
      simulatedMonths,
    };
  }, [activeGoal, result]);

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-6xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div
        variants={cardVariants}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Scenario Simulator &amp; Savings Engine
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            Hypothetical what-if modeling powered by the backend simulator (real balances and goals remain unchanged)
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5 text-[var(--blue-primary)]" />
            Hypothetical · Read-Only
          </span>
        </div>
      </motion.div>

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
            onClick={() => void runSimulation()}
            className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text-primary)] font-semibold flex items-center gap-1 cursor-pointer shrink-0"
          >
            <RefreshCw className="w-3 h-3" />
            Retry
          </button>
        </div>
      )}

      {/* Main 2-Column Simulator Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        {/* Controls Column */}
        <motion.div
          variants={cardVariants}
          className="card p-6 space-y-6 flex flex-col justify-between"
        >
          <div className="space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
              <div className="flex items-center gap-2">
                <Sliders className="w-4 h-4 text-[var(--blue-primary)]" />
                <h2 className="font-bold text-sm text-[var(--text-primary)]">
                  Discretionary Trim Sliders
                </h2>
              </div>
              <span className="text-xs font-semibold text-[var(--blue-primary)] tabular-nums">
                {result
                  ? `+${formatCurrency(result.monthly_savings)} / month`
                  : "—"}
              </span>
            </div>

            {activeInputs.length === 0 ? (
              <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] space-y-3">
                <p className="text-xs font-semibold text-[var(--text-primary)]">
                  No spending categories recorded yet
                </p>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Record expenses or add a hypothetical monthly spending category below to run a backend savings simulation.
                </p>
                <form
                  onSubmit={handleAddHypotheticalCategory}
                  className="grid grid-cols-1 sm:grid-cols-3 gap-2"
                >
                  <input
                    id="sim-new-cat"
                    type="text"
                    required
                    placeholder="Category (e.g. Dining)"
                    value={newCatName}
                    onChange={(e) => setNewCatName(e.target.value)}
                    className="px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs text-[var(--text-primary)]"
                  />
                  <input
                    id="sim-new-spend"
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    placeholder="Monthly $"
                    value={newCatSpend}
                    onChange={(e) => setNewCatSpend(e.target.value)}
                    className="px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs text-[var(--text-primary)] tabular-nums"
                  />
                  <button
                    type="submit"
                    className="px-3 py-2 rounded-xl bg-[var(--blue-primary)] text-white text-xs font-semibold flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add
                  </button>
                </form>
              </div>
            ) : (
              <div className="space-y-4">
                {activeInputs.map((cat) => {
                  const simRow = result?.categories.find(
                    (r) => r.category === cat.category
                  );
                  return (
                    <div key={cat.category} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {cat.category}
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-[var(--blue-primary)] tabular-nums">
                            {cat.reduction_percentage}% trim
                          </span>
                          <span className="text-[11px] font-semibold text-[var(--success)] tabular-nums">
                            +
                            {simRow
                              ? formatCurrency(simRow.monthly_savings)
                              : "$0.00"}
                            /mo
                          </span>
                        </div>
                      </div>
                      <input
                        type="range"
                        aria-label={`${cat.category} reduction percentage`}
                        min={0}
                        max={100}
                        step={5}
                        value={cat.reduction_percentage}
                        onChange={(e) =>
                          setReductions((p) => ({
                            ...p,
                            [cat.category]: Number(e.target.value),
                          }))
                        }
                        className="cursor-pointer"
                      />
                      <div className="flex justify-between text-[10px] text-[var(--text-muted)]">
                        <span>
                          Baseline: {formatCurrency(cat.current_monthly_spending)}
                          /mo
                        </span>
                        <span>
                          Simulated:{" "}
                          {simRow
                            ? formatCurrency(simRow.reduced_monthly_spending)
                            : formatCurrency(cat.current_monthly_spending)}
                          /mo
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Time Horizon controls */}
            <div className="pt-4 border-t border-[var(--border)] space-y-2">
              <div className="flex items-center justify-between text-xs">
                <label
                  htmlFor="sim-horizon"
                  className="font-semibold text-[var(--text-primary)]"
                >
                  Projection Period
                </label>
                <span className="font-bold text-[var(--blue-primary)] tabular-nums">
                  {projectionMonths} months (
                  {(projectionMonths / 12).toFixed(1)} yrs)
                </span>
              </div>
              <input
                id="sim-horizon"
                type="range"
                min={6}
                max={120}
                step={6}
                value={projectionMonths}
                onChange={(e) => setProjectionMonths(Number(e.target.value))}
                className="cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-[var(--text-muted)]">
                <span>6 mos</span>
                <span>5 yrs (60 mos)</span>
                <span>10 yrs (120 mos)</span>
              </div>
            </div>
          </div>

          {/* Summary Bar */}
          <div className="pt-4 border-t border-[var(--border)] flex items-center justify-between gap-3">
            <div>
              <div className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider">
                Annualized Savings
              </div>
              <div className="text-base font-bold text-[var(--text-primary)] tabular-nums">
                {result ? `+${formatCurrency(result.annual_savings)} / year` : "—"}
              </div>
            </div>
            <span className="text-[11px] text-[var(--text-muted)]">
              Assumes linear monthly savings (0% return)
            </span>
          </div>
        </motion.div>

        {/* Projection Trajectory Column */}
        <motion.div
          variants={cardVariants}
          className="card p-6 flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-[var(--blue-primary)] uppercase tracking-wider flex items-center gap-1.5">
                <TrendingUp className="w-4 h-4" />
                Backend Savings Projection
              </span>
              <span className="text-xs text-[var(--text-muted)] font-medium">
                {projectionMonths} Months
              </span>
            </div>

            {/* Big Headline Number */}
            <div className="my-5 text-center">
              <div className="text-4xl sm:text-5xl font-extrabold text-[var(--blue-primary)] tabular-nums tracking-tight">
                {isLoading
                  ? "..."
                  : result
                  ? formatCurrency(result.projected_savings)
                  : "—"}
              </div>
              <div className="text-xs text-[var(--text-secondary)] mt-1.5 font-medium">
                Projected cumulative savings over {projectionMonths} months
              </div>
            </div>

            {/* Recharts Area Chart */}
            {chartData.length === 0 ? (
              <div className="w-full h-[200px] my-2 flex items-center justify-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] text-xs text-[var(--text-muted)]">
                {isLoading
                  ? "Running backend simulation..."
                  : "Add a category baseline to simulate savings"}
              </div>
            ) : (
              <div className="w-full h-[200px] my-2">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={chartData}
                    margin={{ top: 5, right: 10, left: -20, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="simValGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop
                          offset="5%"
                          stopColor="var(--blue-primary)"
                          stopOpacity={0.25}
                        />
                        <stop
                          offset="95%"
                          stopColor="var(--blue-primary)"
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
                      dataKey="label"
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => formatCompactCurrency(Number(v), currency)}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--surface)",
                        borderColor: "var(--border)",
                        borderRadius: 12,
                        fontSize: 11,
                        color: "var(--text-primary)",
                      }}
                      formatter={(v) => [
                        formatCurrency(Number(v)),
                        "Cumulative Saved",
                      ]}
                    />
                    <Area
                      type="monotone"
                      dataKey="value"
                      stroke="var(--blue-primary)"
                      strokeWidth={2.5}
                      fill="url(#simValGrad)"
                      dot={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Baseline vs Simulated Summary */}
            <div className="grid grid-cols-2 gap-3 p-3.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] mt-3 text-xs">
              <div>
                <span className="text-[var(--text-muted)]">Monthly Saved</span>
                <div className="font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                  {result ? formatCurrency(result.monthly_savings) : "—"}
                </div>
              </div>
              <div>
                <span className="text-[var(--text-muted)]">Annual Saved</span>
                <div className="font-bold text-[var(--success)] tabular-nums mt-0.5">
                  {result ? `+${formatCurrency(result.annual_savings)}` : "—"}
                </div>
              </div>
            </div>
          </div>

          {/* Goal Completion Impact */}
          <div className="mt-4 p-3.5 rounded-xl bg-[var(--blue-light)] border border-[var(--border)] flex items-start gap-2.5">
            <Target className="w-4 h-4 text-[var(--blue-primary)] shrink-0 mt-0.5" />
            <div className="text-xs text-[var(--text-secondary)]">
              {goalComparison ? (
                <>
                  <span className="font-bold text-[var(--blue-primary)]">
                    Goal Impact ({goalComparison.title}):{" "}
                  </span>
                  {goalComparison.baselineMonths !== null
                    ? `Baseline ~${goalComparison.baselineMonths} mos`
                    : "No baseline monthly plan"}{" "}
                  vs{" "}
                  {goalComparison.simulatedMonths !== null
                    ? `Simulated ~${goalComparison.simulatedMonths} mos`
                    : "—"}
                  {" "}({formatCurrency(goalComparison.remaining)} remaining).
                </>
              ) : (
                "No active savings goals yet. Create a goal in Savings Goals to compare completion timelines."
              )}
            </div>
          </div>
        </motion.div>
      </div>
    </motion.div>
  );
};
