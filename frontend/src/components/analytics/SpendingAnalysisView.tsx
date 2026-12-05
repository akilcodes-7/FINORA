"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { Layers, ArrowUpRight, TrendingUp } from "lucide-react";
import { finoraApi } from "@/lib/api";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency } from "@/lib/utils";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

interface SpendingAnalysisViewProps {
  defaultCurrency?: string;
  onDrillDownTransactions?: (filter: TransactionInitialFilter) => void;
}

export const SpendingAnalysisView: React.FC<SpendingAnalysisViewProps> = ({
  defaultCurrency = "INR",
  onDrillDownTransactions,
}) => {
  const [currency, setCurrency] = useState<string>("");
  const [currencies, setCurrencies] = useState<string[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [summary, setSummary] = useState<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [cfIntel, setCfIntel] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const today = new Date();
        const start = new Date(today.getFullYear(), today.getMonth() - 5, 1).toISOString().split("T")[0];
        const end = today.toISOString().split("T")[0];
        const [sumRes, cfRes] = await Promise.all([
          finoraApi.getTransactionsSummary({ currency: currency || undefined, startDate: start, endDate: end }),
          finoraApi.getCashFlowIntelligence({ groupBy: "month", currency: currency || undefined, startDate: start, endDate: end }),
        ]);
        if (cancelled) return;
        const ccys: string[] = sumRes.currencies || [];
        setCurrencies((prev) => (ccys.length > prev.length ? ccys : prev.length ? prev : ccys));
        if (!currency && ccys.length > 1) {
          setCurrency(ccys[0]);
          return;
        }
        setSummary(sumRes);
        setCfIntel(cfRes);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load spending analysis.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [currency]);

  const activeCcy = currency || currencies[0] || defaultCurrency;
  const catRows = (summary?.category_breakdown || []).filter((c: { currency: string }) => c.currency === activeCcy);
  const trends = cfIntel?.historical_spending_trends?.[activeCcy] || [];
  const topMerchants = (cfIntel?.merchant_contribution || []).filter((m: { currency: string }) => m.currency === activeCcy);

  return (
    <motion.div variants={containerVariants} initial="hidden" animate="visible" className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      <motion.div variants={cardVariants} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">Spending Analysis (6 Months)</h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            Category breakdowns, monthly spending comparisons, and merchant concentration ({activeCcy})
          </p>
        </div>
        {currencies.length > 1 && (
          <select value={activeCcy} onChange={(e) => setCurrency(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs font-semibold">
            {currencies.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        )}
      </motion.div>

      {error ? (
        <div className="p-4 rounded-xl bg-[var(--danger-bg)] text-[var(--danger-text)] text-xs">{error}</div>
      ) : loading ? (
        <div className="p-12 text-center text-xs text-[var(--text-muted)]">Loading spending analysis...</div>
      ) : (
        <>
          <motion.div variants={cardVariants} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card p-5 space-y-4">
              <div className="flex items-center gap-2 text-sm font-bold text-[var(--text-primary)]">
                <TrendingUp className="w-4 h-4 text-[var(--blue-primary)]" /> Monthly Net Spending Trend
              </div>
              {trends.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-[var(--text-muted)]">No monthly expense history available.</div>
              ) : (
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: unknown) => formatCurrency(Number(v || 0), true, activeCcy)} />
                      <Bar dataKey="net_expenses" name="Net Expenses" fill="var(--blue-primary)" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="card p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-bold text-[var(--text-primary)]">
                <Layers className="w-4 h-4 text-[var(--blue-primary)]" /> Category Breakdown (Click to Drill Down)
              </div>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {catRows.length === 0 ? (
                  <div className="text-xs text-[var(--text-muted)]">No verified category expenses in this window.</div>
                ) : catRows.map((c: { category: string; count: number; gross_expense: number; refund_total: number; net_expense: number }) => (
                  <button
                    key={c.category}
                    type="button"
                    onClick={() => onDrillDownTransactions?.({ category: c.category })}
                    className="w-full flex items-center justify-between p-2.5 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-xs cursor-pointer"
                  >
                    <div className="text-left">
                      <div className="font-semibold text-[var(--text-primary)]">{c.category}</div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        {c.count} tx {c.refund_total > 0 ? `· Refunds: ${formatCurrency(c.refund_total, false, activeCcy)}` : ""}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 font-bold tabular-nums">
                      <span>{formatCurrency(c.net_expense, true, activeCcy)}</span>
                      <ArrowUpRight className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </motion.div>

          <motion.div variants={cardVariants} className="card p-5 space-y-3">
            <div className="text-sm font-bold text-[var(--text-primary)]">Top Merchants ({activeCcy})</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {topMerchants.slice(0, 9).map((m: { merchant: string; transaction_count: number; net_spend: number; primary_category: string }) => (
                <button
                  key={m.merchant}
                  type="button"
                  onClick={() => onDrillDownTransactions?.({ merchant: m.merchant })}
                  className="p-3 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-left cursor-pointer flex items-center justify-between"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-[var(--text-primary)] truncate">{m.merchant}</div>
                    <div className="text-[11px] text-[var(--text-muted)]">{m.primary_category} · {m.transaction_count} tx</div>
                  </div>
                  <div className="text-xs font-extrabold tabular-nums">{formatCurrency(m.net_spend, false, activeCcy)}</div>
                </button>
              ))}
            </div>
          </motion.div>
        </>
      )}
    </motion.div>
  );
};
