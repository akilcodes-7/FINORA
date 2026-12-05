"use client";

import React from "react";
import { ArrowRight } from "lucide-react";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

export interface PeriodInsightItem {
  title: string;
  whatHappened: string;
  whyItMatters: string;
  supportingStat: string;
  comparisonPeriod?: string;
  evidenceNote: string;
  drillDownFilter?: TransactionInitialFilter;
}

interface InsightOfThePeriodProps {
  insight: PeriodInsightItem | null;
  onDrillDown?: (filter: TransactionInitialFilter) => void;
}

export const InsightOfThePeriod: React.FC<InsightOfThePeriodProps> = ({
  insight,
  onDrillDown,
}) => {
  return (
    <section className="py-4 px-5 bg-[var(--surface)] border-y border-[var(--border)] border-l-4 border-l-[var(--blue-primary)] rounded-r-xl flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="space-y-1 min-w-0">
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="font-bold uppercase tracking-widest text-[var(--blue-primary)]">
            One Thing Worth Noticing
          </span>
          {insight && (
            <>
              <span className="text-[var(--text-muted)]">·</span>
              <span className="font-semibold text-[var(--text-secondary)]">{insight.title}</span>
              {insight.comparisonPeriod && (
                <span className="text-[var(--text-muted)]">({insight.comparisonPeriod})</span>
              )}
            </>
          )}
        </div>

        {insight ? (
          <>
            <p className="text-sm sm:text-base font-bold text-[var(--text-primary)] tracking-tight">
              {insight.whatHappened}
            </p>
            <p className="text-xs text-[var(--text-secondary)]">
              {insight.whyItMatters} <span className="text-[var(--text-muted)]">({insight.evidenceNote})</span>
            </p>
          </>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">
            Insufficient verified transaction history in this period to surface a reliable single insight.
          </p>
        )}
      </div>

      {insight && (
        <div className="flex items-center gap-4 shrink-0">
          <div className="text-right">
            <div className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">Impact</div>
            <div className="text-lg font-bold tabular-nums text-[var(--text-primary)]">
              {insight.supportingStat}
            </div>
          </div>
          {insight.drillDownFilter && onDrillDown && (
            <button
              type="button"
              onClick={() => onDrillDown(insight.drillDownFilter!)}
              className="text-xs font-semibold text-[var(--blue-primary)] hover:underline flex items-center gap-1 cursor-pointer"
            >
              Inspect <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      )}
    </section>
  );
};
