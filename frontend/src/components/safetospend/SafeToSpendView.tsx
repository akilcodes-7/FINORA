"use client";

import React from "react";
import { motion } from "framer-motion";
import {
  ShieldCheck,
  Calendar,
  CreditCard,
  Clock,
  Info,
  DollarSign,
  RefreshCw,
} from "lucide-react";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency } from "@/lib/utils";
import type {
  Account,
  BudgetCategory,
  RecurringPayment,
  Transaction,
} from "@/types/finance";
import type { AnalyticsOverview, SafeToSpendData } from "@/lib/api";

interface SafeToSpendProps {
  safeToSpend?: SafeToSpendData | null;
  overview?: AnalyticsOverview | null;
  accounts?: Account[];
  budgets: BudgetCategory[];
  recurring?: RecurringPayment[];
  transactions?: Transaction[];
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onOpenAddTransaction?: () => void;
}

export const SafeToSpendView: React.FC<SafeToSpendProps> = ({
  safeToSpend = null,
  overview = null,
  accounts = [],
  budgets,
  recurring = [],
  isLoading = false,
  error = null,
  onRetry,
  onOpenAddTransaction,
}) => {
  const now = new Date();
  const currentDay = now.getDate();
  const daysInMonth = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const daysRemaining =
    safeToSpend?.days_remaining_in_month ?? Math.max(1, daysInMonth - currentDay + 1);
  const currentMonthName = now.toLocaleDateString("en-US", { month: "long" });

  const displayCurrency = safeToSpend?.currency || overview?.currency || accounts[0]?.currency || "USD";
  const formatCurrency = (v: number, showDecimals: boolean = true) =>
    baseFormatCurrency(v, showDecimals, displayCurrency);

  const dailySafe = safeToSpend?.safe_to_spend_daily ?? 0;
  const monthlySafe = safeToSpend?.safe_to_spend_monthly ?? 0;
  const liquidCash = safeToSpend?.liquid_cash_available ?? 0;
  const committedBills = safeToSpend?.committed_bills ?? 0;
  const plannedSavings = safeToSpend?.planned_savings ?? 0;
  const spentThisMonth = safeToSpend?.spent_this_month ?? 0;
  const monthIncome = overview?.total_income ?? 0;

  const hasNullableBalance =
    safeToSpend?.account_balance_known === false ||
    safeToSpend?.liquid_cash_available === null ||
    accounts.some((a) => a.balance === null || a.balance === undefined);

  const monthProgressPct = Math.round((currentDay / daysInMonth) * 100);
  const totalBudgetAllocated = budgets.reduce((acc, b) => acc + b.allocated, 0);
  const totalBudgetSpent = budgets.reduce((acc, b) => acc + b.spent, 0);
  const spendPacePct =
    totalBudgetAllocated > 0
      ? Math.round((totalBudgetSpent / totalBudgetAllocated) * 100)
      : monthIncome > 0
      ? Math.round((spentThisMonth / monthIncome) * 100)
      : 0;
  const isPaceHealthy = spendPacePct <= monthProgressPct + 5;

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div
        variants={cardVariants}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Safe to Spend
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            Backend-calculated discretionary headroom after recurring bills, goal savings, and month-to-date spend
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-[var(--blue-primary)]" />
            {daysRemaining} {daysRemaining === 1 ? "day" : "days"} remaining in{" "}
            {currentMonthName}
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
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text-primary)] font-semibold flex items-center gap-1 cursor-pointer shrink-0"
            >
              <RefreshCw className="w-3 h-3" />
              Retry
            </button>
          )}
        </div>
      )}

      {/* Hero Stat: Daily Allowance & Remaining Month Capacity */}
      <motion.div
        variants={cardVariants}
        className="grid grid-cols-1 lg:grid-cols-3 gap-6"
      >
        {/* Main Safe to Spend Banner */}
        <div className="lg:col-span-2 card p-8 flex flex-col justify-between relative overflow-hidden bg-gradient-to-br from-[var(--surface)] to-[var(--surface-2)]">
          <div>
            <div className="flex items-center justify-between mb-4">
              <span className="text-xs font-bold text-[var(--blue-primary)] uppercase tracking-wider flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4" />
                Verified Discretionary Headroom
              </span>
              <span
                className={`text-xs font-semibold px-2.5 py-1 rounded-full ${
                  isPaceHealthy
                    ? "bg-[var(--success-light)] text-[var(--success)]"
                    : "bg-[var(--warning-light)] text-[var(--warning)]"
                }`}
              >
                {isPaceHealthy ? "Pacing Optimal · On Track" : "Pacing Accelerated"}
              </span>
            </div>

            <div className="mt-2">
              <div className="text-5xl sm:text-6xl font-extrabold tracking-tight text-[var(--text-primary)] tabular-nums">
                {isLoading ? "..." : safeToSpend ? formatCurrency(dailySafe) : "—"}
                <span className="text-xl sm:text-2xl font-normal text-[var(--text-secondary)] ml-2">
                  / day
                </span>
              </div>
              <p className="text-sm text-[var(--text-secondary)] mt-3">
                {!safeToSpend ? (
                  "Safe-to-spend data is unavailable."
                ) : monthIncome === 0 ? (
                  "No monthly income recorded yet — Safe-to-Spend is $0.00/day until income is recorded in your ledger."
                ) : dailySafe === 0 ? (
                  "Monthly income is fully allocated across month-to-date spend, recurring commitments, and goal savings."
                ) : (
                  <>
                    You can safely spend up to{" "}
                    <strong>{formatCurrency(dailySafe)}/day</strong> (
                    {formatCurrency(monthlySafe)} total) over the remaining{" "}
                    {daysRemaining} {daysRemaining === 1 ? "day" : "days"} of{" "}
                    {currentMonthName}.
                  </>
                )}
              </p>
            </div>
          </div>

          <div className="mt-8 pt-6 border-t border-[var(--border)] grid grid-cols-2 sm:grid-cols-4 gap-4 text-left">
            <div>
              <div className="text-xs text-[var(--text-muted)]">Month Income</div>
              <div className="text-base font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                {isLoading ? "..." : formatCurrency(monthIncome)}
              </div>
            </div>
            <div>
              <div className="text-xs text-[var(--text-muted)]">Spent This Month</div>
              <div className="text-base font-bold text-[var(--danger)] tabular-nums mt-0.5">
                −{isLoading ? "..." : formatCurrency(spentThisMonth)}
              </div>
            </div>
            <div>
              <div className="text-xs text-[var(--text-muted)]">Committed Bills</div>
              <div className="text-base font-bold text-[var(--danger)] tabular-nums mt-0.5">
                −{isLoading ? "..." : formatCurrency(committedBills)}
              </div>
            </div>
            <div>
              <div className="text-xs text-[var(--text-muted)]">Goal Savings</div>
              <div className="text-base font-bold text-[var(--blue-primary)] tabular-nums mt-0.5">
                −{isLoading ? "..." : formatCurrency(plannedSavings)}
              </div>
            </div>
          </div>
        </div>

        {/* Pacing & Liquid Reserves Card */}
        <div className="card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-semibold text-[var(--text-secondary)] uppercase tracking-wider">
                Period &amp; Assumptions
              </span>
              <Calendar className="w-4 h-4 text-[var(--blue-primary)]" />
            </div>

            <div className="space-y-4 my-4">
              <div>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="text-[var(--text-secondary)]">
                    Month Elapsed ({currentDay} of {daysInMonth} days)
                  </span>
                  <span className="font-semibold text-[var(--text-primary)]">
                    {monthProgressPct}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden">
                  <div
                    className="h-full bg-[var(--text-muted)] rounded-full"
                    style={{ width: `${monthProgressPct}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="text-[var(--text-secondary)]">
                    Liquid Reserves
                  </span>
                  <span className="font-semibold text-[var(--text-primary)] tabular-nums">
                    {accounts.length === 0
                      ? "No accounts"
                      : hasNullableBalance
                      ? "Partial / unavailable"
                      : formatCurrency(liquidCash)}
                  </span>
                </div>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Formula: max(0, Month Income − Recurring Bills − Active Goal Monthly Plans − Spent This Month) ÷ {daysRemaining} days
                </p>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] mt-4">
              <div className="flex items-start gap-2">
                <Info className="w-4 h-4 text-[var(--blue-primary)] shrink-0 mt-0.5" />
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  Liquid account balances are shown separately and are not assumed to be disposable income.
                </p>
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-[var(--border)] mt-4">
            <button
              type="button"
              onClick={onOpenAddTransaction}
              className="w-full py-2.5 px-4 rounded-xl text-xs font-semibold text-white bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] transition-colors shadow-sm flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <DollarSign className="w-4 h-4" /> Log New Transaction
            </button>
          </div>
        </div>
      </motion.div>

      {/* Bottom Grid: Budget Allowances & Detected Recurring Commitments */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Category Allowances */}
        <motion.div variants={cardVariants} className="card p-6">
          <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-1">
            Category Budget Headroom
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mb-5">
            Remaining uncommitted spend across your configured budgets
          </p>

          {budgets.length === 0 ? (
            <div className="py-10 text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
              <p className="text-xs font-semibold text-[var(--text-primary)]">
                No budgets configured
              </p>
              <p className="text-[11px] text-[var(--text-muted)] mt-1">
                Create category budgets in the Budgets tab to track category-level daily headroom.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {budgets.map((b) => {
                const rem =
                  b.remainingAmount !== undefined
                    ? Math.max(0, b.remainingAmount)
                    : Math.max(0, b.allocated - b.spent);
                const daily = Math.round((rem / Math.max(1, daysRemaining)) * 100) / 100;
                const pct =
                  b.utilizationPercentage !== undefined
                    ? Math.min(100, Math.round(b.utilizationPercentage))
                    : Math.min(
                        100,
                        Math.round((b.spent / Math.max(0.01, b.allocated)) * 100)
                      );
                const isOver = b.overBudget ?? b.spent > b.allocated;

                return (
                  <div
                    key={b.id}
                    className="p-3.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div>
                        <span className="text-xs font-semibold text-[var(--text-primary)]">
                          {b.category}
                        </span>
                        <span className="text-[11px] text-[var(--text-muted)] ml-2">
                          {formatCurrency(b.spent)} spent of{" "}
                          {formatCurrency(b.allocated)}
                        </span>
                      </div>
                      <div className="text-right">
                        <span className="text-xs font-bold text-[var(--blue-primary)] tabular-nums">
                          {isOver ? `${formatCurrency(0)}/day` : `${formatCurrency(daily)}/day`}
                        </span>
                      </div>
                    </div>
                    <div className="h-1.5 rounded-full bg-[var(--surface)] overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          isOver
                            ? "bg-[var(--danger)]"
                            : pct > 85
                            ? "bg-[var(--warning)]"
                            : "bg-[var(--blue-primary)]"
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </motion.div>

        {/* Detected Recurring Obligations */}
        <motion.div variants={cardVariants} className="card p-6">
          <div className="flex items-center justify-between mb-1">
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Detected Recurring Commitments
            </h2>
            <span className="text-xs text-[var(--text-muted)]">
              {currentMonthName}
            </span>
          </div>
          <p className="text-xs text-[var(--text-secondary)] mb-5">
            Recurring expenses detected from your verified transaction history
          </p>

          {recurring.length === 0 ? (
            <div className="py-10 text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
              <p className="text-xs font-semibold text-[var(--text-primary)]">
                No recurring commitments detected
              </p>
              <p className="text-[11px] text-[var(--text-muted)] mt-1">
                Committed bills deduction is {formatCurrency(committedBills)} based on your current ledger.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {recurring.map((bill) => (
                <div
                  key={bill.id}
                  className="flex items-center justify-between p-3.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-[var(--surface)] border border-[var(--border)] flex items-center justify-center text-[var(--text-secondary)]">
                      <CreditCard className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-semibold text-[var(--text-primary)]">
                        {bill.merchant}
                      </div>
                      <div className="text-[10px] text-[var(--text-muted)] mt-0.5">
                        Next: {bill.nextDue} · {bill.category}
                      </div>
                    </div>
                  </div>
                  <div className="text-xs font-bold text-[var(--danger)] tabular-nums">
                    −{formatCurrency(bill.amount)}
                  </div>
                </div>
              ))}

              <div className="p-4 rounded-xl bg-[var(--blue-muted)] border border-[var(--border)] flex items-center justify-between mt-4">
                <div>
                  <div className="text-xs font-semibold text-[var(--blue-primary)]">
                    Total Committed Bills Deduction
                  </div>
                  <div className="text-[11px] text-[var(--text-secondary)]">
                    Deducted by backend Safe-to-Spend engine
                  </div>
                </div>
                <span className="text-sm font-extrabold text-[var(--blue-primary)] tabular-nums">
                  {formatCurrency(committedBills)}
                </span>
              </div>
            </div>
          )}
        </motion.div>
      </div>
    </motion.div>
  );
};
