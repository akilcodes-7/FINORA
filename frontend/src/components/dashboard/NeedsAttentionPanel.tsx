"use client";

import React from "react";
import type { BudgetCategory, FinancialInsight } from "@/types/finance";
import { formatCurrency } from "@/lib/utils";

interface NeedsAttentionPanelProps {
  currency: string;
  needsReviewCount: number;
  anomalies: FinancialInsight[];
  budgets: BudgetCategory[];
  onNavigateTab: (tab: string) => void;
}

export const NeedsAttentionPanel: React.FC<NeedsAttentionPanelProps> = ({
  currency,
  needsReviewCount,
  anomalies,
  budgets,
  onNavigateTab,
}) => {
  const budgetWarnings = budgets.filter(
    (b) => (!("currency" in b) || !b["currency"] || b["currency"] === currency) && (b.overBudget || b.warning)
  );
  const hasItems = needsReviewCount > 0 || anomalies.length > 0 || budgetWarnings.length > 0;

  return (
    <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">Needs Attention</h2>
        {needsReviewCount > 0 && (
          <button
            type="button"
            onClick={() => onNavigateTab("review")}
            className="text-xs font-semibold text-[var(--warning)] hover:underline cursor-pointer"
          >
            Review Queue ({needsReviewCount}) →
          </button>
        )}
      </div>

      {!hasItems ? (
        <p className="text-xs text-[var(--text-muted)]">
          Everything looks healthy. No unreviewed transactions, budget alerts, or unusual spending flagged.
        </p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          {/* 1. Transactions Requiring Review */}
          <div className="p-3.5 rounded-xl bg-[var(--surface-2)] border-l-2 border-l-[var(--warning)] flex flex-col justify-between gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--warning-text)]">
                Needs Review
              </div>
              <p className="font-medium text-[var(--text-primary)] mt-1">
                {needsReviewCount > 0
                  ? `${needsReviewCount} transaction(s) await confirmation.`
                  : "All transactions verified."}
              </p>
            </div>
            {needsReviewCount > 0 && (
              <button type="button" onClick={() => onNavigateTab("review")} className="text-left text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer">
                Inspect →
              </button>
            )}
          </div>

          {/* 2. Budget Warnings */}
          <div className="p-3.5 rounded-xl bg-[var(--surface-2)] border-l-2 border-l-[var(--danger)] flex flex-col justify-between gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Budget Warnings
              </div>
              {budgetWarnings.length > 0 ? (
                <p className="font-medium text-[var(--text-primary)] mt-1">
                  {budgetWarnings[0].category}: {formatCurrency(budgetWarnings[0].spent, false, currency)} / {formatCurrency(budgetWarnings[0].allocated, false, currency)}
                  {budgetWarnings.length > 1 ? ` (+${budgetWarnings.length - 1} more)` : ""}
                </p>
              ) : (
                <p className="text-[var(--text-muted)] mt-1">All budgets within limits.</p>
              )}
            </div>
            {budgetWarnings.length > 0 && (
              <button type="button" onClick={() => onNavigateTab("budgets")} className="text-left text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer">
                Inspect →
              </button>
            )}
          </div>

          {/* 3. Unusual Spending */}
          <div className="p-3.5 rounded-xl bg-[var(--surface-2)] border-l-2 border-l-[var(--blue-primary)] flex flex-col justify-between gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Unusual Spending
              </div>
              {anomalies.length > 0 ? (
                <p className="font-medium text-[var(--text-primary)] mt-1">
                  {anomalies[0].title}
                  {typeof anomalies[0].impactAmount === "number" ? ` · ${formatCurrency(anomalies[0].impactAmount, false, currency)}` : ""}
                </p>
              ) : (
                <p className="text-[var(--text-muted)] mt-1">No unusual spending detected.</p>
              )}
            </div>
            {anomalies.length > 0 && (
              <button type="button" onClick={() => onNavigateTab("insights")} className="text-left text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer">
                Inspect →
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
};
