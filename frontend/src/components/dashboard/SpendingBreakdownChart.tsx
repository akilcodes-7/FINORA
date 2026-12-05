"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { formatCurrency } from "@/lib/utils";

export type BreakdownDimension = "category" | "merchant" | "payment_method";

export interface BreakdownSelection {
  dimension: BreakdownDimension;
  name: string;
  amount: number;
  percentage: number;
  count: number;
}

interface BreakdownItem {
  name: string;
  amount: number;
  count: number;
}

interface SpendingBreakdownChartProps {
  currency: string;
  categories: BreakdownItem[];
  merchants: BreakdownItem[];
  paymentRails: BreakdownItem[];
  selectedItem: BreakdownSelection | null;
  onSelectItem: (sel: BreakdownSelection | null) => void;
  isLoading?: boolean;
}

const SLICE_COLORS = [
  "#2563EB",
  "#0D9488",
  "#F43F5E",
  "#F59E0B",
  "#6366F1",
  "#0EA5E9",
  "#64748B",
  "#94A3B8",
];

interface CustomSliceTooltipProps {
  active?: boolean;
  payload?: Array<{ payload: { name: string; amount: number; count: number; percentage: number } }>;
  currency: string;
}

const CustomSliceTooltip: React.FC<CustomSliceTooltipProps> = ({ active, payload, currency }) => {
  if (!active || !payload || payload.length === 0) return null;
  const s = payload[0].payload;
  return (
    <div className="rounded-xl bg-[#0F172A] text-white border border-slate-700/80 shadow-xl px-3 py-2 text-xs space-y-0.5">
      <div className="font-semibold text-slate-200">{s.name}</div>
      <div className="font-bold tabular-nums text-white">{formatCurrency(s.amount, true, currency)}</div>
      <div className="text-[11px] text-slate-300 tabular-nums">
        {s.percentage.toFixed(1)}% · {s.count} tx
      </div>
    </div>
  );
};

