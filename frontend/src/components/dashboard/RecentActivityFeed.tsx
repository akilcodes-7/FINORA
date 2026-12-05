"use client";

import React, { useMemo, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import type { Transaction } from "@/types/finance";
import { formatCurrency, formatDate } from "@/lib/utils";
import { StatusBadge } from "@/components/common/StatusBadge";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

interface RecentActivityFeedProps {
  currency: string;
  transactions: Transaction[];
  onInspectTransaction: (filter: TransactionInitialFilter) => void;
  onViewAllTransactions: () => void;
}

type FeedFilter = "all" | "income" | "expense" | "refund";

function getInitials(name: string): string {
  const parts = (name || "TX").trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return (parts[0] || "TX").slice(0, 2).toUpperCase();
}

export const RecentActivityFeed: React.FC<RecentActivityFeedProps> = ({
  currency,
  transactions,
  onInspectTransaction,
  onViewAllTransactions,
}) => {
  const [filter, setFilter] = useState<FeedFilter>("all");

  const filteredTop5 = useMemo(() => {
    return transactions
      .filter((t) => {
        if (filter === "all") return true;
        if (filter === "refund") return Boolean(t.isRefund);
        if (filter === "income") return t.type === "income" && !t.isRefund && !t.isTransfer;
        return t.type === "expense" && !t.isTransfer && !t.isRefund;
      })
      .slice(0, 5);
  }, [transactions, filter]);

  const maxAmount = useMemo(
    () => Math.max(1, ...filteredTop5.map((t) => Math.abs(t.amount))),
    [filteredTop5]
  );

  // Group top 5 by date
  const grouped = useMemo(() => {
    const groups: Array<{ date: string; items: Transaction[] }> = [];
    for (const tx of filteredTop5) {
      const last = groups[groups.length - 1];
      if (last && last.date === tx.date) last.items.push(tx);
      else groups.push({ date: tx.date, items: [tx] });
    }
    return groups;
  }, [filteredTop5]);

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Recent Transactions</h2>
          <div className="inline-flex rounded-lg bg-[var(--surface-2)] p-0.5 border border-[var(--border)] text-[11px]">
            {(["all", "income", "expense", "refund"] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={`px-2 py-0.5 rounded-md font-medium capitalize cursor-pointer ${
                  filter === f ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs" : "text-[var(--text-muted)]"
                }`}
              >
                {f === "expense" ? "Expenses" : f === "refund" ? "Refunds" : f}
              </button>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={onViewAllTransactions}
          className="text-xs font-semibold text-[var(--blue-primary)] hover:underline flex items-center gap-1 cursor-pointer"
        >
          View All Transactions <ArrowUpRight className="w-3.5 h-3.5" />
        </button>
      </div>

      {filteredTop5.length === 0 ? (
        <div className="py-8 text-center text-xs text-[var(--text-muted)] bg-[var(--surface)] border border-[var(--border)] rounded-2xl">
          No matching transactions in this view.
        </div>
      ) : (
        <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl divide-y divide-[var(--border)]">
          {grouped.map((g) => (
            <div key={g.date}>
              <div className="px-4 py-1.5 bg-[var(--surface-2)]/70 text-[11px] font-semibold text-[var(--text-muted)]">
                {formatDate(g.date)}
              </div>
              <div className="divide-y divide-[var(--border)]">
                {g.items.map((tx) => {
                  const isInc = tx.type === "income";
                  const sizePct = Math.max(6, Math.round((Math.abs(tx.amount) / maxAmount) * 100));
                  return (
                    <div
                      key={tx.id}
                      onClick={() => onInspectTransaction({ merchant: tx.merchant })}
                      className="group px-4 py-3 flex items-center justify-between gap-3 hover:bg-[var(--surface-2)]/60 transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div
                          className={`w-8 h-8 rounded-lg flex items-center justify-center text-[11px] font-bold shrink-0 ${
                            tx.isTransfer
                              ? "bg-[var(--surface-2)] text-[var(--text-muted)]"
                              : isInc
                              ? "bg-[var(--success-light)] text-[var(--success-text)]"
                              : "bg-[var(--blue-light)] text-[var(--blue-primary)]"
                          }`}
                        >
                          {getInitials(tx.merchant || tx.category)}
                        </div>
                        <div className="min-w-0 space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-semibold text-[var(--text-primary)] truncate">
                              {tx.merchant || "—"}
                            </span>
                            <StatusBadge
                              variant={tx.isTransfer ? "info" : tx.isRefund ? "success" : tx.classificationStatus === "NEEDS_REVIEW" ? "warning" : "neutral"}
                              status={tx.classificationStatus || tx.type}
                            />
                          </div>
                          <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                            <span>{tx.category}</span>
                            <div className="w-16 h-1 rounded-full bg-[var(--surface-2)] overflow-hidden hidden sm:block">
                              <div className={`h-full rounded-full ${isInc ? "bg-[var(--success)]" : "bg-[var(--blue-primary)]"}`} style={{ width: `${sizePct}%` }} />
                            </div>
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-3 shrink-0">
                        <div className="text-right tabular-nums">
                          <div className={`text-xs font-bold ${isInc ? "text-[var(--success)]" : "text-[var(--text-primary)]"}`}>
                            {isInc ? "+" : "−"}{formatCurrency(Math.abs(tx.amount), true, tx.currency || currency)}
                          </div>
                          <div className="text-[10px] text-[var(--text-muted)]">{tx.currency || currency}</div>
                        </div>
                        <span className="text-[11px] font-semibold text-[var(--blue-primary)] opacity-0 group-hover:opacity-100 transition-opacity">
                          Inspect →
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
};
