"use client";

import React, { useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, ArrowUpRight, ArrowDownLeft } from "lucide-react";
import { Transaction } from "@/types/finance";
import { formatCurrency } from "@/lib/utils";

interface ActivityModalProps {
  isOpen: boolean;
  onClose: () => void;
  transactions: Transaction[];
}

export const ActivityModal: React.FC<ActivityModalProps> = ({
  isOpen,
  onClose,
  transactions,
}) => {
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

  const displayList = transactions.slice(0, 8);

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-y-auto">
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm"
          />

          {/* Modal Container */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            transition={{ type: "spring", damping: 28, stiffness: 320 }}
            className="relative w-full max-w-[440px] rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-6 sm:p-7 text-[var(--text-primary)] shadow-2xl z-10"
          >
            {/* Top Tag & Close Button */}
            <div className="flex items-center justify-between mb-5">
              <span className="text-[11px] font-semibold tracking-wider text-[var(--blue-primary)] uppercase">
                FINORA · ACTIVITY LEDGER
              </span>
              <button
                onClick={onClose}
                className="w-8 h-8 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border)] flex items-center justify-center transition-colors cursor-pointer"
                aria-label="Close activity modal"
              >
                <X className="w-4 h-4 stroke-[2]" />
              </button>
            </div>

            {/* Headline & Date */}
            <div className="mb-6">
              <h2 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
                Every move, in view.
              </h2>
              <p className="text-xs text-[var(--text-secondary)] mt-1 font-medium">
                November 2026 · Verified transaction feed
              </p>
            </div>

            {/* Transaction List */}
            <div className="space-y-1 divide-y divide-[var(--border)] max-h-[380px] overflow-y-auto pr-1">
              {displayList.map((tx, idx) => {
                const isIncome = tx.type === "income";
                return (
                  <motion.div
                    key={tx.id || idx}
                    initial={{ opacity: 0, x: -6 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: idx * 0.03, duration: 0.2 }}
                    className="flex items-center justify-between py-3 group"
                  >
                    <div className="flex items-center gap-3">
                      <div
                        className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                        style={{
                          background: isIncome ? "var(--success-light)" : "var(--surface-2)",
                          color: isIncome ? "var(--success)" : "var(--text-secondary)",
                        }}
                      >
                        {isIncome ? (
                          <ArrowUpRight className="w-4 h-4" />
                        ) : (
                          <ArrowDownLeft className="w-4 h-4" />
                        )}
                      </div>
                      <div>
                        <div className="text-sm font-medium text-[var(--text-primary)] group-hover:text-[var(--blue-primary)] transition-colors">
                          {tx.merchant}
                        </div>
                        <div className="text-xs text-[var(--text-muted)] mt-0.5">
                          {tx.relativeDate ?? tx.date} · {tx.category}
                        </div>
                      </div>
                    </div>

                    <div
                      className={`text-sm font-semibold tabular-nums tracking-tight ${
                        isIncome ? "text-[var(--success)]" : "text-[var(--text-primary)]"
                      }`}
                    >
                      {isIncome ? "+" : "−"}
                      {formatCurrency(Math.abs(tx.amount), true, tx.currency || "INR")}
                    </div>
                  </motion.div>
                );
              })}
            </div>

            {/* Footer */}
            <div className="mt-6 pt-4 border-t border-[var(--border)] text-center">
              <span className="text-[11px] text-[var(--text-muted)]">
                Illustrative transactions · Secure by design
              </span>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
};
