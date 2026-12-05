"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Store, Search, Repeat, Calendar } from "lucide-react";
import { finoraApi } from "@/lib/api";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency } from "@/lib/utils";

export const MerchantIntelligenceView: React.FC<{ defaultCurrency?: string }> = ({
  defaultCurrency = "INR",
}) => {
  const [search, setSearch] = useState("");
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [merchants, setMerchants] = useState<any[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [selectedDetail, setSelectedDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      try {
        const res = await finoraApi.getMerchantSummaries({ search: search.trim() || undefined, limit: 60 });
        if (!cancelled) setMerchants(res.items || []);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [search]);

  const openMerchant = async (name: string, ccy: string) => {
    setDetailLoading(true);
    try {
      const d = await finoraApi.getMerchantDetail(name, ccy);
      setSelectedDetail(d);
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <motion.div variants={containerVariants} initial="hidden" animate="visible" className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      <motion.div variants={cardVariants} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">Merchant Intelligence</h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            SQL-aggregated merchant directory, spend frequency, averages, and recurring evidence
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search merchant directory..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-xs"
          />
        </div>
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[11px] uppercase text-[var(--text-muted)]">
                <tr>
                  <th className="py-3 px-4">Merchant</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4 text-right">Freq</th>
                  <th className="py-3 px-4 text-right">Avg Spend</th>
                  <th className="py-3 px-4 text-right">Net Spend</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {loading ? (
                  <tr><td colSpan={5} className="py-10 text-center text-[var(--text-muted)]">Loading merchants...</td></tr>
                ) : merchants.length === 0 ? (
                  <tr><td colSpan={5} className="py-10 text-center text-[var(--text-muted)]">No merchants found.</td></tr>
                ) : merchants.map((m) => {
                  const avg = m.transaction_count > 0 ? m.net_spend / m.transaction_count : 0;
                  return (
                    <tr
                      key={`${m.merchant}-${m.currency}`}
                      onClick={() => void openMerchant(m.merchant, m.currency)}
                      className="hover:bg-[var(--surface-hover)] cursor-pointer"
                    >
                      <td className="py-3 px-4 font-semibold text-[var(--text-primary)] flex items-center gap-2">
                        <Store className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                        <span>{m.merchant}</span>
                        {m.is_recurring && <Repeat className="w-3 h-3 text-[var(--blue-primary)]" />}
                      </td>
                      <td className="py-3 px-4 text-[var(--text-secondary)]">{m.primary_category || "—"}</td>
                      <td className="py-3 px-4 text-right tabular-nums">{m.transaction_count}</td>
                      <td className="py-3 px-4 text-right tabular-nums">{formatCurrency(avg, true, m.currency || defaultCurrency)}</td>
                      <td className="py-3 px-4 text-right font-bold tabular-nums">{formatCurrency(m.net_spend, true, m.currency || defaultCurrency)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-5 card p-5 space-y-4">
          {detailLoading ? (
            <div className="text-xs text-[var(--text-muted)]">Loading merchant profile...</div>
          ) : !selectedDetail ? (
            <div className="h-48 flex flex-col items-center justify-center text-center text-xs text-[var(--text-muted)]">
              <Store className="w-6 h-6 mb-2" />
              Select a merchant from the directory to inspect first/latest dates, recurring status, and history.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-[var(--text-primary)]">{selectedDetail.merchant}</h3>
                  <p className="text-xs text-[var(--text-muted)]">{selectedDetail.total_count} total transactions</p>
                </div>
                {selectedDetail.is_recurring && (
                  <span className="px-2.5 py-1 rounded-full bg-[var(--blue-tint)] text-[var(--blue-primary)] text-[11px] font-bold">
                    Recurring Evidence
                  </span>
                )}
              </div>

              {Object.entries(selectedDetail.by_currency || {}).map(([ccy, stats]) => {
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                const st = stats as any;
                return (
                  <div key={ccy} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs space-y-1">
                    <div className="flex justify-between font-bold">
                      <span>Net Spend ({ccy})</span>
                      <span>{formatCurrency(st.net_spend, true, ccy)}</span>
                    </div>
                    <div className="flex justify-between text-[var(--text-muted)] text-[11px]">
                      <span className="flex items-center gap-1"><Calendar className="w-3 h-3" /> First: {st.first_seen || "—"}</span>
                      <span>Latest: {st.last_seen || "—"}</span>
                    </div>
                  </div>
                );
              })}

              <div className="space-y-1.5">
                <div className="text-xs font-bold text-[var(--text-primary)]">Recent Transactions</div>
                <div className="space-y-1 max-h-60 overflow-y-auto text-xs">
                  {(selectedDetail.recent_transactions || []).map((rt: { id: number; transaction_date: string; description: string; amount: number; currency: string }) => (
                    <div key={rt.id} className="p-2 rounded-lg bg-[var(--surface-2)] flex justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate font-medium">{rt.description}</div>
                        <div className="text-[10px] text-[var(--text-muted)]">{rt.transaction_date}</div>
                      </div>
                      <span className="font-bold tabular-nums shrink-0">{formatCurrency(rt.amount, true, rt.currency)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
};
