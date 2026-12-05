"use client";

import React, { useState, useEffect } from "react";
import { Modal } from "@/components/common/Modal";
import { NavTab, Transaction } from "@/types/finance";
import {
  Search,
  LayoutDashboard,
  ArrowLeftRight,
  TrendingUp,
  Sparkles,
  PieChart,
  Target,
  Sliders,
  Settings,
  ShieldCheck,
  ArrowRight,
  Lightbulb,
} from "lucide-react";
import { formatCurrency } from "@/lib/utils";

interface QuickSearchModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
  transactions: Transaction[];
  onSelectTransaction?: (tx: Transaction) => void;
}

export const QuickSearchModal: React.FC<QuickSearchModalProps> = ({
  isOpen,
  onClose,
  onNavigate,
  transactions,
  onSelectTransaction,
}) => {
  const [query, setQuery] = useState("");

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (isOpen) onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  const navTargets = [
    { id: "overview" as NavTab, label: "Overview Dashboard", category: "Navigation", icon: LayoutDashboard },
    { id: "cashflow" as NavTab, label: "Cash Flow & Analytics", category: "Navigation", icon: TrendingUp },
    { id: "transactions" as NavTab, label: "Ledger & Transactions", category: "Navigation", icon: ArrowLeftRight },
    { id: "budgets" as NavTab, label: "Budget Allocations", category: "Navigation", icon: PieChart },
    { id: "safetospend" as NavTab, label: "Safe to Spend Calculator", category: "Navigation", icon: ShieldCheck },
    { id: "insights" as NavTab, label: "Financial Intelligence Insights", category: "Navigation", icon: Lightbulb },
    { id: "goals" as NavTab, label: "Savings & Capital Goals", category: "Navigation", icon: Target },
    { id: "simulator" as NavTab, label: "Scenario & Savings Simulator", category: "Navigation", icon: Sliders },
    { id: "aria" as NavTab, label: "ORION — FINORA Intelligence Engine", category: "Navigation", icon: Sparkles },
    { id: "settings" as NavTab, label: "Platform Preferences & Settings", category: "Navigation", icon: Settings },
  ];

  const filteredNav = navTargets.filter((t) =>
    t.label.toLowerCase().includes(query.toLowerCase())
  );

  const filteredTxs = transactions
    .filter(
      (tx) =>
        query.trim().length > 1 &&
        (tx.merchant.toLowerCase().includes(query.toLowerCase()) ||
          tx.category.toLowerCase().includes(query.toLowerCase()) ||
          tx.description.toLowerCase().includes(query.toLowerCase()))
    )
    .slice(0, 5);

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Quick Navigation & Search"
      description="Jump to any view, report, or search transactions across all connected accounts"
      maxWidth="md"
    >
      <div className="space-y-4">
        {/* Search Input */}
        <div className="relative">
          <Search className="absolute left-3.5 top-3 w-4 h-4 text-[var(--text-muted)]" />
          <input
            type="text"
            placeholder="Search views, merchants, categories (e.g. 'Coffee', 'Budgets')..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors"
          />
        </div>

        {/* Navigation targets */}
        <div className="space-y-1">
          <div className="text-[11px] font-semibold text-[var(--text-muted)] uppercase tracking-wider px-2 pt-1 pb-1">
            Views & Navigation
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 max-h-52 overflow-y-auto">
            {filteredNav.map((target) => {
              const Icon = target.icon;
              return (
                <button
                  key={target.id}
                  onClick={() => {
                    onNavigate(target.id);
                    onClose();
                  }}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] transition-colors text-left group cursor-pointer"
                >
                  <div className="flex items-center gap-2.5">
                    <div className="p-1.5 rounded-lg bg-[var(--blue-muted)] text-[var(--blue-primary)]">
                      <Icon className="w-3.5 h-3.5" />
                    </div>
                    <span className="text-xs font-medium text-[var(--text-primary)] group-hover:text-[var(--blue-primary)] transition-colors truncate">
                      {target.label}
                    </span>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-[var(--text-muted)] opacity-0 group-hover:opacity-100 transition-opacity" />
                </button>
              );
            })}
          </div>
        </div>

        {/* Transactions matches */}
        {filteredTxs.length > 0 && (
          <div className="space-y-1 pt-2 border-t border-[var(--border)]">
            <div className="text-[11px] font-semibold text-[var(--text-muted)] uppercase tracking-wider px-2 pb-1">
              Matching Transactions
            </div>
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {filteredTxs.map((tx) => (
                <div
                  key={tx.id}
                  onClick={() => {
                    if (onSelectTransaction) onSelectTransaction(tx);
                    onNavigate("transactions");
                    onClose();
                  }}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-[var(--surface)] hover:bg-[var(--surface-hover)] border border-[var(--border)] cursor-pointer transition-colors"
                >
                  <div>
                    <div className="text-xs font-medium text-[var(--text-primary)]">
                      {tx.merchant}
                    </div>
                    <div className="text-[10px] text-[var(--text-muted)]">
                      {tx.date} · {tx.category}
                    </div>
                  </div>
                  <span
                    className={`text-xs font-semibold tabular-nums ${
                      tx.type === "income" ? "text-[var(--success)]" : "text-[var(--text-primary)]"
                    }`}
                  >
                    {tx.type === "income" ? "+" : ""}
                    {formatCurrency(tx.amount)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
};
