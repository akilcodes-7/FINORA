"use client";

import React, { useState, useMemo, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, TrendingUp, Sliders } from "lucide-react";
import { formatCurrency } from "@/lib/utils";
import { finoraApi, SimulationResponse } from "@/lib/api";
import type { BudgetCategory, CategorySpendStat } from "@/types/finance";

interface SimulatorModalProps {
  isOpen: boolean;
  onClose: () => void;
  categoryStats?: CategorySpendStat[];
  budgets?: BudgetCategory[];
}

export const SimulatorModal: React.FC<SimulatorModalProps> = ({
  isOpen,
  onClose,
  categoryStats = [],
  budgets = [],
}) => {
  const [trimPct, setTrimPct] = useState<number>(20);
  const [projectionMonths, setProjectionMonths] = useState<number>(60);
  const [result, setResult] = useState<SimulationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const baselineInputs = useMemo(() => {
    if (categoryStats.length > 0) {
      return categoryStats.slice(0, 3).map((c) => ({
        category: c.category,
        current_monthly_spending: Math.max(0, Number(c.amount || 0)),
        reduction_percentage: trimPct,
      }));
    }
    if (budgets.length > 0) {
      return budgets.slice(0, 3).map((b) => ({
        category: b.category,
        current_monthly_spending: Math.max(0, Number(b.spent || b.allocated || 0)),
        reduction_percentage: trimPct,
      }));
    }
    return [];
  }, [categoryStats, budgets, trimPct]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    if (isOpen) {
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      document.body.style.overflow = "unset";
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen || baselineInputs.length === 0) return;
    let cancelled = false;
    async function run() {
      try {
        const sim = await finoraApi.simulateSavings(
          baselineInputs,
          projectionMonths
        );
        if (!cancelled) {
          setResult(sim);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setResult(null);
          setError(
            err instanceof Error ? err.message : "Simulation unavailable."
          );
        }
      }
    }
    void run();
    return () => {
      cancelled = true;
    };
  }, [isOpen, baselineInputs, projectionMonths]);

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-y-auto">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            transition={{ type: "spring", damping: 28, stiffness: 320 }}
            className="relative w-full max-w-[720px] rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 sm:p-8 text-[var(--text-primary)] shadow-2xl z-10"
          >
            <div className="flex items-center justify-between mb-5">
              <span className="text-[11px] font-semibold tracking-wider text-[var(--blue-primary)] uppercase flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5" />
                FINORA · SCENARIO SIMULATION (HYPOTHETICAL)
              </span>
              <button
                onClick={onClose}
                className="w-8 h-8 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border)] flex items-center justify-center transition-colors cursor-pointer"
                aria-label="Close simulator modal"
              >
                <X className="w-4 h-4 stroke-[2]" />
              </button>
            </div>

            <div className="mb-6">
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text-primary)] leading-tight">
                Small adjustments.{" "}
                <span className="text-[var(--blue-primary)]">
                  Real ledger projections.
                </span>
              </h2>
              <p className="text-xs text-[var(--text-secondary)] mt-1.5 max-w-lg">
                Hypothetical simulation using your actual category spending. No balances or budgets are modified.
              </p>
            </div>

            {error && (
              <div
                role="alert"
                className="mb-4 px-3.5 py-2 rounded-xl border text-xs font-medium"
                style={{
                  background: "var(--danger-light)",
                  borderColor: "var(--danger)",
                  color: "var(--danger-text)",
                }}
              >
                {error}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
              <div className="space-y-4 p-5 rounded-2xl bg-[var(--surface-2)] border border-[var(--border)] flex flex-col justify-around">
                {baselineInputs.length === 0 ? (
                  <p className="text-xs text-[var(--text-muted)]">
                    No category spending recorded yet. Record expenses or open the full Simulator tab to add a hypothetical category.
                  </p>
                ) : (
                  <>
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs font-medium">
                        <span className="text-[var(--text-primary)]">
                          Category Trim ({baselineInputs.length} top categories)
                        </span>
                        <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--blue-light)] text-[var(--blue-primary)]">
                          {trimPct}%
                        </span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        step="5"
                        value={trimPct}
                        onChange={(e) => setTrimPct(Number(e.target.value))}
                        className="cursor-pointer"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs font-medium">
                        <span className="text-[var(--text-primary)]">
                          Projection Horizon
                        </span>
                        <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--success-light)] text-[var(--success)]">
                          {projectionMonths} months
                        </span>
                      </div>
                      <input
                        type="range"
                        min="6"
                        max="120"
                        step="6"
                        value={projectionMonths}
                        onChange={(e) =>
                          setProjectionMonths(Number(e.target.value))
                        }
                        className="cursor-pointer"
                      />
                    </div>
                  </>
                )}
              </div>

              <div className="p-6 rounded-2xl bg-[var(--surface)] border border-[var(--border)] shadow-sm flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold text-[var(--text-secondary)] uppercase tracking-wider">
                      Projected Savings
                    </span>
                    <TrendingUp className="w-4 h-4 text-[var(--blue-primary)]" />
                  </div>

                  <div className="mt-4">
                    <div className="text-4xl font-extrabold tracking-tight text-[var(--blue-primary)] tabular-nums">
                      {result ? formatCurrency(result.projected_savings) : "—"}
                    </div>
                    <div className="text-xs text-[var(--text-secondary)] mt-1.5 font-medium">
                      Over {projectionMonths} months (0% return assumed)
                    </div>
                  </div>

                  <div className="mt-6 pt-4 border-t border-[var(--border)] grid grid-cols-2 gap-3">
                    <div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        Monthly savings
                      </div>
                      <div className="text-sm font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                        {result ? `+${formatCurrency(result.monthly_savings)}` : "—"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        Annual savings
                      </div>
                      <div className="text-sm font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                        {result ? `+${formatCurrency(result.annual_savings)}` : "—"}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-6">
                  <button
                    type="button"
                    onClick={onClose}
                    className="w-full py-2.5 px-4 rounded-xl font-semibold text-xs tracking-wide transition-all cursor-pointer bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white shadow-sm"
                  >
                    Close Preview
                  </button>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
};
