"use client";

import React, { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import type { SavingsGoal } from "@/types/finance";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency } from "@/lib/utils";
import {
  Target,
  Calendar,
  TrendingUp,
  Plus,
  Edit2,
  Trash2,
  RefreshCw,
  CheckCircle2,
  X,
} from "lucide-react";

interface SavingsGoalsViewProps {
  goals: SavingsGoal[];
  currency?: string;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onAddGoal: (newGoal: Omit<SavingsGoal, "id" | "color">) => Promise<void>;
  onUpdateGoal?: (
    id: string,
    updatedGoal: Omit<SavingsGoal, "id" | "color">
  ) => Promise<void>;
  onDeleteGoal?: (id: string) => Promise<void>;
  onUpdateGoalProgress: (
    id: string,
    addAmount: number,
    notes?: string
  ) => Promise<void>;
}

function toCents(n: number): number {
  return Math.round(n * 100);
}

export const SavingsGoalsView: React.FC<SavingsGoalsViewProps> = ({
  goals,
  currency = "USD",
  isLoading = false,
  error = null,
  onRetry,
  onAddGoal,
  onUpdateGoal,
  onDeleteGoal,
  onUpdateGoalProgress,
}) => {
  const formatCurrency = (v: number, showDecimals: boolean = true) =>
    baseFormatCurrency(v, showDecimals, currency);
  const [depositModalGoal, setDepositModalGoal] = useState<SavingsGoal | null>(null);
  const [depositAmount, setDepositAmount] = useState<string>("250");
  const [depositNotes, setDepositNotes] = useState<string>("");

  const [isNewGoalModalOpen, setIsNewGoalModalOpen] = useState(false);
  const [editingGoal, setEditingGoal] = useState<SavingsGoal | null>(null);

  // Create/Edit goal form state
  const [formTitle, setFormTitle] = useState("");
  const [formCategory, setFormCategory] = useState("Emergency");
  const [formTarget, setFormTarget] = useState("");
  const [formMonthly, setFormMonthly] = useState("");
  const [formDeadline, setFormDeadline] = useState("2027-12-31");

  const [actionError, setActionError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { totalSaved, totalTarget, overallProgress } = useMemo(() => {
    const savedCents = goals.reduce((s, g) => s + toCents(g.currentAmount), 0);
    const targetCents = goals.reduce((s, g) => s + toCents(g.targetAmount), 0);
    const pct =
      targetCents > 0
        ? Math.min(100, Math.round((savedCents / targetCents) * 100))
        : 0;
    return {
      totalSaved: savedCents / 100,
      totalTarget: targetCents / 100,
      overallProgress: pct,
    };
  }, [goals]);

  const handleOpenCreate = () => {
    setActionError(null);
    setEditingGoal(null);
    setFormTitle("");
    setFormCategory("Emergency");
    setFormTarget("");
    setFormMonthly("");
    setFormDeadline("2027-12-31");
    setIsNewGoalModalOpen(true);
  };

  const handleOpenEdit = (goal: SavingsGoal) => {
    setActionError(null);
    setEditingGoal(goal);
    setFormTitle(goal.title);
    setFormCategory(goal.category);
    setFormTarget(goal.targetAmount.toString());
    setFormMonthly(goal.monthlyContribution.toString());
    setFormDeadline(goal.deadline || "2027-12-31");
    setIsNewGoalModalOpen(true);
  };

  const handleDepositSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!depositModalGoal) return;
    setActionError(null);
    const amount = parseFloat(depositAmount);
    if (isNaN(amount) || amount <= 0) {
      setActionError("Contribution amount must be greater than $0.00.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onUpdateGoalProgress(
        depositModalGoal.id,
        Math.round(amount * 100) / 100,
        depositNotes
      );
      setDepositNotes("");
      setDepositModalGoal(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to record contribution."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleGoalFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError(null);
    const target = parseFloat(formTarget);
    const monthly = parseFloat(formMonthly);
    if (!formTitle.trim()) {
      setActionError("Please enter a goal name.");
      return;
    }
    if (isNaN(target) || target <= 0) {
      setActionError("Target amount must be greater than $0.00.");
      return;
    }

    const payload: Omit<SavingsGoal, "id" | "color"> = {
      title: formTitle.trim(),
      category: formCategory,
      targetAmount: Math.round(target * 100) / 100,
      currentAmount: editingGoal ? editingGoal.currentAmount : 0,
      deadline: formDeadline,
      monthlyContribution:
        isNaN(monthly) || monthly < 0
          ? Math.round((target / 12) * 100) / 100
          : Math.round(monthly * 100) / 100,
      priority: editingGoal?.priority ?? "medium",
      status: editingGoal?.status ?? "active",
    };

    setIsSubmitting(true);
    try {
      if (editingGoal && onUpdateGoal) {
        await onUpdateGoal(editingGoal.id, payload);
      } else {
        await onAddGoal(payload);
      }
      setIsNewGoalModalOpen(false);
      setEditingGoal(null);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to save goal."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (goal: SavingsGoal) => {
    if (!onDeleteGoal) return;
    setActionError(null);
    try {
      await onDeleteGoal(goal.id);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to delete goal."
      );
    }
  };

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-6xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div
        variants={cardVariants}
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Savings Goals &amp; Wealth Vaults
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            {formatCurrency(totalSaved)} accumulated toward{" "}
            {formatCurrency(totalTarget)} total capital targets ({overallProgress}%)
          </p>
        </div>

        <button
          type="button"
          onClick={handleOpenCreate}
          className="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] transition-all flex items-center gap-1.5 shadow-sm cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Create New Goal
        </button>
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

      {/* Progress Overview Banner */}
      <motion.div
        variants={cardVariants}
        className="card p-6 bg-gradient-to-br from-[var(--surface)] to-[var(--surface-2)]"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold text-[var(--text-secondary)] uppercase tracking-wider">
              Aggregated Capital Progress
            </div>
            <div className="text-3xl sm:text-4xl font-extrabold text-[var(--text-primary)] tabular-nums tracking-tight mt-1">
              {isLoading ? "..." : formatCurrency(totalSaved)}{" "}
              <span className="text-lg font-normal text-[var(--text-muted)]">
                of {isLoading ? "..." : formatCurrency(totalTarget)}
              </span>
            </div>
            <p className="text-xs text-[var(--text-secondary)] mt-1">
              Across {goals.length} active target{" "}
              {goals.length === 1 ? "goal" : "goals"}
            </p>
          </div>

          <div className="sm:text-right shrink-0">
            <span className="text-3xl font-extrabold text-[var(--blue-primary)] tabular-nums">
              {overallProgress}%
            </span>
            <div className="text-xs text-[var(--text-muted)] mt-0.5">
              Total Completion
            </div>
          </div>
        </div>

        <div className="h-2.5 rounded-full bg-[var(--surface-2)] overflow-hidden mt-5">
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${overallProgress}%` }}
            transition={{ duration: 1, ease: "easeOut" }}
            className="h-full rounded-full bg-[var(--blue-primary)]"
          />
        </div>
      </motion.div>

      {/* Goals Grid or Empty State */}
      {goals.length === 0 ? (
        <motion.div
          variants={cardVariants}
          className="card p-12 text-center border border-dashed border-[var(--border)]"
        >
          <p className="text-sm font-semibold text-[var(--text-primary)]">
            {isLoading ? "Loading savings goals..." : "No savings goals yet"}
          </p>
          <p className="text-xs text-[var(--text-muted)] mt-1 max-w-md mx-auto">
            Create your first savings goal to track contributions, target dates, and completion progress.
          </p>
          {!isLoading && (
            <button
              type="button"
              onClick={handleOpenCreate}
              className="mt-4 px-4 py-2 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-xs font-semibold text-white inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Create First Goal
            </button>
          )}
        </motion.div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {goals.map((goal) => {
            const pct =
              goal.progressPercentage !== undefined
                ? Math.min(100, Math.round(goal.progressPercentage))
                : Math.min(
                    100,
                    Math.round(
                      (goal.currentAmount / Math.max(0.01, goal.targetAmount)) * 100
                    )
                  );
            const remaining =
              goal.remainingAmount !== undefined
                ? goal.remainingAmount
                : Math.max(0, goal.targetAmount - goal.currentAmount);
            const isCompleted = remaining === 0 || goal.status === "completed";

            return (
              <motion.div
                key={goal.id}
                variants={cardVariants}
                className="card p-6 flex flex-col justify-between hover:shadow-md transition-all group"
              >
                <div>
                  {/* Top Badge & Category */}
                  <div className="flex items-start justify-between mb-4">
                    <div className="w-10 h-10 rounded-xl flex items-center justify-center bg-[var(--blue-light)] text-[var(--blue-primary)]">
                      {isCompleted ? (
                        <CheckCircle2 className="w-5 h-5 text-[var(--success)]" />
                      ) : (
                        <Target className="w-5 h-5" />
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--surface-2)] text-[var(--text-secondary)] border border-[var(--border)]">
                        {goal.category}
                      </span>
                      {onUpdateGoal && (
                        <button
                          type="button"
                          onClick={() => handleOpenEdit(goal)}
                          aria-label={`Edit ${goal.title} goal`}
                          className="p-1.5 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--blue-primary)] cursor-pointer"
                        >
                          <Edit2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                      {onDeleteGoal && (
                        <button
                          type="button"
                          onClick={() => void handleDelete(goal)}
                          aria-label={`Delete ${goal.title} goal`}
                          className="p-1.5 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--danger-light)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--danger-text)] cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Title & Target Date */}
                  <div>
                    <h3 className="font-bold text-base text-[var(--text-primary)] group-hover:text-[var(--blue-primary)] transition-colors">
                      {goal.title}
                    </h3>
                    <div className="flex items-center gap-1.5 text-xs text-[var(--text-muted)] mt-1">
                      <Calendar className="w-3.5 h-3.5" />
                      <span>
                        {goal.deadline ? `Target: ${goal.deadline}` : "No target date"}
                      </span>
                    </div>
                  </div>

                  {/* Progress Visual */}
                  <div className="my-5 space-y-2">
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="text-lg font-bold text-[var(--text-primary)] tabular-nums">
                        {formatCurrency(goal.currentAmount)}
                      </span>
                      <span className="font-semibold text-[var(--text-muted)] tabular-nums">
                        {pct}% of {formatCurrency(goal.targetAmount)}
                      </span>
                    </div>

                    <div className="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${pct}%` }}
                        transition={{ duration: 0.9, ease: "easeOut" }}
                        className="h-full rounded-full"
                        style={{
                          background: isCompleted
                            ? "var(--success)"
                            : "var(--blue-primary)",
                        }}
                      />
                    </div>

                    <div className="text-[11px] text-[var(--text-muted)]">
                      {isCompleted
                        ? "Goal Fully Funded ✓"
                        : `${formatCurrency(remaining)} remaining to target`}
                    </div>
                  </div>
                </div>

                {/* Monthly contribution & Deposit action */}
                <div className="pt-4 border-t border-[var(--border)] flex items-center justify-between">
                  <div>
                    <div className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider">
                      Monthly Plan
                    </div>
                    <div className="text-xs font-semibold text-[var(--text-primary)] flex items-center gap-1 mt-0.5">
                      <TrendingUp className="w-3.5 h-3.5 text-[var(--success)]" />
                      {formatCurrency(goal.monthlyContribution)}/mo
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setActionError(null);
                      setDepositNotes("");
                      setDepositModalGoal(goal);
                    }}
                    className="px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-[var(--blue-light)] hover:bg-[var(--blue-muted)] text-[var(--blue-primary)] transition-colors cursor-pointer"
                  >
                    + Deposit
                  </button>
                </div>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Quick Deposit Modal */}
      <AnimatePresence>
        {depositModalGoal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setDepositModalGoal(null)}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative w-full max-w-sm rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 shadow-2xl z-10 text-[var(--text-primary)]"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[var(--border)] mb-4">
                <div>
                  <h3 className="text-sm font-bold text-[var(--text-primary)]">
                    Deposit to {depositModalGoal.title}
                  </h3>
                  <p className="text-[11px] text-[var(--text-muted)] mt-0.5">
                    Current: {formatCurrency(depositModalGoal.currentAmount)} /{" "}
                    {formatCurrency(depositModalGoal.targetAmount)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setDepositModalGoal(null)}
                  className="p-1 rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleDepositSubmit} className="space-y-4">
                <div>
                  <label
                    htmlFor="deposit-amount"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                  >
                    Deposit Amount ($)
                  </label>
                  <div className="relative">
                    <span className="absolute left-3.5 top-2.5 text-[var(--text-muted)] font-medium">
                      $
                    </span>
                    <input
                      id="deposit-amount"
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      value={depositAmount}
                      onChange={(e) => setDepositAmount(e.target.value)}
                      className="w-full pl-8 pr-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] font-bold text-lg tabular-nums"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="deposit-notes"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                  >
                    Notes (Optional)
                  </label>
                  <input
                    id="deposit-notes"
                    type="text"
                    placeholder="e.g. Monthly transfer"
                    value={depositNotes}
                    onChange={(e) => setDepositNotes(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-xs"
                  />
                </div>

                <div className="grid grid-cols-3 gap-2">
                  {[100, 250, 500].map((quick) => (
                    <button
                      key={quick}
                      type="button"
                      onClick={() => setDepositAmount(quick.toString())}
                      className="py-1.5 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)] cursor-pointer"
                    >
                      +${quick}
                    </button>
                  ))}
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-[var(--border)]">
                  <button
                    type="button"
                    onClick={() => setDepositModalGoal(null)}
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
                    {isSubmitting ? "Saving..." : "Confirm Deposit"}
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Create / Edit Goal Modal */}
      <AnimatePresence>
        {isNewGoalModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsNewGoalModalOpen(false)}
              className="fixed inset-0 bg-black/50 backdrop-blur-sm"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative w-full max-w-md rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 shadow-2xl z-10 text-[var(--text-primary)]"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[var(--border)] mb-4">
                <h3 className="text-base font-bold text-[var(--text-primary)]">
                  {editingGoal ? `Edit ${editingGoal.title}` : "Establish New Capital Goal"}
                </h3>
                <button
                  type="button"
                  onClick={() => setIsNewGoalModalOpen(false)}
                  className="p-1 rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <form onSubmit={handleGoalFormSubmit} className="space-y-4">
                <div>
                  <label
                    htmlFor="goal-title"
                    className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                  >
                    Goal Name
                  </label>
                  <input
                    id="goal-title"
                    type="text"
                    required
                    placeholder="e.g. Emergency Reserve, Home Down Payment"
                    value={formTitle}
                    onChange={(e) => setFormTitle(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="goal-category"
                      className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                    >
                      Category
                    </label>
                    <select
                      id="goal-category"
                      value={formCategory}
                      onChange={(e) => setFormCategory(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium text-[var(--text-primary)] outline-none cursor-pointer"
                    >
                      <option value="Emergency">Emergency</option>
                      <option value="Property">Property</option>
                      <option value="Travel">Travel</option>
                      <option value="Investment">Investment</option>
                      <option value="General">General</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="goal-target"
                      className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                    >
                      Target Amount ($)
                    </label>
                    <input
                      id="goal-target"
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      placeholder="25000.00"
                      value={formTarget}
                      onChange={(e) => setFormTarget(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm font-semibold tabular-nums"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="goal-deadline"
                      className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                    >
                      Target Deadline
                    </label>
                    <input
                      id="goal-deadline"
                      type="date"
                      value={formDeadline}
                      onChange={(e) => setFormDeadline(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-xs"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="goal-monthly"
                      className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                    >
                      Monthly Contribution ($)
                    </label>
                    <input
                      id="goal-monthly"
                      type="number"
                      step="0.01"
                      min="0"
                      placeholder="600.00"
                      value={formMonthly}
                      onChange={(e) => setFormMonthly(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm font-semibold tabular-nums"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-[var(--border)]">
                  <button
                    type="button"
                    onClick={() => setIsNewGoalModalOpen(false)}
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
                    {isSubmitting
                      ? "Saving..."
                      : editingGoal
                      ? "Save Changes"
                      : "Create Goal"}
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
