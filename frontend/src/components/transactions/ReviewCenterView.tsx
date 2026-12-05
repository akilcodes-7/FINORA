"use client";

import React, { useEffect, useState, useCallback } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, CheckCircle2, CheckSquare, RefreshCw } from "lucide-react";
import { finoraApi } from "@/lib/api";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency } from "@/lib/utils";
import { StatusBadge } from "@/components/common/StatusBadge";

interface ReviewCenterViewProps {
  onDataUpdated?: () => Promise<void> | void;
}

export const ReviewCenterView: React.FC<ReviewCenterViewProps> = ({ onDataUpdated }) => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkCat, setBulkCat] = useState("");
  const [edits, setEdits] = useState<Record<number, { merchant: string; category: string }>>({});
  const [savingId, setSavingId] = useState<number | null>(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    try {
      const res = await finoraApi.getReviewQueue();
      const rows = res.items || [];
      setItems(rows);
      const init: Record<number, { merchant: string; category: string }> = {};
      for (const r of rows) {
        init[r.id] = { merchant: r.merchant || "", category: r.category || "Uncategorized" };
      }
      setEdits(init);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const t = setTimeout(() => {
      if (active) void loadQueue();
    }, 0);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [loadQueue]);

  const handleConfirm = async (id: number, direction?: "INCOME" | "EXPENSE") => {
    const ed = edits[id];
    if (!ed || !ed.category.trim()) return;
    setSavingId(id);
    try {
      await finoraApi.correctTransaction(id, {
        clean_merchant: ed.merchant.trim() || null,
        category: ed.category.trim(),
        ai_action: "confirm",
        confirm_direction: direction,
      });
      await loadQueue();
      if (onDataUpdated) await onDataUpdated();
    } finally {
      setSavingId(null);
    }
  };

  const handleBulkResolve = async () => {
    if (selectedIds.length === 0 || !bulkCat.trim()) return;
    await finoraApi.bulkCorrectTransactions({
      transaction_ids: selectedIds,
      category: bulkCat.trim(),
      ai_action: "confirm",
    });
    setSelectedIds([]);
    setBulkCat("");
    await loadQueue();
    if (onDataUpdated) await onDataUpdated();
  };

  return (
    <motion.div variants={containerVariants} initial="hidden" animate="visible" className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      <motion.div variants={cardVariants} className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">Transaction Review Center</h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            {items.length} transaction(s) awaiting user confirmation or category review
          </p>
        </div>
        <button type="button" onClick={() => void loadQueue()} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold flex items-center gap-1.5 cursor-pointer">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </motion.div>

      {selectedIds.length > 0 && (
        <div className="p-3.5 rounded-xl bg-[var(--blue-light)] border border-[var(--blue-primary)] flex flex-wrap items-center justify-between gap-3">
          <span className="text-xs font-bold text-[var(--blue-primary)] flex items-center gap-1.5">
            <CheckSquare className="w-4 h-4" /> {selectedIds.length} selected
          </span>
          <div className="flex items-center gap-2">
            <input value={bulkCat} onChange={(e) => setBulkCat(e.target.value)} placeholder="Assign category..." className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs" />
            <button type="button" onClick={() => void handleBulkResolve()} className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] text-white text-xs font-semibold cursor-pointer">
              Approve Selected
            </button>
          </div>
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-xs text-[var(--text-muted)]">Loading review queue...</div>
      ) : items.length === 0 ? (
        <div className="card p-10 text-center space-y-2">
          <CheckCircle2 className="w-8 h-8 text-[var(--success)] mx-auto" />
          <div className="text-sm font-bold text-[var(--text-primary)]">Review queue is clear</div>
          <p className="text-xs text-[var(--text-muted)]">All imported and created transactions have been verified.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const ed = edits[item.id] || { merchant: item.merchant, category: item.category };
            return (
              <div key={item.id} className="card p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="flex items-start gap-3 min-w-0">
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={selectedIds.includes(item.id)}
                    onChange={(e) => {
                      if (e.target.checked) setSelectedIds((p) => [...p, item.id]);
                      else setSelectedIds((p) => p.filter((x) => x !== item.id));
                    }}
                  />
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge variant="warning" status={item.classification_status} />
                      <span className="text-xs font-bold tabular-nums">{formatCurrency(Number(item.amount), true, item.currency || "INR")}</span>
                      <span className="text-[11px] text-[var(--text-muted)]">{item.transaction_date} · Source: {item.classification_source || "manual_review"}</span>
                    </div>
                    <div className="font-mono text-xs text-[var(--text-primary)] break-all">{item.description}</div>
                    {item.notes && <div className="text-[11px] text-[var(--text-muted)]">Evidence: {item.notes}</div>}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0 text-xs">
                  <input
                    value={ed.merchant}
                    onChange={(e) => setEdits((p) => ({ ...p, [item.id]: { ...ed, merchant: e.target.value } }))}
                    placeholder="Merchant"
                    className="w-36 px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]"
                  />
                  <input
                    value={ed.category}
                    onChange={(e) => setEdits((p) => ({ ...p, [item.id]: { ...ed, category: e.target.value } }))}
                    placeholder="Category"
                    className="w-36 px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]"
                  />
                  <button
                    type="button"
                    disabled={savingId === item.id}
                    onClick={() => void handleConfirm(item.id, item.classification_status === "NEEDS_REVIEW" ? "EXPENSE" : undefined)}
                    className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] text-white font-semibold cursor-pointer flex items-center gap-1"
                  >
                    <AlertTriangle className="w-3 h-3" /> {savingId === item.id ? "Saving..." : "Confirm"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </motion.div>
  );
};
