"use client";

import React, { useEffect, useMemo, useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type {
  Account,
  BudgetCategory,
  CashFlowMonth,
  FinancialInsight,
  RecurringPayment,
  SavingsGoal,
  Transaction,
} from "@/types/finance";
import {
  finoraApi,
  type AnalyticsOverview,
  type AuthUser,
  type FinancialHealthSummary,
  type SafeToSpendData,
} from "@/lib/api";
import { containerVariants } from "@/lib/motion";
import { formatCurrency } from "@/lib/utils";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

import {
  getDashboardPeriodBounds,
  toLocalIsoDate,
  type DashboardPeriodPreset,
} from "./DashboardPeriodUtils";
import { DashboardHeader } from "./DashboardHeader";
import { FinancialSummaryHero } from "./FinancialSummaryHero";
import { FinancialActivitySummary } from "./FinancialActivitySummary";
import { CashFlowChart, type CashFlowPoint } from "./CashFlowChart";
import { SpendingBreakdownChart, type BreakdownSelection } from "./SpendingBreakdownChart";
import { SpendingCategoryDetail } from "./SpendingCategoryDetail";
import { InsightOfThePeriod, type PeriodInsightItem } from "./InsightOfThePeriod";
import { SpendingRhythm } from "./SpendingRhythm";
import { DashboardFirstScroll } from "./DashboardFirstScroll";
import { RecentActivityFeed } from "./RecentActivityFeed";
import { NeedsAttentionPanel } from "./NeedsAttentionPanel";
import { DashboardSecondScroll } from "./DashboardSecondScroll";

interface OverviewViewProps {
  user?: AuthUser | null;
  accounts?: Account[];
  overview?: AnalyticsOverview | null;
  financialHealth?: FinancialHealthSummary | null;
  safeToSpend?: SafeToSpendData | null;
  cashFlow: CashFlowMonth[];
  transactions: Transaction[];
  budgets?: BudgetCategory[];
  goals?: SavingsGoal[];
  insights?: FinancialInsight[];
  recurring?: RecurringPayment[];
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onOpenActivityModal?: () => void;
  onOpenSimulatorModal?: () => void;
  onOpenAriaChat: () => void;
  onOpenAddTransaction?: () => void;
  onNavigateTab?: (tab: string) => void;
  onDrillDownTransactions?: (filter: TransactionInitialFilter) => void;
}

function getChartRangeDates(range: "3m" | "6m" | "12m"): { startDate: string; endDate: string } {
  const now = new Date();
  const monthsBack = range === "3m" ? 2 : range === "6m" ? 5 : 11;
  const start = new Date(now.getFullYear(), now.getMonth() - monthsBack, 1);
  return { startDate: toLocalIsoDate(start), endDate: toLocalIsoDate(now) };
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  accounts = [],
  safeToSpend = null,
  transactions,
  budgets = [],
  goals = [],
  insights = [],
  onOpenAriaChat,
  onOpenAddTransaction,
  onNavigateTab,
  onDrillDownTransactions,
}) => {
  // Top summary period (defaults to This Month)
  const [preset, setPreset] = useState<DashboardPeriodPreset>("this_month");
  const [customStart, setCustomStart] = useState<string>(() =>
    toLocalIsoDate(new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  );
  const [customEnd, setCustomEnd] = useState<string>(() => toLocalIsoDate(new Date()));

  // Independent Cash Flow chart range (defaults to 6M) & granularity
  const [cfRange, setCfRange] = useState<"3m" | "6m" | "12m">("6m");
  const [groupBy, setGroupBy] = useState<"day" | "week" | "month">("month");
  const [autoFallbackAttempted, setAutoFallbackAttempted] = useState(false);

  const [selectedCurrency, setSelectedCurrency] = useState<string>("");
  const [availableCurrencies, setAvailableCurrencies] = useState<string[]>([]);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [selectedBreakdown, setSelectedBreakdown] = useState<BreakdownSelection | null>(null);

  const [loadingSummary, setLoadingSummary] = useState(true);
  const [loadingChart, setLoadingChart] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [ovIntelRes, setOvIntelRes] = useState<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [periodBreakdownRes, setPeriodBreakdownRes] = useState<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [cfChartRes, setCfChartRes] = useState<any>(null);

  const bounds = useMemo(
    () => getDashboardPeriodBounds(preset, customStart, customEnd),
    [preset, customStart, customEnd]
  );
  const cfBounds = useMemo(() => getChartRangeDates(cfRange), [cfRange]);

  // 1. Fetch Period Summary + Spending Breakdown for top period
  const loadSummaryAndBreakdown = useCallback(async () => {
    setLoadingSummary(true);
    setError(null);
    try {
      const ccyParam = selectedCurrency || undefined;
      const [ovRes, bdRes] = await Promise.all([
        finoraApi.getOverviewIntelligence({
          startDate: bounds.startDate,
          endDate: bounds.endDate,
          currency: ccyParam,
        }),
        finoraApi.getCashFlowIntelligence({
          groupBy: "month",
          startDate: bounds.startDate,
          endDate: bounds.endDate,
          currency: ccyParam,
        }),
      ]);
      const ovIntel = ovRes?.authoritative_facts?.overview_intelligence;
      const ccys: string[] = ovIntel?.currencies || bdRes?.currencies || [];
      setAvailableCurrencies((prev) => (ccys.length >= prev.length ? ccys : prev));

      if (!selectedCurrency && ccys.length > 1) {
        setSelectedCurrency(ccys[0]);
        return;
      }

      setOvIntelRes(ovRes);
      setPeriodBreakdownRes(bdRes);
      setSelectedBreakdown(null);
      setLastUpdated(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Dashboard summary.");
    } finally {
      setLoadingSummary(false);
    }
  }, [bounds.startDate, bounds.endDate, selectedCurrency]);

  // 2. Fetch Independent Cash Flow Chart series (3M / 6M / 12M)
  const loadCashFlowChart = useCallback(async () => {
    setLoadingChart(true);
    try {
      const ccyParam = selectedCurrency || undefined;
      const res = await finoraApi.getCashFlowIntelligence({
        groupBy,
        startDate: cfBounds.startDate,
        endDate: cfBounds.endDate,
        currency: ccyParam,
      });

      // If monthly view has only 1 data point on initial load, auto-switch to daily view if daily data has >1 point
      const ccyKey = selectedCurrency || res?.currencies?.[0] || "INR";
      const pts = res?.series_by_currency?.[ccyKey] || res?.series || [];
      if (groupBy === "month" && !autoFallbackAttempted && pts.length <= 1) {
        setAutoFallbackAttempted(true);
        const dailyRes = await finoraApi.getCashFlowIntelligence({
          groupBy: "day",
          startDate: cfBounds.startDate,
          endDate: cfBounds.endDate,
          currency: ccyParam,
        });
        const dailyPts = dailyRes?.series_by_currency?.[ccyKey] || dailyRes?.series || [];
        if (dailyPts.length > 1) {
          setGroupBy("day");
          setCfChartRes(dailyRes);
          return;
        }
      }
      setCfChartRes(res);
    } finally {
      setLoadingChart(false);
    }
  }, [cfBounds.startDate, cfBounds.endDate, groupBy, selectedCurrency, autoFallbackAttempted]);

  useEffect(() => {
    const t = setTimeout(() => void loadSummaryAndBreakdown(), 0);
    return () => clearTimeout(t);
  }, [loadSummaryAndBreakdown]);

  useEffect(() => {
    const t = setTimeout(() => void loadCashFlowChart(), 0);
    return () => clearTimeout(t);
  }, [loadCashFlowChart]);

  const activeCurrency = selectedCurrency || availableCurrencies[0] || accounts[0]?.currency || transactions[0]?.currency || "INR";
  const ovIntel = ovIntelRes?.authoritative_facts?.overview_intelligence;
  const forecast = ovIntelRes?.authoritative_facts?.forecast;
  const sts = ovIntelRes?.authoritative_facts?.safe_to_spend || safeToSpend;

  const curCcyStats = ovIntel?.by_currency?.[activeCurrency] || null;
  const pop = ovIntel?.period_over_period?.[activeCurrency] || null;
  const countsByStatus = ovIntel?.counts_by_status || {};
  const totalLedgerCount = ovIntel?.transaction_count || 0;
  const verifiedCount = Math.max(
    0,
    totalLedgerCount - (countsByStatus.TRANSFER || 0) - (countsByStatus.NEEDS_REVIEW || 0)
  );
  const hasData = totalLedgerCount > 0;
  const hasPreviousData = Boolean(
    pop && (pop.previous_income_total > 0 || pop.previous_net_expense_total > 0)
  );

  const cashFlowSeries: CashFlowPoint[] = useMemo(() => {
    if (!cfChartRes) return [];
    const byCcy = cfChartRes.series_by_currency?.[activeCurrency];
    return Array.isArray(byCcy) ? byCcy : cfChartRes.series || [];
  }, [cfChartRes, activeCurrency]);

  const categoryItems = useMemo(() => {
    const rows = (periodBreakdownRes?.category_contribution || []).filter(
      (c: { currency: string; net_expense: number }) =>
        c.currency === activeCurrency && Number(c.net_expense) > 0
    );
    return rows.map((c: { category: string; net_expense: number; count: number }) => ({
      name: c.category,
      amount: Number(c.net_expense),
      count: Number(c.count || 0),
    }));
  }, [periodBreakdownRes, activeCurrency]);

  const merchantItems = useMemo(() => {
    const rows = (periodBreakdownRes?.merchant_contribution || []).filter(
      (m: { currency: string; net_spend: number }) =>
        m.currency === activeCurrency && Number(m.net_spend) > 0
    );
    return rows.map((m: { merchant: string; net_spend: number; transaction_count: number }) => ({
      name: m.merchant,
      amount: Number(m.net_spend),
      count: Number(m.transaction_count || 0),
    }));
  }, [periodBreakdownRes, activeCurrency]);

  const railItems = useMemo(() => {
    const rows = (periodBreakdownRes?.payment_rail_breakdown || []).filter(
      (r: { currency: string; expense_total: number }) =>
        r.currency === activeCurrency && Number(r.expense_total) > 0
    );
    return rows.map((r: { payment_rail: string; expense_total: number; transaction_count: number }) => ({
      name: r.payment_rail,
      amount: Number(r.expense_total),
      count: Number(r.transaction_count || 0),
    }));
  }, [periodBreakdownRes, activeCurrency]);

  const singleInsight: PeriodInsightItem | null = useMemo(() => {
    if (!hasData || !curCcyStats) return null;
    if (bounds.hasEquivalentPrevious && hasPreviousData && pop && pop.net_expense_delta_pct !== null && Math.abs(pop.net_expense_delta_pct) >= 10) {
      const up = pop.net_expense_delta_pct > 0;
      return {
        title: up ? "Spending Pace Increased" : "Spending Pace Improved",
        whatHappened: `Net spending ${up ? "increased" : "decreased"} by ${Math.abs(pop.net_expense_delta_pct).toFixed(1)}% vs the previous period.`,
        whyItMatters: up ? "Higher outflow reduces monthly savings." : "Lower outflow increases monthly savings.",
        supportingStat: `${up ? "+" : "−"}${formatCurrency(Math.abs(pop.net_expense_delta), false, activeCurrency)}`,
        comparisonPeriod: "vs previous period",
        evidenceNote: `${verifiedCount} verified transactions`,
        drillDownFilter: { startDate: bounds.startDate, endDate: bounds.endDate },
      };
    }
    if (categoryItems.length > 0 && curCcyStats.net_expense_total > 0) {
      const top = categoryItems[0];
      const share = (top.amount / curCcyStats.net_expense_total) * 100;
      return {
        title: "Top Spending Driver",
        whatHappened: `${top.name} made up ${share.toFixed(1)}% of verified spending in ${bounds.label}.`,
        whyItMatters: "Largest single category impact on monthly cash flow.",
        supportingStat: formatCurrency(top.amount, false, activeCurrency),
        evidenceNote: `${top.count} transaction(s)`,
        drillDownFilter: { category: top.name, startDate: bounds.startDate, endDate: bounds.endDate },
      };
    }
    return null;
  }, [hasData, curCcyStats, bounds, hasPreviousData, pop, activeCurrency, verifiedCount, categoryItems]);

  const handleDrillDown = (filter: TransactionInitialFilter) => {
    if (onDrillDownTransactions) {
      onDrillDownTransactions({
        ...filter,
        startDate: filter.startDate || bounds.startDate,
        endDate: filter.endDate || bounds.endDate,
      });
    } else if (onNavigateTab) {
      onNavigateTab("transactions");
    }
  };

  const nav = (tab: string) => {
    if (onNavigateTab) onNavigateTab(tab);
  };

  const anomalies = useMemo(
    () => insights.filter((i) => i.type === "alert" || i.type === "warning"),
    [insights]
  );

  const periodFilteredTxs = useMemo(() => {
    return transactions.filter((t) => {
      if ((t.currency || activeCurrency) !== activeCurrency) return false;
      const d = t.date.slice(0, 10);
      return d >= bounds.startDate && d <= bounds.endDate;
    });
  }, [transactions, activeCurrency, bounds.startDate, bounds.endDate]);

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-5 sm:p-6 lg:p-7 max-w-7xl mx-auto space-y-6"
    >
      {/* 1. Header and reporting-period selector */}
      <DashboardHeader
        periodLabel={bounds.label}
        preset={preset}
        onPresetChange={setPreset}
        customStart={customStart}
        customEnd={customEnd}
        onCustomStartChange={setCustomStart}
        onCustomEndChange={setCustomEnd}
        currencies={availableCurrencies}
        activeCurrency={activeCurrency}
        onCurrencyChange={setSelectedCurrency}
        lastUpdated={lastUpdated}
        isLoading={loadingSummary || loadingChart}
        onRefresh={() => {
          void loadSummaryAndBreakdown();
          void loadCashFlowChart();
        }}
        onOpenAddTransaction={onOpenAddTransaction}
        onOpenAriaChat={onOpenAriaChat}
      />

      {error && (
        <div className="p-4 rounded-xl bg-[var(--danger-bg)] text-[var(--danger-text)] text-xs font-medium flex items-center justify-between">
          <span>{error}</span>
          <button type="button" onClick={() => void loadSummaryAndBreakdown()} className="underline font-bold cursor-pointer">
            Retry
          </button>
        </div>
      )}

      {/* 2. Income, Expenses, Net Savings, Savings Rate + Compact Activity Distribution */}
      <div className="space-y-3">
        <FinancialSummaryHero
          currency={activeCurrency}
          periodLabel={bounds.label}
          hasData={hasData}
          income={curCcyStats ? curCcyStats.income_total : null}
          expenses={curCcyStats ? curCcyStats.net_expense_total : null}
          netSavings={curCcyStats ? curCcyStats.net_cash_flow : null}
          savingsRatePct={curCcyStats ? curCcyStats.savings_rate_pct : null}
        />
        <FinancialActivitySummary
          currency={activeCurrency}
          incomeCount={countsByStatus.INCOME || 0}
          expenseCount={countsByStatus.EXPENSE || 0}
          refundCount={countsByStatus.REFUND || 0}
          transferCount={countsByStatus.TRANSFER || 0}
          netExpenseTotal={curCcyStats?.net_expense_total || 0}
        />
      </div>

      {/* 3. Cash Flow trend and Spending Breakdown side by side */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        <CashFlowChart
          currency={activeCurrency}
          series={cashFlowSeries}
          range={cfRange}
          onRangeChange={(r) => {
            setCfRange(r);
            setAutoFallbackAttempted(false);
          }}
          groupBy={groupBy}
          onGroupByChange={(g) => {
            setAutoFallbackAttempted(true);
            setGroupBy(g);
          }}
          isLoading={loadingChart}
          onDrillDownPeriod={handleDrillDown}
        />
        <SpendingBreakdownChart
          currency={activeCurrency}
          categories={categoryItems}
          merchants={merchantItems}
          paymentRails={railItems}
          selectedItem={selectedBreakdown}
          onSelectItem={setSelectedBreakdown}
          isLoading={loadingSummary}
        />
      </div>

      {/* 4. Dedicated Category/Merchant/Method Detail Panel Below Charts */}
      <AnimatePresence>
        {selectedBreakdown && (
          <SpendingCategoryDetail
            dimension={selectedBreakdown.dimension}
            selectedName={selectedBreakdown.name}
            totalAmount={selectedBreakdown.amount}
            percentage={selectedBreakdown.percentage}
            transactionCount={selectedBreakdown.count}
            currency={activeCurrency}
            transactions={periodFilteredTxs}
            onClose={() => setSelectedBreakdown(null)}
            onInspectTransactions={() => {
              if (selectedBreakdown.dimension === "category") {
                handleDrillDown({ category: selectedBreakdown.name });
              } else if (selectedBreakdown.dimension === "merchant") {
                handleDrillDown({ merchant: selectedBreakdown.name });
              } else {
                nav("transactions");
              }
            }}
          />
        )}
      </AnimatePresence>

      {/* 5. One important financial insight */}
      <InsightOfThePeriod insight={singleInsight} onDrillDown={handleDrillDown} />

      {/* 6. Your Spending Rhythm */}
      <SpendingRhythm
        currency={activeCurrency}
        transactions={transactions}
        onDrillDownDate={handleDrillDown}
      />

      {/* 7. Budget Progress & Upcoming Payments, 8. Savings Goals */}
      <DashboardFirstScroll
        currency={activeCurrency}
        unpaidRecurring={sts?.unpaid_recurring_commitments || []}
        budgets={budgets}
        goals={goals}
        onNavigateTab={nav}
      />

      {/* 9. Recent Transactions Visual Activity Feed */}
      <RecentActivityFeed
        currency={activeCurrency}
        transactions={transactions.filter((t) => !selectedCurrency || (t.currency || activeCurrency) === activeCurrency)}
        onInspectTransaction={handleDrillDown}
        onViewAllTransactions={() => nav("transactions")}
      />

      {/* 10. Needs Attention */}
      <NeedsAttentionPanel
        currency={activeCurrency}
        needsReviewCount={ovIntel?.needs_review_count || 0}
        anomalies={anomalies}
        budgets={budgets}
        onNavigateTab={nav}
      />

      {/* 11. Optional Cash-Flow Forecast */}
      <DashboardSecondScroll
        currency={activeCurrency}
        anomalies={anomalies}
        needsReviewCount={ovIntel?.needs_review_count || 0}
        budgets={budgets}
        forecast={forecast}
        onNavigateTab={nav}
      />
    </motion.div>
  );
};
