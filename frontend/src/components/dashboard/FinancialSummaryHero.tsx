"use client";

import React from "react";
import { formatCurrency } from "@/lib/utils";

interface FinancialSummaryHeroProps {
  currency: string;
  periodLabel: string;
  hasData: boolean;
  income: number | null;
  expenses: number | null;
  netSavings: number | null;
  savingsRatePct: number | null;
}

export const FinancialSummaryHero: React.FC<FinancialSummaryHeroProps> = ({
  currency,
  periodLabel,
  hasData,
  income,
  expenses,
  netSavings,
  savingsRatePct,
}) => {
  const metrics = [
    {
      label: "Income",
      value: hasData && income !== null ? formatCurrency(income, true, currency) : "—",
      valueClass: "text-[var(--blue-primary)]",
      sub: periodLabel,
    },
    {
      label: "Expenses",
      value: hasData && expenses !== null ? formatCurrency(expenses, true, currency) : "—",
      valueClass: "text-[var(--text-primary)]",
      sub: "Net of refunds",
    },
    {
      label: "Net Savings",
      value:
        hasData && netSavings !== null
          ? `${netSavings > 0 ? "+" : ""}${formatCurrency(netSavings, true, currency)}`
          : "—",
      valueClass:
        !hasData || netSavings === null
          ? "text-[var(--text-muted)]"
          : netSavings >= 0
          ? "text-[var(--success)]"
          : "text-[var(--danger)]",
      sub: `${currency} retained`,
    },
    {
      label: "Savings Rate",
      value: hasData && savingsRatePct !== null ? `${savingsRatePct.toFixed(1)}%` : "—",
      valueClass: "text-[var(--text-primary)]",
      sub: hasData && income !== null && income <= 0 ? "No income recorded" : "Of verified income",
    },
  ];

  return (
    <section className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[var(--border)] bg-[var(--surface)] border border-[var(--border)] rounded-2xl">
      {metrics.map((m) => (
        <div key={m.label} className="p-4 sm:px-5 space-y-1">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            {m.label}
          </div>
          <div className={`text-2xl sm:text-[26px] font-bold tabular-nums tracking-tight ${m.valueClass}`}>
            {m.value}
          </div>
          <div className="text-[11px] text-[var(--text-muted)]">{m.sub}</div>
        </div>
      ))}
    </section>
  );
};
