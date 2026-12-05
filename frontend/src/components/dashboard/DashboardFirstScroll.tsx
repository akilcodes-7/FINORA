"use client";

import React from "react";
import type { BudgetCategory, SavingsGoal } from "@/types/finance";
import { formatCurrency } from "@/lib/utils";

interface DashboardFirstScrollProps {
  currency: string;
  unpaidRecurring: Array<{ merchant?: string; estimated_amount: number; last_paid_date?: string | null }>;
  budgets: BudgetCategory[];
  goals: SavingsGoal[];
  onNavigateTab: (tab: string) => void;
}

export const DashboardFirstScroll: React.FC<DashboardFirstScrollProps> = ({
  currency,
  unpaidRecurring,
  budgets,
  goals,
  onNavigateTab,
}) => {
  const activeBudgets = budgets.filter((b) => !("currency" in b) || !b["currency"] || b["currency"] === currency);

  return (
    <div className="space-y-6">
      {/* 7. Budget Progress & Upcoming Payments */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Budget Progress */}
        <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Budget Progress</h2>
            <button type="button" onClick={() => onNavigateTab("budgets")} className="text-xs font-semibold text-[var(--blue-primary)] hover:underline cursor-pointer">
              Manage →
            </button>
          </div>

          {activeBudgets.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)] py-2">
              No active {currency} budgets configured.
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              {activeBudgets.slice(0, 4).map((b) => {
                const pct = b.allocated > 0 ? Math.min(100, Math.round((b.spent / b.allocated) * 100)) : 0;
                const over = b.spent > b.allocated;
                const remaining = b.allocated - b.spent;
                return (
                  <div key={b.id} className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--text-primary)] truncate">
                        {b.category}
                        {over && <span className="ml-2 text-[10px] font-semibold text-[var(--danger)]">Over limit</span>}
                        {!over && b.warning && <span className="ml-2 text-[10px] font-semibold text-[var(--warning)]">Approaching</span>}
                      </span>
                      <span className="tabular-nums font-medium text-[var(--text-secondary)] shrink-0">
                        <strong className="text-[var(--text-primary)]">{formatCurrency(b.spent, false, currency)}</strong> / {formatCurrency(b.allocated, false, currency)}
                        {" · "}
                        <span className={remaining < 0 ? "text-[var(--danger)]" : "text-[var(--text-muted)]"}>
                          {remaining >= 0 ? `${formatCurrency(remaining, false, currency)} left` : `${formatCurrency(Math.abs(remaining), false, currency)} over`}
                        </span>
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-[var(--surface-2)] overflow-hidden">
                      <div className={`h-full rounded-full ${over ? "bg-[var(--danger)]" : b.warning ? "bg-[var(--warning)]" : "bg-[var(--blue-primary)]"}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* Upcoming Payments (Strictly unpaid future commitments) */}
        <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Upcoming Payments</h2>
            <button type="button" onClick={() => onNavigateTab("insights")} className="text-xs font-semibold text-[var(--blue-primary)] hover:underline cursor-pointer">
              View All →
            </button>
          </div>

          {unpaidRecurring.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)] py-2">
              No unpaid recurring commitments expected for the remainder of this month.
            </p>
          ) : (
            <div className="divide-y divide-[var(--border)] text-xs">
              {unpaidRecurring.slice(0, 5).map((u, idx) => (
                <div key={`${u.merchant}-${idx}`} className="py-2.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-semibold text-[var(--text-primary)] truncate">{u.merchant || "Recurring Commitment"}</div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      {u.last_paid_date ? `Last paid ${u.last_paid_date}` : "Expected this month"}
                    </div>
                  </div>
                  <span className="font-semibold tabular-nums text-[var(--text-primary)] shrink-0">
                    {formatCurrency(u.estimated_amount, true, currency)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* 8. Savings Goals */}
      <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Savings Goals</h2>
          <button type="button" onClick={() => onNavigateTab("goals")} className="text-xs font-semibold text-[var(--blue-primary)] hover:underline cursor-pointer">
            {goals.length === 0 ? "Create Goal →" : "View Goals →"}
          </button>
        </div>

        {goals.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            No savings goals yet. Create a goal to track progress toward an emergency fund or target milestone.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            {goals.slice(0, 3).map((g) => {
              const pct = g.targetAmount > 0 ? Math.min(100, Math.round((g.currentAmount / g.targetAmount) * 100)) : 0;
              return (
                <div key={g.id} className="p-3 rounded-xl bg-[var(--surface-2)] space-y-1.5">
                  <div className="flex justify-between font-semibold text-[var(--text-primary)]">
                    <span className="truncate">{g.title}</span>
                    <span className="tabular-nums">{pct}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-[var(--surface)] overflow-hidden">
                    <div className="h-full rounded-full bg-[var(--success)]" style={{ width: `${pct}%` }} />
                  </div>
                  <div className="flex justify-between text-[11px] text-[var(--text-muted)] tabular-nums">
                    <span>{formatCurrency(g.currentAmount, false, currency)}</span>
                    <span>Target {formatCurrency(g.targetAmount, false, currency)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};
