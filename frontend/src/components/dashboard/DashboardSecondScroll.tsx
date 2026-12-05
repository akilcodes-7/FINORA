"use client";

import React from "react";
import type { BudgetCategory, FinancialInsight } from "@/types/finance";
import { formatCurrency } from "@/lib/utils";

interface DashboardSecondScrollProps {
  currency: string;
  anomalies: FinancialInsight[];
  needsReviewCount: number;
  budgets: BudgetCategory[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  forecast: any;
  onNavigateTab: (tab: string) => void;
}

export const DashboardSecondScroll: React.FC<DashboardSecondScrollProps> = ({
  currency,
  anomalies,
  needsReviewCount,
  budgets,
  forecast,
  onNavigateTab,
}) => {
  const budgetWarnings = budgets.filter(
    (b) => (!("currency" in b) || !b["currency"] || b["currency"] === currency) && (b.overBudget || b.warning)
  );
  const fcData = forecast?.by_currency?.[currency] || null;
  const showForecast = Boolean(fcData && fcData.historical_months_used >= 1);

  const actualMtd = fcData?.current_month_spend ?? 0;
  const projTotal = fcData?.projected_expenses ?? 0;
  const actualSharePct = projTotal > 0 ? Math.min(100, Math.round((actualMtd / projTotal) * 100)) : 0;

  const hasAttentionItems = needsReviewCount > 0 || anomalies.length > 0 || budgetWarnings.length > 0;

  return (
    <div className="space-y-6 pb-6">
      {/* 8. Compact Needs Attention */}
      <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Needs Attention</h2>
          {needsReviewCount > 0 && (
            <button
              type="button"
              onClick={() => onNavigateTab("review")}
              className="text-xs font-semibold text-[var(--warning)] hover:underline cursor-pointer"
            >
              Open Review Center ({needsReviewCount}) →
            </button>
          )}
        </div>

        {!hasAttentionItems ? (
          <p className="text-xs text-[var(--text-muted)]">
            Nothing requires your attention right now. All transactions and budgets are in good standing.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border)] text-xs">
            {needsReviewCount > 0 && (
              <div className="py-2.5 pl-3 border-l-2 border-l-[var(--warning)] flex items-center justify-between gap-2">
                <span className="text-[var(--text-primary)] font-medium">
                  {needsReviewCount} transaction(s) await review before entering verified totals.
                </span>
                <button type="button" onClick={() => onNavigateTab("review")} className="text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer shrink-0">
                  Review →
                </button>
              </div>
            )}

            {budgetWarnings.slice(0, 2).map((b) => (
              <div key={b.id} className="py-2.5 pl-3 border-l-2 border-l-[var(--warning)] flex items-center justify-between gap-2">
                <span className="text-[var(--text-primary)] font-medium">
                  {b.category} budget is {b.overBudget ? "over limit" : "approaching its limit"} ({formatCurrency(b.spent, false, currency)} of {formatCurrency(b.allocated, false, currency)}).
                </span>
                <button type="button" onClick={() => onNavigateTab("budgets")} className="text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer shrink-0">
                  Budgets →
                </button>
              </div>
            ))}

            {anomalies.slice(0, 2).map((a) => (
              <div key={a.id} className="py-2.5 pl-3 border-l-2 border-l-[var(--warning)] flex items-center justify-between gap-2">
                <span className="text-[var(--text-primary)] font-medium">
                  {a.title}: {a.description}
                </span>
                {typeof a.impactAmount === "number" && (
                  <span className="font-semibold tabular-nums shrink-0">{formatCurrency(a.impactAmount, false, currency)}</span>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 9. Optional Cash-Flow Forecast (only when sufficient history exists) */}
      {showForecast && (
        <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Cash-Flow Forecast</h2>
            <span className="text-[11px] font-medium text-[var(--text-muted)]">
              Projection · Not Guaranteed
            </span>
          </div>

          <div className="space-y-1.5">
            <div className="flex justify-between text-[11px]">
              <span className="text-[var(--text-secondary)]">
                Actual MTD: <strong className="text-[var(--text-primary)] tabular-nums">{formatCurrency(actualMtd, false, currency)}</strong>
              </span>
              <span className="text-[var(--text-secondary)]">
                Projected Month-End: <strong className="text-[var(--blue-primary)] tabular-nums">{formatCurrency(projTotal, false, currency)}</strong>
              </span>
            </div>
            <div className="h-2 rounded-full bg-[var(--surface-2)] border border-dashed border-[var(--blue-primary)]/50 overflow-hidden">
              <div className="h-full bg-[var(--blue-primary)]" style={{ width: `${actualSharePct}%` }} />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2 border-t border-[var(--border)]">
            <div>
              <div className="text-[11px] text-[var(--text-muted)]">Projected Spend</div>
              <div className="font-semibold tabular-nums mt-0.5">{formatCurrency(fcData.projected_expenses, false, currency)}</div>
            </div>
            <div>
              <div className="text-[11px] text-[var(--text-muted)]">Projected Income</div>
              <div className="font-semibold tabular-nums mt-0.5">
                {fcData.projected_income !== null ? formatCurrency(fcData.projected_income, false, currency) : "Unavailable"}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-[var(--text-muted)]">Uncertainty Range</div>
              <div className="font-semibold tabular-nums mt-0.5">
                {fcData.uncertainty_range
                  ? `${formatCurrency(fcData.uncertainty_range.low, false, currency)} – ${formatCurrency(fcData.uncertainty_range.high, false, currency)}`
                  : "—"}
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
