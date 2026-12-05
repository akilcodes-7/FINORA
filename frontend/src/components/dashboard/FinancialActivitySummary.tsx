"use client";

import React from "react";
import { formatCurrency } from "@/lib/utils";

interface FinancialActivitySummaryProps {
  currency: string;
  incomeCount: number;
  expenseCount: number;
  refundCount: number;
  transferCount: number;
  netExpenseTotal: number;
}

export const FinancialActivitySummary: React.FC<FinancialActivitySummaryProps> = ({
  currency,
  incomeCount,
  expenseCount,
  refundCount,
  transferCount,
  netExpenseTotal,
}) => {
  const total = incomeCount + expenseCount + refundCount + transferCount;
  if (total === 0) return null;

  const avgExpense = expenseCount > 0 ? netExpenseTotal / expenseCount : null;
  const pct = (n: number) => `${Math.round((n / total) * 100)}%`;

  return (
    <div className="p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-[var(--text-primary)]">Activity Distribution ({total} verified entries)</span>
        {avgExpense !== null && (
          <span className="text-[var(--text-secondary)] tabular-nums">
            Avg expense: <strong className="text-[var(--text-primary)]">{formatCurrency(avgExpense, true, currency)}</strong>
          </span>
        )}
      </div>

      <div className="h-2 rounded-full overflow-hidden flex bg-[var(--surface-2)]">
        {incomeCount > 0 && <div className="bg-[#2563EB]" style={{ width: pct(incomeCount) }} title={`Income: ${incomeCount}`} />}
        {expenseCount > 0 && <div className="bg-[#F43F5E]" style={{ width: pct(expenseCount) }} title={`Expenses: ${expenseCount}`} />}
        {refundCount > 0 && <div className="bg-[#0D9488]" style={{ width: pct(refundCount) }} title={`Refunds: ${refundCount}`} />}
        {transferCount > 0 && <div className="bg-[#94A3B8]" style={{ width: pct(transferCount) }} title={`Transfers: ${transferCount}`} />}
      </div>

      <div className="flex flex-wrap gap-4 text-[11px] text-[var(--text-secondary)] tabular-nums">
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#2563EB]" /> Income: {incomeCount}</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#F43F5E]" /> Expenses: {expenseCount}</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#0D9488]" /> Refunds: {refundCount}</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#94A3B8]" /> Transfers: {transferCount}</span>
      </div>
    </div>
  );
};
