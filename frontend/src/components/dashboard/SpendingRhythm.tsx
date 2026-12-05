"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { CalendarDays, X, ArrowUpRight } from "lucide-react";
import type { Transaction } from "@/types/finance";
import { formatCurrency, formatDate } from "@/lib/utils";
import type { TransactionInitialFilter } from "@/components/transactions/TransactionsView";

interface SpendingRhythmProps {
  currency: string;
  transactions: Transaction[];
  onDrillDownDate?: (filter: TransactionInitialFilter) => void;
}

interface DayCell {
  iso: string;
  total: number;
  count: number;
  txs: Transaction[];
}

function toIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export const SpendingRhythm: React.FC<SpendingRhythmProps> = ({
  currency,
  transactions,
  onDrillDownDate,
}) => {
  const [hoveredDay, setHoveredDay] = useState<DayCell | null>(null);
  const [selectedDay, setSelectedDay] = useState<DayCell | null>(null);

  const verifiedExpenses = useMemo(
    () =>
      transactions.filter(
        (t) =>
          t.type === "expense" &&
          !t.isTransfer &&
          !t.isRefund &&
          t.classificationStatus !== "NEEDS_REVIEW" &&
          (t.currency || currency) === currency
      ),
    [transactions, currency]
  );

  // Build 8-week (56-day) grid anchored at the latest transaction date (or today)
  const { weeks, maxSpend, activeDays } = useMemo(() => {
    if (verifiedExpenses.length === 0) {
      return { weeks: [] as DayCell[][], maxSpend: 0, activeDays: 0 };
    }
    const dayMap = new Map<string, { total: number; count: number; txs: Transaction[] }>();
    let latestDate = new Date();
    let maxD = "";
    for (const t of verifiedExpenses) {
      const iso = t.date.slice(0, 10);
      if (iso > maxD) maxD = iso;
      const entry = dayMap.get(iso) || { total: 0, count: 0, txs: [] };
      entry.total += Math.abs(t.amount);
      entry.count += 1;
      entry.txs.push(t);
      dayMap.set(iso, entry);
    }
    if (maxD) latestDate = new Date(`${maxD}T00:00:00`);

    // Align end to Sunday of latestDate's week, and start 8 weeks earlier (Monday)
    const dow = (latestDate.getDay() + 6) % 7; // Mon=0..Sun=6
    const endSunday = new Date(latestDate);
    endSunday.setDate(latestDate.getDate() + (6 - dow));
    const startMonday = new Date(endSunday);
    startMonday.setDate(endSunday.getDate() - 55);

    const grid: DayCell[][] = [];
    let maxVal = 0;
    let active = 0;
    const cursor = new Date(startMonday);
    for (let w = 0; w < 8; w++) {
      const col: DayCell[] = [];
      for (let d = 0; d < 7; d++) {
        const iso = toIso(cursor);
        const found = dayMap.get(iso);
        const total = found ? found.total : 0;
        const count = found ? found.count : 0;
        if (total > maxVal) maxVal = total;
        if (count > 0) active += 1;
        col.push({ iso, total, count, txs: found ? found.txs : [] });
        cursor.setDate(cursor.getDate() + 1);
      }
      grid.push(col);
    }
    return { weeks: grid, maxSpend: maxVal, activeDays: active };
  }, [verifiedExpenses]);

  const getIntensityClass = (cell: DayCell) => {
    if (cell.count === 0) return "bg-[var(--surface-2)] border-[var(--border)]";
    const ratio = maxSpend > 0 ? cell.total / maxSpend : 0;
    if (ratio >= 0.75) return "bg-[#1D4ED8] border-[#1D4ED8] text-white";
    if (ratio >= 0.45) return "bg-[#3B82F6] border-[#3B82F6] text-white";
    if (ratio >= 0.2) return "bg-[#93C5FD] border-[#93C5FD] text-slate-900";
    return "bg-[#DBEAFE] border-[#BFDBFE] text-slate-800";
  };

  const dayLabels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const previewCell = hoveredDay || selectedDay;

  return (
    <section className="p-5 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <CalendarDays className="w-4 h-4 text-[var(--blue-primary)]" />
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">Your Spending Rhythm</h2>
            <p className="text-xs text-[var(--text-muted)]">
              8-week daily expense intensity ({currency}) · {activeDays} active spending day(s)
            </p>
          </div>
        </div>

        {/* Live Hover / Selected Readout */}
        <div className="text-xs text-[var(--text-secondary)] tabular-nums">
          {previewCell ? (
            <span>
              <strong className="text-[var(--text-primary)]">{formatDate(previewCell.iso)}</strong>:{" "}
              {previewCell.count > 0
                ? `${formatCurrency(previewCell.total, true, currency)} across ${previewCell.count} tx`
                : "No recorded expenses"}
            </span>
          ) : (
            <span className="text-[var(--text-muted)]">Hover or click any day to inspect activity</span>
          )}
        </div>
      </div>

      {weeks.length === 0 ? (
        <div className="py-8 text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] text-xs text-[var(--text-muted)]">
          Insufficient expense history to display your spending rhythm.
        </div>
      ) : (
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex items-start gap-2 overflow-x-auto pb-1">
            <div className="grid grid-rows-7 gap-1.5 text-[10px] text-[var(--text-muted)] pr-1 pt-0.5">
              {dayLabels.map((dl) => (
                <div key={dl} className="h-5 flex items-center">{dl}</div>
              ))}
            </div>
            <div className="flex gap-1.5">
              {weeks.map((week, wIdx) => (
                <div key={wIdx} className="grid grid-rows-7 gap-1.5">
                  {week.map((cell) => {
                    const isSel = selectedDay?.iso === cell.iso;
                    return (
                      <button
                        key={cell.iso}
                        type="button"
                        onMouseEnter={() => setHoveredDay(cell)}
                        onMouseLeave={() => setHoveredDay(null)}
                        onClick={() => setSelectedDay((prev) => (prev?.iso === cell.iso ? null : cell))}
                        title={`${cell.iso}: ${cell.count > 0 ? formatCurrency(cell.total, false, currency) : "No recorded expenses"}`}
                        className={`w-6 h-5 rounded-md border transition-transform cursor-pointer ${getIntensityClass(cell)} ${
                          isSel ? "ring-2 ring-[var(--text-primary)] scale-105" : "hover:scale-105"
                        }`}
                      />
                    );
                  })}
                </div>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-1.5 text-[10px] text-[var(--text-muted)] shrink-0">
            <span>Less</span>
            <span className="w-3.5 h-3.5 rounded bg-[var(--surface-2)] border border-[var(--border)]" />
            <span className="w-3.5 h-3.5 rounded bg-[#DBEAFE]" />
            <span className="w-3.5 h-3.5 rounded bg-[#93C5FD]" />
            <span className="w-3.5 h-3.5 rounded bg-[#3B82F6]" />
            <span className="w-3.5 h-3.5 rounded bg-[#1D4ED8]" />
            <span>More</span>
          </div>
        </div>
      )}

      {/* Selected Day Drill-Down */}
      <AnimatePresence>
        {selectedDay && (
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-2.5 text-xs"
          >
            <div className="flex items-center justify-between">
              <div className="font-semibold text-[var(--text-primary)]">
                {formatDate(selectedDay.iso)} · {selectedDay.count} transaction(s) · {formatCurrency(selectedDay.total, true, currency)}
              </div>
              <div className="flex items-center gap-2">
                {onDrillDownDate && selectedDay.count > 0 && (
                  <button
                    type="button"
                    onClick={() => onDrillDownDate({ startDate: selectedDay.iso, endDate: selectedDay.iso })}
                    className="text-[var(--blue-primary)] font-semibold hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    Open in Ledger <ArrowUpRight className="w-3 h-3" />
                  </button>
                )}
                <button type="button" onClick={() => setSelectedDay(null)} className="p-1 text-[var(--text-muted)] cursor-pointer">
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            {selectedDay.txs.length === 0 ? (
              <p className="text-[var(--text-muted)]">No verified expenses recorded on this date.</p>
            ) : (
              <div className="divide-y divide-[var(--border)]">
                {selectedDay.txs.map((t) => (
                  <div key={t.id} className="py-1.5 flex justify-between gap-2">
                    <span className="font-medium truncate">{t.merchant || t.description} <span className="text-[var(--text-muted)]">· {t.category}</span></span>
                    <span className="font-semibold tabular-nums shrink-0">{formatCurrency(Math.abs(t.amount), true, t.currency || currency)}</span>
                  </div>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
};
