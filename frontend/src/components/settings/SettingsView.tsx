"use client";

import React, { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Sun,
  Moon,
  Monitor,
  Download,
  Bell,
  Shield,
  Database,
  CheckCircle2,
  Server,
  RefreshCw,
  Sliders,
  DollarSign,
  User,
  Trash2,
  AlertTriangle,
} from "lucide-react";
import { containerVariants, cardVariants } from "@/lib/motion";
import { useTheme } from "@/lib/theme";
import type { Theme } from "@/lib/theme";
import { finoraApi, BackendStatus } from "@/lib/api";
import { Modal } from "@/components/common/Modal";
import { Button } from "@/components/common/Button";

interface SettingsViewProps {
  onDataCleared?: () => Promise<void> | void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({ onDataCleared }) => {
  const { theme, setTheme } = useTheme();
  const [currency, setCurrency] = useState("USD");
  const [notifications, setNotifications] = useState(true);
  const [anomalyAlerts, setAnomalyAlerts] = useState(true);
  const [weeklyDigest, setWeeklyDigest] = useState(false);
  const [backendHealth, setBackendHealth] = useState<BackendStatus | null>(null);
  const [isCheckingBackend, setIsCheckingBackend] = useState(false);
  const [exportNotice, setExportNotice] = useState(false);
  const [isClearModalOpen, setIsClearModalOpen] = useState(false);
  const [clearConfirmText, setClearConfirmText] = useState("");
  const [isClearingData, setIsClearingData] = useState(false);
  const [clearError, setClearError] = useState<string | null>(null);
  const [clearSuccessMsg, setClearSuccessMsg] = useState<string | null>(null);

  const handleClearAllFinancialData = async () => {
    if (clearConfirmText.trim() !== "CLEAR MY DATA") return;
    setClearError(null);
    setIsClearingData(true);
    try {
      const res = await finoraApi.clearAllFinancialData();
      try {
        localStorage.removeItem("finora_orion_history");
        sessionStorage.removeItem("finora_orion_history");
      } catch {
        // ignore storage errors
      }
      setIsClearModalOpen(false);
      setClearConfirmText("");
      setClearSuccessMsg(
        `Cleared ${res.deleted.transactions ?? 0} transactions, ${res.deleted.accounts ?? 0} accounts, ${res.deleted.budgets ?? 0} budgets, and ${res.deleted.goals ?? 0} goals. Your login account remains active.`
      );
      if (onDataCleared) {
        await onDataCleared();
      }
    } catch (err) {
      setClearError(
        err instanceof Error ? err.message : "Failed to clear financial data."
      );
    } finally {
      setIsClearingData(false);
    }
  };

  useEffect(() => {
    checkHealth();
  }, []);

  const checkHealth = async () => {
    setIsCheckingBackend(true);
    try {
      const status = await finoraApi.checkBackendHealth();
      setBackendHealth(status);
    } finally {
      setIsCheckingBackend(false);
    }
  };

  const handleExportData = async () => {
    const txs = await finoraApi.getTransactions();
    const headers = ["ID", "Date", "Merchant", "Category", "Account", "Type", "Amount", "Status"];
    const rows = txs.map((t) => [
      t.id,
      t.date,
      `"${t.merchant.replace(/"/g, '""')}"`,
      `"${t.category.replace(/"/g, '""')}"`,
      `"${t.account.replace(/"/g, '""')}"`,
      t.type,
      t.amount,
      t.status,
    ]);

    const csvContent = "data:text/csv;charset=utf-8," + [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `finora_complete_ledger_${new Date().toISOString().split("T")[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    setExportNotice(true);
    setTimeout(() => setExportNotice(false), 3000);
  };

  const themes: { value: Theme; label: string; icon: any }[] = [
    { value: "light", label: "Premium Light", icon: Sun },
    { value: "dark", label: "Premium Dark", icon: Moon },
    { value: "system", label: "System Sync", icon: Monitor },
  ];

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-4xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div variants={cardVariants}>
        <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
          Platform Settings & Configuration
        </h1>
        <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
          Customize your workspace appearance, currencies, intelligence thresholds, and data export
        </p>
      </motion.div>

      {/* 1. Appearance Section */}
      <motion.div variants={cardVariants} className="card p-6 space-y-4">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--border)]">
          <Sun className="w-4 h-4 text-[var(--blue-primary)]" />
          <h2 className="text-sm font-bold text-[var(--text-primary)]">
            Appearance & Visual Theme
          </h2>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 py-2">
          <div>
            <div className="text-xs font-semibold text-[var(--text-primary)]">Interface Theme Mode</div>
            <p className="text-[11px] text-[var(--text-secondary)] mt-0.5">
              Choose between Ice Blue Light, Deep Slate Dark, or automated OS scheme matching
            </p>
          </div>

          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
            {themes.map((t) => {
              const Icon = t.icon;
              const isSelected = theme === t.value;
              return (
                <button
                  key={t.value}
                  onClick={() => setTheme(t.value)}
                  className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                    isSelected
                      ? "bg-[var(--surface)] text-[var(--blue-primary)] shadow-xs border border-[var(--border)]"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{t.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </motion.div>

      {/* 2. Preferences Section */}
      <motion.div variants={cardVariants} className="card p-6 space-y-4">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--border)]">
          <DollarSign className="w-4 h-4 text-[var(--blue-primary)]" />
          <h2 className="text-sm font-bold text-[var(--text-primary)]">
            Currencies & Formatting
          </h2>
        </div>

        <div className="divide-y divide-[var(--border)]">
          <div className="flex items-center justify-between py-3">
            <div>
              <div className="text-xs font-semibold text-[var(--text-primary)]">Primary Display Currency</div>
              <p className="text-[11px] text-[var(--text-secondary)] mt-0.5">
                All ledger conversions and exchange benchmarks apply against this baseline
              </p>
            </div>
            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              className="px-3.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)] outline-none cursor-pointer"
            >
              <option value="USD">USD ($) · United States Dollar</option>
              <option value="EUR">EUR (€) · Euro</option>
              <option value="GBP">GBP (£) · British Pound</option>
              <option value="CHF">CHF (Fr) · Swiss Franc</option>
              <option value="JPY">JPY (¥) · Japanese Yen</option>
              <option value="INR">INR (₹) · Indian Rupee</option>
            </select>
          </div>

          <div className="flex items-center justify-between py-3">
            <div>
              <div className="text-xs font-semibold text-[var(--text-primary)]">Proactive Anomaly Alerts</div>
              <p className="text-[11px] text-[var(--text-secondary)] mt-0.5">
                Notify when category velocity shifts +15% above 60-day historical baseline
              </p>
            </div>
            <button
              onClick={() => setAnomalyAlerts((p) => !p)}
              className="relative w-11 h-6 rounded-full transition-colors cursor-pointer"
              style={{ background: anomalyAlerts ? "var(--blue-primary)" : "var(--border)" }}
            >
              <div
                className="absolute top-1 w-4 h-4 rounded-full bg-white transition-all shadow-sm"
                style={{ left: anomalyAlerts ? "calc(100% - 20px)" : "4px" }}
              />
            </button>
          </div>

          <div className="flex items-center justify-between py-3">
            <div>
              <div className="text-xs font-semibold text-[var(--text-primary)]">Budget Threshold Warnings</div>
              <p className="text-[11px] text-[var(--text-secondary)] mt-0.5">
                Trigger visual badge warnings when category spend crosses 85% cap
              </p>
            </div>
            <button
              onClick={() => setNotifications((p) => !p)}
              className="relative w-11 h-6 rounded-full transition-colors cursor-pointer"
              style={{ background: notifications ? "var(--blue-primary)" : "var(--border)" }}
            >
              <div
                className="absolute top-1 w-4 h-4 rounded-full bg-white transition-all shadow-sm"
                style={{ left: notifications ? "calc(100% - 20px)" : "4px" }}
              />
            </button>
          </div>
        </div>
      </motion.div>

      {/* 3. Core Engine Status Section */}
      <motion.div variants={cardVariants} className="card p-6 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
          <div className="flex items-center gap-2.5">
            <Server className="w-4 h-4 text-[var(--blue-primary)]" />
            <h2 className="text-sm font-bold text-[var(--text-primary)]">
              Intelligence Core & Backend Services
            </h2>
          </div>
          <button
            onClick={checkHealth}
            disabled={isCheckingBackend}
            className="text-xs font-semibold text-[var(--blue-primary)] hover:underline flex items-center gap-1 cursor-pointer"
          >
            <RefreshCw className={`w-3 h-3 ${isCheckingBackend ? "animate-spin" : ""}`} />
            Check Link
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-xs text-[var(--text-muted)]">FastAPI Core Status</span>
              <span
                className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                  backendHealth?.connected
                    ? "bg-[var(--success-light)] text-[var(--success)]"
                    : "bg-[var(--warning-light)] text-[var(--warning)]"
                }`}
              >
                {backendHealth?.connected ? "Connected (Live)" : "Local Engine Fallback"}
              </span>
            </div>
            <div className="text-sm font-bold text-[var(--text-primary)]">
              {backendHealth?.service || "Connecting..."}
            </div>
            <div className="text-[11px] text-[var(--text-muted)]">
              Endpoint: {backendHealth?.url || "http://127.0.0.1:8000/api"}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-xs text-[var(--text-muted)]">Execution Engine</span>
              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[var(--blue-light)] text-[var(--blue-primary)]">
                v2.0.0 Pro
              </span>
            </div>
            <div className="text-sm font-bold text-[var(--text-primary)]">
              Zero-Hallucination Copilot
            </div>
            <div className="text-[11px] text-[var(--text-muted)]">
              Pure client & private API telemetry
            </div>
          </div>
        </div>
      </motion.div>

      {/* 4. Data & Privacy Management */}
      <motion.div variants={cardVariants} className="card p-6 space-y-4">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--border)]">
          <Database className="w-4 h-4 text-[var(--blue-primary)]" />
          <h2 className="text-sm font-bold text-[var(--text-primary)]">
            Data Portability & Export
          </h2>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold text-[var(--text-primary)]">Export Full Financial Ledger</div>
            <p className="text-[11px] text-[var(--text-secondary)] mt-0.5">
              Download your complete transaction ledger, budgets, and scenario simulations formatted as CSV
            </p>
          </div>

