"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  TrendingUp,
  AlertTriangle,
  Info,
  Sparkles,
  CheckCircle2,
  Repeat,
  RefreshCw,
} from "lucide-react";
import type { FinancialInsight, RecurringPayment } from "@/types/finance";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency as baseFormatCurrency } from "@/lib/utils";

interface InsightsViewProps {
  insights: FinancialInsight[];
  recurring: RecurringPayment[];
  currency?: string;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
}

export const InsightsView: React.FC<InsightsViewProps> = ({
  insights,
  recurring,
  currency = "USD",
  isLoading = false,
  error = null,
  onRetry,
}) => {
  const formatCurrency = (v: number, showDecimals: boolean = true) =>
    baseFormatCurrency(v, showDecimals, currency);
  const [activeFilter, setActiveFilter] = useState<string>("all");

  const filteredInsights = insights.filter((item) => {
    if (activeFilter === "all") return true;
    return item.type === activeFilter;
  });

  const typeConfig: Record<
    string,
    {
      icon: React.ComponentType<{ className?: string }>;
      color: string;
      bg: string;
      label: string;
    }
  > = {
    warning: {
      icon: TrendingUp,
      color: "var(--warning)",
      bg: "var(--warning-light)",
      label: "Warning",
    },
    alert: {
      icon: AlertTriangle,
      color: "var(--danger)",
      bg: "var(--danger-light)",
      label: "Alert",
    },
    positive: {
      icon: CheckCircle2,
      color: "var(--success)",
      bg: "var(--success-light)",
      label: "Positive",
    },
    info: {
      icon: Info,
      color: "var(--blue-primary)",
      bg: "var(--blue-light)",
      label: "Observation",
    },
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
            Financial Intelligence &amp; Insights
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            Backend-ranked anomaly detections, budget overruns, and spending velocity observations
          </p>
        </div>

        {/* Filter Pills */}
        <div className="flex items-center p-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
          {[
            { id: "all", label: "All Insights" },
            { id: "warning", label: "Warnings" },
            { id: "alert", label: "Alerts" },
            { id: "info", label: "Observations" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                activeFilter === tab.id
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </motion.div>

      {error && (
        <div
          role="alert"
          className="px-4 py-3 rounded-xl border text-xs font-medium flex items-center justify-between gap-3"
          style={{
            background: "var(--danger-light)",
            borderColor: "var(--danger)",
            color: "var(--danger-text)",
          }}
        >
          <span>{error}</span>
          {onRetry && (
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

      {/* Insights Stack */}
      {filteredInsights.length === 0 ? (
        <motion.div
          variants={cardVariants}
          className="card p-10 text-center border border-dashed border-[var(--border)]"
        >
          <p className="text-sm font-semibold text-[var(--text-primary)]">
            {isLoading
              ? "Loading financial insights..."
              : "No financial insights detected yet"}
          </p>
          <p className="text-xs text-[var(--text-muted)] mt-1 max-w-md mx-auto">
            Insights appear automatically when the backend detects spending spikes, budget overruns, or unusual transactions in your ledger.
          </p>
        </motion.div>
      ) : (
        <div className="space-y-4">
          {filteredInsights.map((insight) => {
            const cfg = typeConfig[insight.type] || typeConfig.info;
            const Icon = cfg.icon;

            return (
              <motion.div
                key={insight.id}
                variants={cardVariants}
                className="card p-6 hover:shadow-md transition-all"
              >
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
                      style={{ background: cfg.bg, color: cfg.color }}
                    >
                      <Icon className="w-5 h-5" />
                    </div>

                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full"
                          style={{ background: cfg.bg, color: cfg.color }}
                        >
                          {insight.severity ? insight.severity : cfg.label}
                        </span>
                        {insight.timestamp && (
                          <span className="text-xs text-[var(--text-muted)]">
                            {insight.timestamp}
                          </span>
                        )}
                        {insight.category && (
                          <span className="text-xs text-[var(--text-secondary)] font-medium">
                            · {insight.category}
                          </span>
                        )}
                      </div>

                      <h3 className="text-base font-bold text-[var(--text-primary)]">
                        {insight.title}
                      </h3>

                      {/* Factual Finding */}
                      <div>
                        <span className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                          Factual Finding
                        </span>
                        <p className="text-xs sm:text-sm text-[var(--text-secondary)] leading-relaxed mt-0.5">
                          {insight.description}
                        </p>
                      </div>

                      {/* Backend Recommendation */}
                      {insight.actionableText && (
                        <div className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] mt-3 flex items-start gap-2.5">
                          <Sparkles className="w-4 h-4 text-[var(--blue-primary)] shrink-0 mt-0.5" />
                          <div>
                            <div className="text-xs font-semibold text-[var(--blue-primary)]">
                              Backend Recommendation
                            </div>
                            <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                              {insight.actionableText}
                            </p>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {insight.impactAmount !== undefined && insight.impactAmount > 0 && (
                    <div className="sm:text-right shrink-0 p-3 sm:p-0 rounded-xl bg-[var(--surface-2)] sm:bg-transparent">
                      <div
                        className="text-2xl font-extrabold tabular-nums"
                        style={{ color: cfg.color }}
                      >
                        {formatCurrency(insight.impactAmount)}
                      </div>
                      <div className="text-xs text-[var(--text-muted)] mt-0.5">
                        {insight.metricLabel || "Impact"}
                      </div>
                    </div>
                  )}
                </div>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Recurring Cost Audit Section */}
      <motion.div variants={cardVariants} className="card p-6 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
          <div className="flex items-center gap-2.5">
            <Repeat className="w-4 h-4 text-[var(--blue-primary)]" />
            <h2 className="text-sm font-bold text-[var(--text-primary)]">
              Detected Recurring Commitments
            </h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            {recurring.length}{" "}
            {recurring.length === 1 ? "subscription" : "subscriptions"} detected
          </span>
        </div>

        {recurring.length === 0 ? (
          <div className="py-8 text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)]">
            <p className="text-xs font-semibold text-[var(--text-primary)]">
              {isLoading
                ? "Scanning ledger for recurring payments..."
                : "No recurring payments detected yet"}
            </p>
          </div>
        ) : (
          <div className="space-y-2 divide-y divide-[var(--border)]">
            {recurring.map((rec) => (
              <div
                key={rec.id}
                className="pt-3 first:pt-0 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-[var(--text-primary)]">
                      {rec.merchant}
                    </span>
                  </div>
                  <div className="text-xs text-[var(--text-muted)] mt-0.5">
                    {rec.category} · Next billing: {rec.nextDue}
                  </div>
                </div>

                <div className="sm:text-right">
                  <span className="text-sm font-bold tabular-nums text-[var(--text-primary)]">
                    {formatCurrency(rec.amount)}/{rec.frequency.toLowerCase()}
                  </span>
                  <div className="text-[10px] text-[var(--text-muted)]">
                    {formatCurrency(rec.annualizedCost)}/year
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </motion.div>
    </motion.div>
  );
};