export const SpendingBreakdownChart: React.FC<SpendingBreakdownChartProps> = ({
  currency,
  categories,
  merchants,
  paymentRails,
  selectedItem,
  onSelectItem,
  isLoading = false,
}) => {
  const [dimension, setDimension] = useState<BreakdownDimension>("category");
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [showAll, setShowAll] = useState(false);

  const rawList = useMemo(() => {
    const src =
      dimension === "category"
        ? categories
        : dimension === "merchant"
        ? merchants
        : paymentRails;
    return src.filter((x) => x.amount > 0).sort((a, b) => b.amount - a.amount);
  }, [dimension, categories, merchants, paymentRails]);

  const totalSpend = useMemo(() => rawList.reduce((s, x) => s + x.amount, 0), [rawList]);

  const displaySlices = useMemo(() => {
    const base: Array<BreakdownItem & { isGrouped: boolean }> =
      !showAll && rawList.length > 6
        ? [
            ...rawList.slice(0, 5).map((x) => ({ ...x, isGrouped: false })),
            {
              name: `Other (${rawList.length - 5})`,
              amount: rawList.slice(5).reduce((s, x) => s + x.amount, 0),
              count: rawList.slice(5).reduce((s, x) => s + x.count, 0),
              isGrouped: true,
            },
          ]
        : rawList.map((x) => ({ ...x, isGrouped: false }));

    return base.map((x, idx) => ({
      ...x,
      percentage: totalSpend > 0 ? (x.amount / totalSpend) * 100 : 0,
      color: SLICE_COLORS[idx % SLICE_COLORS.length],
    }));
  }, [rawList, showAll, totalSpend]);

  const activeSelection =
    hoverIndex !== null
      ? displaySlices[hoverIndex]
      : selectedItem && selectedItem.dimension === dimension
      ? displaySlices.find((s) => s.name === selectedItem.name) || null
      : null;

  const handleClick = (s: (typeof displaySlices)[number]) => {
    if (s.isGrouped) {
      setShowAll(true);
      return;
    }
    if (selectedItem?.dimension === dimension && selectedItem?.name === s.name) {
      onSelectItem(null);
    } else {
      onSelectItem({
        dimension,
        name: s.name,
        amount: s.amount,
        percentage: s.percentage,
        count: s.count,
      });
    }
  };

  return (
    <div className="p-5 sm:p-6 rounded-2xl bg-[var(--surface)] border border-[var(--border)] flex flex-col justify-between h-full min-h-[420px]">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">Spending Breakdown</h2>
          <p className="text-xs text-[var(--text-muted)]">
            Click a segment to inspect {dimension === "category" ? "category" : dimension === "merchant" ? "merchant" : "payment method"} details
          </p>
        </div>

        <div className="inline-flex rounded-lg bg-[var(--surface-2)] p-0.5 border border-[var(--border)] text-[11px]">
          {(
            [
              { id: "category", label: "Category" },
              { id: "merchant", label: "Merchant" },
              { id: "payment_method", label: "Payment Method" },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setDimension(tab.id);
                setHoverIndex(null);
                setShowAll(false);
                onSelectItem(null);
              }}
              className={`px-2.5 py-1 rounded-md font-semibold cursor-pointer transition-colors ${
                dimension === tab.id
                  ? "bg-[var(--surface)] text-[var(--text-primary)] shadow-xs"
                  : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={dimension}
          initial={{ opacity: 0 }}
          animate={{ opacity: isLoading ? 0.55 : 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="flex-1 my-4 flex items-center"
        >
          {displaySlices.length === 0 && !isLoading ? (
            <div className="w-full h-60 flex items-center justify-center text-center rounded-xl bg-[var(--surface-2)] border border-dashed border-[var(--border)] px-6 text-xs text-[var(--text-muted)]">
              No verified expenses found for this period.
            </div>
          ) : (
            <div className="w-full grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
              {/* Left: Non-overlapping Donut */}
              <div className="md:col-span-5 relative h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={displaySlices}
                      dataKey="amount"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={62}
                      outerRadius={92}
                      paddingAngle={2}
                      onMouseEnter={(_, idx) => setHoverIndex(idx)}
                      onMouseLeave={() => setHoverIndex(null)}
                      onClick={(_, idx) => {
                        const slice = displaySlices[idx];
                        if (slice) handleClick(slice);
                      }}
                      className="cursor-pointer outline-none"
                    >
                      {displaySlices.map((s, idx) => {
                        const isHighlighted =
                          hoverIndex === idx ||
                          (selectedItem?.dimension === dimension && selectedItem?.name === s.name);
                        return (
                          <Cell
                            key={s.name}
                            fill={s.color}
                            stroke={isHighlighted ? "var(--surface)" : "transparent"}
                            strokeWidth={isHighlighted ? 3 : 0}
                            opacity={hoverIndex !== null || selectedItem ? (isHighlighted ? 1 : 0.45) : 0.92}
                          />
                        );
                      })}
                    </Pie>
                    <Tooltip content={<CustomSliceTooltip currency={currency} />} />
                  </PieChart>
                </ResponsiveContainer>

                <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none px-7 text-center">
                  <span className="text-[11px] font-medium text-[var(--text-muted)] truncate max-w-[105px]">
                    {activeSelection ? activeSelection.name : "Total Spend"}
                  </span>
                  <span className="text-sm font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                    {formatCurrency(activeSelection ? activeSelection.amount : totalSpend, false, currency)}
                  </span>
                  {activeSelection && (
                    <span className="text-[11px] font-semibold text-[var(--blue-primary)] tabular-nums">
                      {activeSelection.percentage.toFixed(1)}% · {activeSelection.count} tx
                    </span>
                  )}
                </div>
              </div>

              {/* Right: Clean Ranked Legend */}
              <div className="md:col-span-7 divide-y divide-[var(--border)]">
                {displaySlices.map((s, idx) => {
                  const isSel =
                    hoverIndex === idx ||
                    (selectedItem?.dimension === dimension && selectedItem?.name === s.name);
                  return (
                    <button
                      key={s.name}
                      type="button"
                      onMouseEnter={() => setHoverIndex(idx)}
                      onMouseLeave={() => setHoverIndex(null)}
                      onClick={() => handleClick(s)}
                      className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 text-left text-xs cursor-pointer transition-colors ${
                        isSel ? "bg-[var(--blue-light)]/70" : "hover:bg-[var(--surface-2)]/60"
                      }`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
                        <span className={`truncate ${isSel ? "font-semibold text-[var(--blue-primary)]" : "font-medium text-[var(--text-secondary)]"}`}>
                          {s.name}
                        </span>
                        <span className="text-[10px] text-[var(--text-muted)] shrink-0">({s.count})</span>
                      </div>
                      <div className="flex items-center gap-2.5 shrink-0 tabular-nums">
                        <span className="font-semibold text-[var(--text-primary)]">{formatCurrency(s.amount, false, currency)}</span>
                        <span className="text-[11px] text-[var(--text-muted)] w-11 text-right">{s.percentage.toFixed(1)}%</span>
                      </div>
                    </button>
                  );
                })}
                {rawList.length > 6 && (
                  <button
                    type="button"
                    onClick={() => setShowAll((v) => !v)}
                    className="w-full text-left text-[11px] font-semibold text-[var(--blue-primary)] hover:underline px-2.5 pt-2 cursor-pointer"
                  >
                    {showAll
                      ? "Show top 5"
                      : `View all ${rawList.length} ${dimension === "category" ? "categories" : dimension === "merchant" ? "merchants" : "methods"}`}
                  </button>
                )}
              </div>
            </div>
          )}
        </motion.div>
      </AnimatePresence>

      <div className="pt-3 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-muted)]">
        <span>
          Total: <strong className="text-[var(--text-primary)] tabular-nums">{formatCurrency(totalSpend, true, currency)}</strong>
        </span>
        {selectedItem && (
          <button
            type="button"
            onClick={() => onSelectItem(null)}
            className="text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer"
          >
            Clear selection
          </button>
        )}
      </div>
    </div>
  );
};
