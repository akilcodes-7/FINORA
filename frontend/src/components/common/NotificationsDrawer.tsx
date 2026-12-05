"use client";

import React from "react";
import { Drawer } from "@/components/common/Drawer";
import { FinancialInsight } from "@/types/finance";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, ArrowRight } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

interface NotificationsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  insights: FinancialInsight[];
  onNavigateTab: (tab: any) => void;
}

export const NotificationsDrawer: React.FC<NotificationsDrawerProps> = ({
  isOpen,
  onClose,
  insights,
  onNavigateTab,
}) => {
  const getIcon = (type: FinancialInsight["type"]) => {
    switch (type) {
      case "warning":
        return <AlertTriangle className="w-4 h-4 text-[var(--warning)]" />;
      case "alert":
        return <AlertCircle className="w-4 h-4 text-[var(--danger)]" />;
      case "positive":
        return <CheckCircle2 className="w-4 h-4 text-[var(--success)]" />;
      default:
        return <Info className="w-4 h-4 text-[var(--blue-primary)]" />;
    }
  };

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title="Intelligence & Alerts"
      description="System alerts, spending shifts, and proactive financial observations"
      width="md"
    >
      <div className="space-y-3">
        {insights.length === 0 ? (
          <div className="py-12 text-center text-sm text-[var(--text-muted)]">
            No active alerts at this time. All financial systems optimal.
          </div>
        ) : (
          insights.map((item) => (
            <div
              key={item.id}
              className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] hover:border-[var(--border-strong)] transition-colors"
            >
              <div className="flex items-start justify-between gap-3 mb-2">
                <div className="flex items-center gap-2.5">
                  <div className="p-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                    {getIcon(item.type)}
                  </div>
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    {item.title}
                  </span>
                </div>
                <StatusBadge status={item.type} />
              </div>

              <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                {item.description}
              </p>

              {item.actionableText && (
                <div className="mt-2.5 pt-2 border-t border-[var(--border)] flex items-center justify-between">
                  <span className="text-[11px] text-[var(--text-muted)] italic truncate mr-2">
                    {item.actionableText}
                  </span>
                  <button
                    onClick={() => {
                      onNavigateTab("insights");
                      onClose();
                    }}
                    className="text-[11px] font-semibold text-[var(--blue-primary)] hover:underline flex items-center gap-0.5 shrink-0"
                  >
                    View <ArrowRight className="w-3 h-3" />
                  </button>
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </Drawer>
  );
};
