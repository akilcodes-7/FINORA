"use client";

import React, { useMemo } from "react";
import { motion } from "framer-motion";
import { ArrowUpRight, X } from "lucide-react";
import type { Transaction } from "@/types/finance";
import { formatCurrency, formatDate } from "@/lib/utils";

interface SpendingCategoryDetailProps {
  dimension: "category" | "merchant" | "payment_method";
  selectedName: string;
  totalAmount: number;
  percentage: number;
  transactionCount: number;
  currency: string;
  transactions: Transaction[];
  onClose: () => void;
  onInspectTransactions: () => void;
}

export const SpendingCategoryDetail: React.FC<SpendingCategoryDetailProps> = ({
  dimension,
  selectedName,
  totalAmount,
  percentage,
  transactionCount,
  currency,
  transactions,
  onClose,
  onInspectTransactions,
}) => {
  const matchingTxs = useMemo(() => {
    return transactions
      .filter((t) => {
        if (t.isTransfer || t.classificationStatus === "NEEDS_REVIEW") return false;
        if (t.type !== "expense" && !t.isRefund) return false;
        if ((t.currency || currency) !== currency) return false;
        if (dimension === "category") return t.category === selectedName;
        if (dimension === "merchant") return t.merchant === selectedName;
        return (t.paymentMethod || "Unspecified") === selectedName;
      })
      .sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
  }, [transactions, dimension, selectedName, currency]);

  const expenseOnly = useMemo(
    () => matchingTxs.filter((t) => t.type === "expense" && !t.isRefund),
    [matchingTxs]
  );

  const avgAmount = transactionCount > 0 ? totalAmount / transactionCount : 0;
  const highestAmount = useMemo(() => {
    if (expenseOnly.length === 0) return null;
    return Math.max(...expenseOnly.map((t) => Math.abs(t.amount)));
  }, [expenseOnly]);

  // Top sub-breakdown (merchants when in category mode; categories when in merchant/method mode)
  const secondaryBreakdown = useMemo(() => {
    const map = new Map<string, { name: string; amount: number; count: number }>();
    for (const t of expenseOnly) {
      const key = dimension === "category" ? (t.merchant || "Unknown") : (t.category || "Uncategorized");
      const cur = map.get(key) || { name: key, amount: 0, count: 0 };
      cur.amount += Math.abs(t.amount);
      cur.count += 1;
      map.set(key, cur);
    }
    return Array.from(map.values())
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 4);
  }, [expenseOnly, dimension]);

  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ duration: 0.2 }}
      className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--blue-primary)]/40 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-[var(--border)]">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--blue-primary)]">
            Selected {dimension === "category" ? "Category" : dimension === "merchant" ? "Merchant" : "Payment Method"}
          </div>
          <h3 className="text-lg font-semibold text-[var(--text-primary)] mt-0.5">{selectedName}</h3>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onInspectTransactions}
            className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white text-xs font-semibold flex items-center gap-1 cursor-pointer transition-colors"
          >
            Inspect Transactions <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Clear selection"
            className="p-1.5 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Key Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
        <div className="p-3 rounded-xl bg-[var(--surface-2)]">
          <div className="text-[11px] text-[var(--text-muted)]">Total Spent</div>
          <div className="text-sm font-bold tabular-nums mt-0.5">{formatCurrency(totalAmount, true, currency)}</div>
        </div>
        <div className="p-3 rounded-xl bg-[var(--surface-2)]">
          <div className="text-[11px] text-[var(--text-muted)]">Share of Spend</div>
          <div className="text-sm font-bold tabular-nums mt-0.5">{percentage.toFixed(1)}%</div>
        </div>
        <div className="p-3 rounded-xl bg-[var(--surface-2)]">
          <div className="text-[11px] text-[var(--text-muted)]">Transactions</div>
          <div className="text-sm font-bold tabular-nums mt-0.5">{transactionCount}</div>
        </div>
        <div className="p-3 rounded-xl bg-[var(--surface-2)]">
          <div className="text-[11px] text-[var(--text-muted)]">Average</div>
          <div className="text-sm font-bold tabular-nums mt-0.5">{formatCurrency(avgAmount, true, currency)}</div>
        </div>
        <div className="p-3 rounded-xl bg-[var(--surface-2)]">
          <div className="text-[11px] text-[var(--text-muted)]">Highest</div>
          <div className="text-sm font-bold tabular-nums mt-0.5">
            {highestAmount !== null ? formatCurrency(highestAmount, true, currency) : "—"}
          </div>
        </div>
      </div>

      {/* Secondary Breakdown + Recent Matching Transactions */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 text-xs">
        <div className="lg:col-span-5 space-y-2">
          <div className="font-semibold text-[var(--text-secondary)]">
            {dimension === "category" ? "Top Merchants in Category" : "Top Categories"}
          </div>
          {secondaryBreakdown.length === 0 ? (
            <p className="text-[var(--text-muted)]">No breakdown available in loaded window.</p>
          ) : (
            <div className="divide-y divide-[var(--border)] bg-[var(--surface-2)]/60 rounded-xl px-3">
              {secondaryBreakdown.map((item) => (
                <div key={item.name} className="py-2 flex items-center justify-between gap-2">
                  <span className="font-medium text-[var(--text-primary)] truncate">
                    {item.name} <span className="text-[var(--text-muted)]">({item.count})</span>
                  </span>
                  <span className="font-semibold tabular-nums shrink-0">{formatCurrency(item.amount, false, currency)}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-2">
          <div className="font-semibold text-[var(--text-secondary)]">Recent Matching Transactions</div>
          {matchingTxs.length === 0 ? (
            <p className="text-[var(--text-muted)]">Click &quot;Inspect Transactions&quot; to view all matching records.</p>
          ) : (
            <div className="divide-y divide-[var(--border)] bg-[var(--surface-2)]/60 rounded-xl px-3">
              {matchingTxs.slice(0, 4).map((t) => (
                <div key={t.id} className="py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-medium text-[var(--text-primary)] truncate">{t.merchant || t.description}</div>
                    <div className="text-[10px] text-[var(--text-muted)]">{formatDate(t.date)} · {t.paymentMethod || "Unspecified"}</div>
                  </div>
                  <span className="font-semibold tabular-nums shrink-0">{formatCurrency(Math.abs(t.amount), true, t.currency || currency)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </motion.section>
  );
};