          <div className="flex items-center gap-3">
            {exportNotice && (
              <span className="text-xs font-semibold text-[var(--success)] flex items-center gap-1">
                <CheckCircle2 className="w-4 h-4" /> Download Complete
              </span>
            )}
            <button
              onClick={handleExportData}
              className="px-4 py-2 rounded-xl text-xs font-semibold bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-[var(--text-primary)] transition-colors cursor-pointer flex items-center gap-1.5 shrink-0"
            >
              <Download className="w-3.5 h-3.5" /> Export All Data (.CSV)
            </button>
          </div>
        </div>
      </motion.div>

      {/* 5. Danger Zone — Clear All My Financial Data */}
      <motion.div
        variants={cardVariants}
        className="card p-6 space-y-4 border"
        style={{ borderColor: "var(--danger)" }}
      >
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--border)]">
          <AlertTriangle className="w-4 h-4 text-[var(--danger)]" />
          <h2 className="text-sm font-bold text-[var(--danger)]">
            Danger Zone — Financial Data Reset
          </h2>
        </div>

        {clearSuccessMsg && (
          <div
            role="status"
            className="px-3.5 py-2.5 rounded-xl border text-xs font-medium bg-[var(--success-light)] text-[var(--success)] border-[var(--success)]/30"
          >
            {clearSuccessMsg}
          </div>
        )}

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold text-[var(--text-primary)]">
              Clear All My Financial Data
            </div>
            <p className="text-[11px] text-[var(--text-secondary)] mt-0.5 max-w-xl">
              Permanently deletes your transactions, imported statements, accounts, budgets, savings goals, goal contributions, insights, ORION chat history, and categorization corrections. Your login account and credentials remain intact.
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              setClearError(null);
              setClearConfirmText("");
              setIsClearModalOpen(true);
            }}
            className="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-[var(--danger)] hover:opacity-90 transition-opacity cursor-pointer flex items-center gap-1.5 shrink-0"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Clear All My Financial Data
          </button>
        </div>
      </motion.div>

      <Modal
        isOpen={isClearModalOpen}
        onClose={() => {
          if (!isClearingData) {
            setIsClearModalOpen(false);
            setClearConfirmText("");
            setClearError(null);
          }
        }}
        title="Clear All My Financial Data"
        description="This action permanently deletes all of your personal financial records and cannot be undone."
        maxWidth="md"
      >
        <div className="space-y-4 text-xs">
          <div
            className="p-3.5 rounded-xl border space-y-1.5"
            style={{
              background: "var(--danger-light)",
              borderColor: "var(--danger)",
              color: "var(--danger-text)",
            }}
          >
            <div className="font-bold flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" />
              Irreversible Operation
            </div>
            <p className="leading-relaxed">
              This will permanently erase all of your transactions, CSV import batches, linked accounts, budgets, savings goals, goal contributions, insights, ORION history, and merchant corrections. Your login credentials will be preserved.
            </p>
          </div>

          {clearError && (
            <div role="alert" className="text-xs font-medium text-[var(--danger-text)]">
              {clearError}
            </div>
          )}

          <div>
            <label
              htmlFor="clear-data-confirm-input"
              className="block text-xs font-semibold text-[var(--text-secondary)] mb-1.5"
            >
              Type <span className="font-mono font-bold text-[var(--text-primary)]">CLEAR MY DATA</span> to confirm
            </label>
            <input
              id="clear-data-confirm-input"
              type="text"
              value={clearConfirmText}
              onChange={(e) => setClearConfirmText(e.target.value)}
              placeholder="CLEAR MY DATA"
              className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs text-[var(--text-primary)] outline-none focus:border-[var(--danger)]"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-[var(--border)]">
            <Button
              type="button"
              variant="ghost"
              disabled={isClearingData}
              onClick={() => setIsClearModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="danger"
              disabled={clearConfirmText.trim() !== "CLEAR MY DATA" || isClearingData}
              onClick={() => void handleClearAllFinancialData()}
            >
              {isClearingData ? "Clearing..." : "Permanently Clear Data"}
            </Button>
          </div>
        </div>
      </Modal>
    </motion.div>
  );
};
