"use client";

import React, { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type { BudgetCategory } from "@/types/finance";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency } from "@/lib/utils";
import {
  Edit2,
  PieChart,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { StatusBadge } from "@/components/common/StatusBadge";

interface BudgetsViewProps {
  budgets: BudgetCategory[];
  currency?: string;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onCreateBudget: (input: {
    category: string;
    limitAmount: number;
    period?: "monthly" | "weekly" | "yearly";
  }) => Promise<void>;
  onUpdateBudget: (
    id: string,
    newAllocated: number,
    category: string,
    period?: "monthly" | "weekly" | "yearly"
  ) => Promise<void>;
  onDeleteBudget?: (id: string) => Promise<void>;
}

const DEFAULT_CATEGORIES = [
  "Bills & commitments",
  "Dining & food",
  "Groceries",
  "Shopping & apparel",
  "Transit & rides",
  "Subscriptions",
  "Health & fitness",
  "Other",
];

function toCents(n: number): number {
  return Math.round(n * 100);
}

export const BudgetsView: React.FC<BudgetsViewProps> = ({
  budgets,
  currency = "INR",
  isLoading = false,
  error = null,
  onRetry,
  onCreateBudget,
  onUpdateBudget,
  onDeleteBudget,
}) => {
  const formatCurrency = (v: number, showDecimals: boolean = true) =>
    baseFormatCurrency(v, showDecimals, currency);
  const [editingBudget, setEditingBudget] = useState<BudgetCategory | null>(null);
  const [editAmount, setEditAmount] = useState<string>("");
  const [editPeriod, setEditPeriod] = useState<"monthly" | "weekly" | "yearly">("monthly");

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [createCategory, setCreateCategory] = useState<string>(DEFAULT_CATEGORIES[1]);
  const [createAmount, setCreateAmount] = useState<string>("");
  const [createPeriod, setCreatePeriod] = useState<"monthly" | "weekly" | "yearly">("monthly");

  const [actionError, setActionError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const summary = useMemo(() => {
    const budgetCents = budgets.reduce((s, b) => s + toCents(b.allocated), 0);
    const spentCents = budgets.reduce((s, b) => s + toCents(b.spent), 0);
    const remainingCents = budgets.reduce(
      (s, b) =>
        s +
        Math.max(
          0,
          toCents(
            b.remainingAmount !== undefined
              ? b.remainingAmount
              : b.allocated - b.spent
          )
        ),
      0
    );
    return {
      totalBudget: budgetCents / 100,
      totalSpent: spentCents / 100,
      totalRemaining: remainingCents / 100,
    };
  }, [budgets]);

  const healthScore =
    summary.totalBudget > 0
      ? Math.max(
          0,
          Math.round(
            ((summary.totalBudget - summary.totalSpent) / summary.totalBudget) * 100
          )
        )
      : null;

  const handleOpenEdit = (b: BudgetCategory) => {
    setActionError(null);
    setEditingBudget(b);
    setEditAmount(b.allocated.toString());
    setEditPeriod(b.period ?? "monthly");
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingBudget) return;
    setActionError(null);
    const parsed = parseFloat(editAmount);
    if (isNaN(parsed) || parsed <= 0) {
      setActionError("Budget limit must be greater than $0.00.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onUpdateBudget(
        editingBudget.id,
        Math.round(parsed * 100) / 100,
        editingBudget.category,
        editPeriod
      );
      setEditingBudget(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to update budget."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError(null);
    const parsed = parseFloat(createAmount);
    if (!createCategory.trim()) {
      setActionError("Please select a category.");
      return;
    }
    if (isNaN(parsed) || parsed <= 0) {
      setActionError("Budget limit must be greater than $0.00.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onCreateBudget({
        category: createCategory.trim(),
        limitAmount: Math.round(parsed * 100) / 100,
        period: createPeriod,
      });
      setCreateAmount("");
      setIsCreateOpen(false);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to create budget."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (b: BudgetCategory) => {
    if (!onDeleteBudget) return;
    setActionError(null);
    try {
      await onDeleteBudget(b.id);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to delete budget."
      );
    }
  };

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-5xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div
        variants={cardVariants}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Budget Allocations &amp; Health
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            Real-time category burn tracking and database-persisted limits
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] flex items-center gap-1.5">
            <PieChart className="w-3.5 h-3.5 text-[var(--blue-primary)]" />
            {budgets.length} Tracked {budgets.length === 1 ? "Category" : "Categories"}
          </span>

          <button
            type="button"
            onClick={() => {
              setActionError(null);
              setIsCreateOpen(true);
            }}
            className="px-4 py-2 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-xs font-semibold text-white transition-all cursor-pointer flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Create Budget
          </button>
        </div>
      </motion.div>

      {(error || actionError) && (
        <div
          role="alert"
          className="px-4 py-3 rounded-xl border text-xs font-medium flex items-center justify-between gap-3"
          style={{
            background: "var(--danger-light)",
            borderColor: "var(--danger)",
            color: "var(--danger-text)",
          }}
        >
          <span>{actionError || error}</span>
          {onRetry && error && (
            <button
              type="button"
              onClick={onRetry}
              className="px-2.5 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text-primary)] font-semibold flex items-center gap-1 cursor-pointer shrink-0"
            >
              <RefreshCw className="w-3 h-3" />
              Retry
            </button>
          )}
        </div>
      )}

      {/* Summary KPI Strip */}
      <motion.div
        variants={cardVariants}
        className="grid grid-cols-2 md:grid-cols-4 gap-4"
      >
        {[
          {
            label: "Total Budget",
            value: isLoading ? "..." : formatCurrency(summary.totalBudget),
            sub: "Configured limits",
            color: "var(--text-primary)",
          },
          {
            label: "Total Spent",
            value: isLoading ? "..." : formatCurrency(summary.totalSpent),
            sub:
              summary.totalBudget > 0
                ? `${((summary.totalSpent / summary.totalBudget) * 100).toFixed(0)}% consumed`
                : "No budgets set",
            color: "var(--danger)",
          },
          {
            label: "Remaining Buffer",
            value: isLoading ? "..." : formatCurrency(summary.totalRemaining),
            sub: "Uncommitted balance",
            color: "var(--success)",
          },
          {
            label: "Pacing Health",
            value: isLoading ? "..." : healthScore !== null ? `${healthScore}%` : "—",
            sub:
              healthScore === null
                ? "Create a budget"
                : healthScore > 20
                ? "On Track"
                : "Approaching Limit",
            color:
              healthScore === null
                ? "var(--text-muted)"
                : healthScore > 20
                ? "var(--success)"
                : "var(--warning)",
          },
        ].map((s) => (
          <div key={s.label} className="card p-5">
            <p className="text-xs font-medium text-[var(--text-secondary)] mb-1.5">
              {s.label}
            </p>
            <p className="text-2xl font-bold tabular-nums" style={{ color: s.color }}>
              {s.value}
            </p>
            <p className="text-[11px] text-[var(--text-muted)] mt-1">{s.sub}</p>
          </div>
        ))}
      </motion.div>

      {/* Category List */}
      <motion.div variants={cardVariants} className="card p-6 space-y-6">
        <div className="flex items-center justify-between pb-2 border-b border-[var(--border)]">
          <h2 className="text-sm font-bold text-[var(--text-primary)]">
            Category Allocations
          </h2>
          <span className="text-xs text-[var(--text-muted)]">
            Persisted per account period
          </span>
        </div>

        {budgets.length === 0 ? (
          <div className="py-12 text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-4">
            <p className="text-sm font-semibold text-[var(--text-primary)]">
              {isLoading ? "Loading budgets..." : "No budgets configured yet"}
            </p>
            <p className="text-xs text-[var(--text-muted)] mt-1 max-w-md mx-auto">
              Create a category budget to track real-time spending progress against your monthly, weekly, or yearly limits.
            </p>
            {!isLoading && (
              <button
                type="button"
                onClick={() => {
                  setActionError(null);
                  setIsCreateOpen(true);
                }}
                className="mt-4 px-4 py-2 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                Create First Budget
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-6">
            {budgets.map((budget) => {
              const pct =
                budget.utilizationPercentage !== undefined
                  ? Math.min(100, Math.round(budget.utilizationPercentage))
                  : Math.min(
                      100,
                      Math.round(
                        (budget.spent / Math.max(0.01, budget.allocated)) * 100
                      )
                    );
              const remaining =
                budget.remainingAmount !== undefined
                  ? budget.remainingAmount
                  : budget.allocated - budget.spent;
              const isOver = budget.overBudget ?? budget.spent > budget.allocated;
              const isApproaching =
                !isOver && (budget.warning ?? pct >= 80);

              let statusLabel = "On Track";
              let statusVariant: "success" | "warning" | "danger" = "success";
              let barColor = "var(--blue-primary)";

              if (isOver) {
                statusLabel = "Over Budget";
                statusVariant = "danger";
                barColor = "var(--danger)";
              } else if (isApproaching) {
                statusLabel = "Approaching Limit";
                statusVariant = "warning";
                barColor = "var(--warning)";
              }

              return (
                <div
                  key={budget.id}
                  className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] hover:border-[var(--border-strong)] transition-all group"
                >
                  <div className="flex items-start justify-between gap-3 mb-2.5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-[var(--text-primary)]">
                          {budget.category}
                        </span>
                        <StatusBadge status={statusLabel} variant={statusVariant} />
                        {budget.period && (
                          <span className="text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-[var(--surface)] text-[var(--text-muted)] border border-[var(--border)]">
                            {budget.period}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-[var(--text-muted)] mt-0.5">
                        {formatCurrency(budget.spent)} consumed of{" "}
                        {formatCurrency(budget.allocated)} limit
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      <span
                        className={`text-sm font-bold tabular-nums ${
                          isOver
                            ? "text-[var(--danger)]"
                            : "text-[var(--text-primary)]"
                        }`}
                      >
                        {remaining >= 0
                          ? `${formatCurrency(remaining)} remaining`
                          : `−${formatCurrency(Math.abs(remaining))} over limit`}
                      </span>

                      <button
                        type="button"
                        onClick={() => handleOpenEdit(budget)}
                        className="p-1.5 rounded-lg bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--blue-primary)] transition-colors cursor-pointer"
                        aria-label={`Edit ${budget.category} budget`}
                        title="Adjust allocation"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>

                      {onDeleteBudget && (
                        <button
                          type="button"
                          onClick={() => void handleDelete(budget)}
                          className="p-1.5 rounded-lg bg-[var(--surface)] hover:bg-[var(--danger-light)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--danger-text)] transition-colors cursor-pointer"
                          aria-label={`Delete ${budget.category} budget`}
                          title="Delete budget"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Progress bar */}
                  <div className="h-2 rounded-full bg-[var(--surface)] overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 0.8, ease: "easeOut" }}
                      className="h-full rounded-full"
                      style={{ background: barColor }}
                    />
                  </div>

                  <div className="flex justify-between items-center text-[10px] text-[var(--text-muted)] mt-1.5">
                    <span>$0.00</span>
                    <span className="font-semibold text-[var(--text-secondary)]">
                      {pct}% spent
                    </span>
                    <span>{formatCurrency(budget.allocated)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </motion.div>

      {/* Create Budget Modal */}
      <AnimatePresence>
        {isCreateOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsCreateOpen(false)}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative w-full max-w-sm rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 shadow-2xl z-10 text-[var(--text-primary)]"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[var(--border)] mb-4">
                <h3 className="text-sm font-bold text-[var(--text-primary)]">
                  Create Category Budget
                </h3>
                <button
                  type="button"
                  onClick={() => setIsCreateOpen(false)}
                  className="p-1 rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleCreateSubmit} className="space-y-4">
                <div>
                  <label
                    htmlFor="create-budget-category"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Category
                  </label>
                  <select
                    id="create-budget-category"
                    value={createCategory}
                    onChange={(e) => setCreateCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm cursor-pointer"
                  >
                    {DEFAULT_CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="create-budget-period"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Period
                  </label>
                  <select
                    id="create-budget-period"
                    value={createPeriod}
                    onChange={(e) =>
                      setCreatePeriod(
                        e.target.value as "monthly" | "weekly" | "yearly"
                      )
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm cursor-pointer"
                  >
                    <option value="monthly">Monthly</option>
                    <option value="weekly">Weekly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="create-budget-amount"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Limit Amount ($)
                  </label>
                  <div className="relative">
                    <span className="absolute left-3 top-2.5 text-[var(--text-muted)] font-medium">
                      $
                    </span>
                    <input
                      id="create-budget-amount"
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      placeholder="500.00"
                      value={createAmount}
                      onChange={(e) => setCreateAmount(e.target.value)}
                      className="w-full pl-7 pr-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] font-bold text-base tabular-nums"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-2 border-t border-[var(--border)]">
                  <button
                    type="button"
                    onClick={() => setIsCreateOpen(false)}
                    disabled={isSubmitting}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] transition-colors shadow-sm cursor-pointer disabled:opacity-60"
                  >
                    {isSubmitting ? "Creating..." : "Create Budget"}
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Edit Budget Modal */}
      <AnimatePresence>
        {editingBudget && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setEditingBudget(null)}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative w-full max-w-sm rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 shadow-2xl z-10 text-[var(--text-primary)]"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[var(--border)] mb-4">
                <h3 className="text-sm font-bold text-[var(--text-primary)]">
                  Adjust {editingBudget.category} Limit
                </h3>
                <button
                  type="button"
                  onClick={() => setEditingBudget(null)}
                  className="p-1 rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleSaveEdit} className="space-y-4">
                <div>
                  <label
                    htmlFor="edit-budget-amount"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Allocation Limit ($)
                  </label>
                  <div className="relative">
                    <span className="absolute left-3 top-2.5 text-[var(--text-muted)] font-medium">
                      $
                    </span>
                    <input
                      id="edit-budget-amount"
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      value={editAmount}
                      onChange={(e) => setEditAmount(e.target.value)}
                      className="w-full pl-7 pr-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] font-bold text-base tabular-nums"
                    />
                  </div>
                  <p className="text-[11px] text-[var(--text-muted)] mt-1">
                    Current spend to date: {formatCurrency(editingBudget.spent)}
                  </p>
                </div>

                <div>
                  <label
                    htmlFor="edit-budget-period"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Period
                  </label>
                  <select
                    id="edit-budget-period"
                    value={editPeriod}
                    onChange={(e) =>
                      setEditPeriod(
                        e.target.value as "monthly" | "weekly" | "yearly"
                      )
                    }
                    className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm cursor-pointer"
                  >
                    <option value="monthly">Monthly</option>
                    <option value="weekly">Weekly</option>
                    <option value="yearly">Yearly</option>
                  </select>
                </div>

                <div className="flex items-center justify-end gap-2 pt-2 border-t border-[var(--border)]">
                  <button
                    type="button"
                    onClick={() => setEditingBudget(null)}
                    disabled={isSubmitting}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] transition-colors shadow-sm cursor-pointer disabled:opacity-60"
                  >
                    {isSubmitting ? "Saving..." : "Save Allocation"}
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};
