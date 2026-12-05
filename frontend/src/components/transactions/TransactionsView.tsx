"use client";

import React, { useEffect, useMemo, useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  ArrowUpRight,
  ArrowDownLeft,
  Download,
  Upload,
  Plus,
  X,
  Columns3,
  CheckSquare,
  AlertTriangle,
  Sparkles,
  BarChart3,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
} from "lucide-react";
import type { Account, RecurringPayment, Transaction } from "@/types/finance";
import { finoraApi } from "@/lib/api";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency, formatDate } from "@/lib/utils";
import { StatusBadge } from "@/components/common/StatusBadge";

export interface TransactionInitialFilter {
  category?: string;
  merchant?: string;
  startDate?: string;
  endDate?: string;
  reviewOnly?: boolean;
}

interface TransactionsViewProps {
  transactions: Transaction[];
  accounts?: Account[];
  recurring?: RecurringPayment[];
  initialFilter?: TransactionInitialFilter | null;
  onOpenAddTransaction: () => void;
  onOpenImportCsv?: () => void;
  onDataUpdated?: () => Promise<void> | void;
}

type ColumnKey =
  | "date"
  | "merchant"
  | "description"
  | "category"
  | "subcategory"
  | "type"
  | "amount"
  | "currency"
  | "paymentMethod"
  | "account"
  | "classificationSource"
  | "reviewStatus";

const ALL_COLUMNS: Array<{ key: ColumnKey; label: string; defaultVisible: boolean }> = [
  { key: "date", label: "Date", defaultVisible: true },
  { key: "merchant", label: "Merchant", defaultVisible: true },
  { key: "description", label: "Description", defaultVisible: true },
  { key: "category", label: "Category", defaultVisible: true },
  { key: "subcategory", label: "Subcategory", defaultVisible: false },
  { key: "type", label: "Type", defaultVisible: true },
  { key: "amount", label: "Amount", defaultVisible: true },
  { key: "currency", label: "Currency", defaultVisible: true },
  { key: "paymentMethod", label: "Payment Rail", defaultVisible: true },
  { key: "account", label: "Account", defaultVisible: false },
  { key: "classificationSource", label: "Source", defaultVisible: true },
  { key: "reviewStatus", label: "Confidence / Review", defaultVisible: true },
];

interface SavedFilterView {
  id: string;
  name: string;
  search: string;
  filterType: string;
  category: string;
  reviewOnly: boolean;
  startDate: string;
  endDate: string;
}

const SAVED_VIEWS_KEY = "finora_tx_saved_views_v1";

export const TransactionsView: React.FC<TransactionsViewProps> = ({
  transactions: fallbackTxs,
  accounts = [],
  recurring = [],
  initialFilter = null,
  onOpenAddTransaction,
  onOpenImportCsv,
  onDataUpdated,
}) => {
  // Server-side query state
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [serverItems, setServerItems] = useState<Transaction[]>([]);
  const [serverTotal, setServerTotal] = useState(0);
  const [serverPages, setServerPages] = useState(1);
  const [loadingPage, setLoadingPage] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);

  // Filters & sorting
  const [search, setSearch] = useState(initialFilter?.merchant || "");
  const [filterType, setFilterType] = useState<"all" | "income" | "expense" | "transfer" | "refund">("all");
  const [selectedCategory, setSelectedCategory] = useState<string>(initialFilter?.category || "all");
  const [selectedSubcategory, setSelectedSubcategory] = useState<string>("all");
  const [selectedRail, setSelectedRail] = useState<string>("all");
  const [selectedAccount, setSelectedAccount] = useState<string>("all");
  const [selectedCurrency, setSelectedCurrency] = useState<string>("all");
  const [reviewOnly, setReviewOnly] = useState<boolean>(Boolean(initialFilter?.reviewOnly));
  const [startDate, setStartDate] = useState<string>(initialFilter?.startDate || "");
  const [endDate, setEndDate] = useState<string>(initialFilter?.endDate || "");
  const [minAmount, setMinAmount] = useState<string>("");
  const [maxAmount, setMaxAmount] = useState<string>("");
  const [sortCol, setSortCol] = useState<"transaction_date" | "amount" | "merchant" | "category" | "transaction_type">("transaction_date");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");

  // Columns config
  const [columnOrder, setColumnOrder] = useState<ColumnKey[]>(ALL_COLUMNS.map((c) => c.key));
  const [visibleCols, setVisibleCols] = useState<Record<ColumnKey, boolean>>(() =>
    Object.fromEntries(ALL_COLUMNS.map((c) => [c.key, c.defaultVisible])) as Record<ColumnKey, boolean>
  );
  const [showColPicker, setShowColPicker] = useState(false);

  // Summary & analytical data (SQL-aggregated)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [summaryData, setSummaryData] = useState<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [merchantTop, setMerchantTop] = useState<any[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [railBreakdown, setRailBreakdown] = useState<any[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [cfTrends, setCfTrends] = useState<any[]>([]);
  const [showAnalytics, setShowAnalytics] = useState(true);

  // Selection & bulk correction
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkCategory, setBulkCategory] = useState("");
  const [bulkSubcategory, setBulkSubcategory] = useState("");
  const [bulkSaving, setBulkSaving] = useState(false);

  // Detail drawer + intelligence
  const [selectedTx, setSelectedTx] = useState<Transaction | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [txIntel, setTxIntel] = useState<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [relatedMerchantInfo, setRelatedMerchantInfo] = useState<any>(null);
  const [loadingIntel, setLoadingIntel] = useState(false);
  const [corrMerchant, setCorrMerchant] = useState("");
  const [corrCategory, setCorrCategory] = useState("");
  const [corrSubcategory, setCorrSubcategory] = useState("");
  const [corrIsBusiness, setCorrIsBusiness] = useState(false);
  const [corrApplyHistorical, setCorrApplyHistorical] = useState(false);
  const [savingCorrection, setSavingCorrection] = useState(false);

  // Saved views
  const [savedViews, setSavedViews] = useState<SavedFilterView[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = localStorage.getItem(SAVED_VIEWS_KEY);
      return raw ? (JSON.parse(raw) as SavedFilterView[]) : [];
    } catch {
      return [];
    }
  });
  const [newViewName, setNewViewName] = useState("");

  useEffect(() => {
    if (initialFilter) {
      if (initialFilter.category) setSelectedCategory(initialFilter.category);
      if (initialFilter.merchant) setSearch(initialFilter.merchant);
      if (initialFilter.startDate) setStartDate(initialFilter.startDate);
      if (initialFilter.endDate) setEndDate(initialFilter.endDate);
      if (typeof initialFilter.reviewOnly === "boolean") setReviewOnly(initialFilter.reviewOnly);
      setPage(1);
    }
  }, [initialFilter]);

  const loadServerData = useCallback(async () => {
    setLoadingPage(true);
    setPageError(null);
    try {
      const txTypeParam =
        filterType === "income" || filterType === "expense" ? filterType : undefined;
      const ccyFilter = selectedCurrency !== "all" ? selectedCurrency : undefined;

      const [pageRes, sumRes, mRes, railRes, cfRes] = await Promise.all([
        finoraApi.getTransactionsPage({
          page,
          pageSize,
          category: selectedCategory !== "all" ? selectedCategory : undefined,
          transactionType: txTypeParam,
          search: search.trim() || undefined,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
          sort: sortCol,
          order: sortOrder,
        }),
        finoraApi.getTransactionsSummary({
          currency: ccyFilter,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
        }),
        finoraApi.getMerchantSummaries({
          currency: ccyFilter,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
          limit: 8,
        }),
        finoraApi.getPaymentRails({
          currency: ccyFilter,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
        }),
        finoraApi.getCashFlowIntelligence({
          groupBy: "month",
          currency: ccyFilter,
          startDate: startDate || undefined,
          endDate: endDate || undefined,
        }).catch(() => null),
      ]);

      setServerItems(pageRes.items);
      setServerTotal(pageRes.total);
      setServerPages(pageRes.pages);
      setSummaryData(sumRes);
      setMerchantTop(mRes.items || []);
      setRailBreakdown(railRes.items || []);
      setCfTrends(cfRes?.series || []);
    } catch (err) {
      setPageError(err instanceof Error ? err.message : "Failed to load transactions.");
    } finally {
      setLoadingPage(false);
    }
  }, [page, pageSize, selectedCategory, filterType, search, startDate, endDate, sortCol, sortOrder, selectedCurrency]);

  useEffect(() => {
    void loadServerData();
  }, [loadServerData]);

  // Client-side refinements on current server page for fine-grained fields
  const visibleRows = useMemo(() => {
    const minA = minAmount !== "" ? Number(minAmount) : null;
    const maxA = maxAmount !== "" ? Number(maxAmount) : null;
    return serverItems.filter((tx) => {
      if (filterType === "transfer" && !tx.isTransfer) return false;
      if (filterType === "refund" && !tx.isRefund) return false;
      if (selectedSubcategory !== "all" && (tx.subcategory || "") !== selectedSubcategory) return false;
      if (selectedRail !== "all" && (tx.paymentMethod || "Unspecified") !== selectedRail) return false;
      if (selectedAccount !== "all" && tx.account !== selectedAccount) return false;
      if (selectedCurrency !== "all" && (tx.currency || "INR") !== selectedCurrency) return false;
      if (reviewOnly && !tx.reviewRequired && tx.classificationStatus !== "NEEDS_REVIEW") return false;
      if (minA !== null && Math.abs(tx.amount) < minA) return false;
      if (maxA !== null && Math.abs(tx.amount) > maxA) return false;
      return true;
    });
  }, [
    serverItems,
    filterType,
    selectedSubcategory,
    selectedRail,
    selectedAccount,
    selectedCurrency,
    reviewOnly,
    minAmount,
    maxAmount,
  ]);

  const categories = useMemo(() => {
    const s = new Set<string>();
    fallbackTxs.forEach((t) => s.add(t.category));
    serverItems.forEach((t) => s.add(t.category));
    return Array.from(s).sort();
  }, [fallbackTxs, serverItems]);

  const subcategories = useMemo(() => {
    const s = new Set<string>();
    serverItems.forEach((t) => {
      if (t.subcategory) s.add(t.subcategory);
    });
    return Array.from(s).sort();
  }, [serverItems]);

  const rails = useMemo(() => {
    const s = new Set<string>();
    serverItems.forEach((t) => s.add(t.paymentMethod || "Unspecified"));
    return Array.from(s).sort();
  }, [serverItems]);

  const currencies = useMemo(() => {
    const s = new Set<string>(summaryData?.currencies || []);
    serverItems.forEach((t) => {
      if (t.currency) s.add(t.currency);
    });
    return Array.from(s).sort();
  }, [summaryData, serverItems]);

  const activeSummaryCurrency =
    selectedCurrency !== "all"
      ? selectedCurrency
      : summaryData?.currencies?.[0] || currencies[0] || "INR";
  const activeSummary =
    summaryData?.summary ||
    (summaryData?.by_currency ? summaryData.by_currency[activeSummaryCurrency] : null);

  const openDetail = async (tx: Transaction) => {
    setSelectedTx(tx);
    setCorrMerchant(tx.merchant);
    setCorrCategory(tx.category);
    setCorrSubcategory(tx.subcategory || "");
    setCorrIsBusiness(Boolean(tx.isBusiness));
    setCorrApplyHistorical(false);
    setTxIntel(null);
    setRelatedMerchantInfo(null);
    setLoadingIntel(true);
    try {
      const [intel, mInfo] = await Promise.all([
        finoraApi.getTransactionIntelligence(tx.id).catch(() => null),
        tx.merchant
          ? finoraApi.getMerchantDetail(tx.merchant, tx.currency).catch(() => null)
          : Promise.resolve(null),
      ]);
      setTxIntel(intel);
      setRelatedMerchantInfo(mInfo);
    } finally {
      setLoadingIntel(false);
    }
  };

  const handleSaveCorrection = async (aiAction?: "confirm" | "reject", confirmDirection?: "INCOME" | "EXPENSE" | "TRANSFER" | "REFUND") => {
    if (!selectedTx || !corrCategory.trim()) return;
    setSavingCorrection(true);
    try {
      await finoraApi.correctTransaction(selectedTx.id, {
        clean_merchant: corrMerchant.trim() || null,
        category: corrCategory.trim(),
        subcategory: corrSubcategory.trim() || null,
        is_business: corrIsBusiness,
        ai_action: aiAction,
        confirm_direction: confirmDirection,
        apply_to_historical: corrApplyHistorical,
      });
      await loadServerData();
      if (onDataUpdated) await onDataUpdated();
      const refreshedIntel = await finoraApi.getTransactionIntelligence(selectedTx.id).catch(() => null);
      setTxIntel(refreshedIntel);
    } finally {
      setSavingCorrection(false);
    }
  };

  const handleBulkCorrect = async () => {
    if (selectedIds.length === 0 || !bulkCategory.trim()) return;
    setBulkSaving(true);
    try {
      await finoraApi.bulkCorrectTransactions({
        transaction_ids: selectedIds,
        category: bulkCategory.trim(),
        subcategory: bulkSubcategory.trim() || null,
      });
      setSelectedIds([]);
      setBulkCategory("");
      setBulkSubcategory("");
      await loadServerData();
      if (onDataUpdated) await onDataUpdated();
    } finally {
      setBulkSaving(false);
    }
  };

  const handleClearFilters = () => {
    setSearch("");
    setFilterType("all");
    setSelectedCategory("all");
    setSelectedSubcategory("all");
    setSelectedRail("all");
    setSelectedAccount("all");
    setSelectedCurrency("all");
    setReviewOnly(false);
    setStartDate("");
    setEndDate("");
    setMinAmount("");
    setMaxAmount("");
    setPage(1);
  };

  const handleSaveView = () => {
    if (!newViewName.trim()) return;
    const next: SavedFilterView[] = [
      ...savedViews,
      {
        id: String(Date.now()),
        name: newViewName.trim(),
        search,
        filterType,
        category: selectedCategory,
        reviewOnly,
        startDate,
        endDate,
      },
    ];
    setSavedViews(next);
    setNewViewName("");
    try {
      localStorage.setItem(SAVED_VIEWS_KEY, JSON.stringify(next));
    } catch {
      // ignore storage quota errors
    }
  };

  const handleApplySavedView = (v: SavedFilterView) => {
    setSearch(v.search);
    setFilterType(v.filterType as typeof filterType);
    setSelectedCategory(v.category);
    setReviewOnly(v.reviewOnly);
    setStartDate(v.startDate);
    setEndDate(v.endDate);
    setPage(1);
  };

  const handleExportCsv = () => {
    const headers = [
      "ID",
      "Date",
      "Merchant",
      "Description",
      "Category",
      "Subcategory",
      "Type",
      "Amount",
      "Currency",
      "Payment Rail",
      "Account",
      "Classification Source",
      "Review Required",
    ];
    const rows = visibleRows.map((t) => [
      t.id,
      t.date,
      `"${(t.merchant || "").replace(/"/g, '""')}"`,
      `"${(t.description || "").replace(/"/g, '""')}"`,
      `"${(t.category || "").replace(/"/g, '""')}"`,
      `"${(t.subcategory || "").replace(/"/g, '""')}"`,
      t.classificationStatus || t.type,
      t.amount,
      t.currency || "INR",
      t.paymentMethod || "",
      `"${(t.account || "").replace(/"/g, '""')}"`,
      t.classificationSource || "",
      t.reviewRequired ? "Yes" : "No",
    ]);
    const csv = "data:text/csv;charset=utf-8," + [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    const link = document.createElement("a");
    link.setAttribute("href", encodeURI(csv));
    link.setAttribute("download", `finora_transactions_p${page}_${new Date().toISOString().split("T")[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const moveColumn = (key: ColumnKey, dir: -1 | 1) => {
    setColumnOrder((prev) => {
      const idx = prev.indexOf(key);
      if (idx < 0 || idx + dir < 0 || idx + dir >= prev.length) return prev;
      const copy = [...prev];
      const [item] = copy.splice(idx, 1);
      copy.splice(idx + dir, 0, item);
      return copy;
    });
  };

  const orderedVisibleColumns = columnOrder.filter((k) => visibleCols[k]);

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div variants={cardVariants} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Transaction Intelligence Workspace
          </h1>
          <p className="text-xs sm:text-sm text-[var(--text-secondary)] mt-1">
            Server-paginated ledger · Showing {visibleRows.length} on page {page} ({serverTotal} total matching entries)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowAnalytics((v) => !v)}
            className="px-3 py-2 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] cursor-pointer flex items-center gap-1.5"
          >
            <BarChart3 className="w-3.5 h-3.5" /> {showAnalytics ? "Hide Analysis" : "Show Analysis"}
          </button>
          {onOpenImportCsv && (
            <button
              type="button"
              onClick={onOpenImportCsv}
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] cursor-pointer flex items-center gap-1.5"
            >
              <Upload className="w-3.5 h-3.5" /> Import CSV
            </button>
          )}
          <button
            type="button"
            onClick={handleExportCsv}
            className="px-3 py-2 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] cursor-pointer flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={onOpenAddTransaction}
            className="px-4 py-2 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-xs font-semibold text-white cursor-pointer flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-3.5 h-3.5" /> Add Transaction
          </button>
        </div>
      </motion.div>

      {/* A. SQL-Aggregated Summary Cards */}
      <motion.div variants={cardVariants} className="space-y-2">
        {summaryData?.mixed_currency && selectedCurrency === "all" && (
          <div className="px-3.5 py-2 rounded-xl bg-[var(--warning-bg)] text-[var(--warning-text)] text-xs font-medium flex items-center justify-between">
            <span>
              Multiple currencies present ({(summaryData.currencies || []).join(", ")}). Summary cards below show <strong>{activeSummaryCurrency}</strong> only — filter by currency to switch.
            </span>
          </div>
        )}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {[
            { label: "Total Txns", val: String(summaryData?.total_count ?? serverTotal), isText: true },
            { label: `Income (${activeSummaryCurrency})`, val: activeSummary ? formatCurrency(activeSummary.income_total, false, activeSummaryCurrency) : "—", cls: "text-[var(--success)]" },
            { label: `Net Expenses (${activeSummaryCurrency})`, val: activeSummary ? formatCurrency(activeSummary.net_expense_total, false, activeSummaryCurrency) : "—" },
            { label: `Net Cash Flow`, val: activeSummary ? formatCurrency(activeSummary.net_cash_flow, false, activeSummaryCurrency) : "—", cls: activeSummary && activeSummary.net_cash_flow >= 0 ? "text-[var(--success)]" : "text-[var(--danger)]" },
            { label: `Refunds`, val: activeSummary ? formatCurrency(activeSummary.refund_total, false, activeSummaryCurrency) : "—" },
            { label: `Transfers`, val: activeSummary ? formatCurrency(activeSummary.transfer_total, false, activeSummaryCurrency) : "—" },
            { label: "Needs Review", val: String(summaryData?.needs_review_count ?? 0), cls: (summaryData?.needs_review_count ?? 0) > 0 ? "text-[var(--warning)]" : "" },
          ].map((c) => (
            <div key={c.label} className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] shadow-xs">
              <div className="text-[11px] font-medium text-[var(--text-muted)] truncate">{c.label}</div>
              <div className={`text-base font-extrabold tabular-nums mt-1 ${c.cls || "text-[var(--text-primary)]"}`}>
                {c.val}
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* D. Analytical Section (Collapsible) */}
      {showAnalytics && (
        <motion.div variants={cardVariants} className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Category & Rail */}
          <div className="p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
            <div className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Top Categories &amp; Payment Rails ({activeSummaryCurrency})
            </div>
            <div className="space-y-1.5">
              {(summaryData?.category_breakdown || []).slice(0, 5).map((c: { category: string; net_expense: number; count: number; currency: string }) => (
                <button
                  key={`${c.category}-${c.currency}`}
                  type="button"
                  onClick={() => { setSelectedCategory(c.category); setPage(1); }}
                  className="w-full flex items-center justify-between text-xs px-2 py-1 rounded-lg hover:bg-[var(--surface-2)] cursor-pointer"
                >
                  <span className="font-medium text-[var(--text-primary)] truncate">{c.category} ({c.count})</span>
                  <span className="font-bold tabular-nums">{formatCurrency(c.net_expense, false, c.currency)}</span>
                </button>
              ))}
            </div>
            <div className="pt-2 border-t border-[var(--border)] space-y-1">
              <div className="text-[11px] font-semibold text-[var(--text-muted)]">Payment Rails</div>
              <div className="flex flex-wrap gap-1.5">
                {railBreakdown.slice(0, 6).map((r) => (
                  <button
                    key={`${r.payment_rail}-${r.currency}`}
                    type="button"
                    onClick={() => setSelectedRail(r.payment_rail)}
                    className="px-2 py-1 rounded-lg bg-[var(--surface-2)] text-[11px] font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                  >
                    {r.payment_rail}: {r.transaction_count}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Frequent Merchants */}
          <div className="p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
            <div className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Top &amp; Frequent Merchants
            </div>
            <div className="space-y-1.5">
              {merchantTop.slice(0, 6).map((m) => (
                <button
                  key={`${m.merchant}-${m.currency}`}
                  type="button"
                  onClick={() => { setSearch(m.merchant); setPage(1); }}
                  className="w-full flex items-center justify-between text-xs px-2 py-1 rounded-lg hover:bg-[var(--surface-2)] cursor-pointer"
                >
                  <span className="font-medium text-[var(--text-primary)] truncate">
                    {m.merchant} <span className="text-[var(--text-muted)]">({m.transaction_count} tx)</span>
                  </span>
                  <span className="font-bold tabular-nums">{formatCurrency(m.net_spend, false, m.currency)}</span>
                </button>
              ))}
              {merchantTop.length === 0 && (
                <div className="text-xs text-[var(--text-muted)]">No merchant data in current range.</div>
              )}
            </div>
          </div>

          {/* Recurring Candidates & Monthly Trend */}
          <div className="p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
            <div className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Confirmed Recurring &amp; Monthly Flow
            </div>
            <div className="space-y-1.5">
              {recurring.slice(0, 4).map((r) => (
                <div key={r.id} className="flex items-center justify-between text-xs px-2 py-1 rounded-lg bg-[var(--surface-2)]">
                  <span className="font-medium truncate">
                    {r.merchant}{" "}
                    <span className="text-[10px] text-[var(--blue-primary)] font-semibold">
                      ({r.frequency} · Confirmed)
                    </span>
                  </span>
                  <span className="font-bold tabular-nums">{formatCurrency(r.amount, false, activeSummaryCurrency)}</span>
                </div>
              ))}
              {recurring.length === 0 && (
                <div className="text-xs text-[var(--text-muted)]">No confirmed recurring commitments detected yet.</div>
              )}
            </div>
            {cfTrends.length > 0 && (
              <div className="pt-2 border-t border-[var(--border)] flex flex-wrap gap-2">
                {cfTrends.slice(-3).map((pt: { period: string; expenses: number; currency: string }) => (
                  <div key={pt.period} className="text-[11px] px-2 py-1 rounded-lg bg-[var(--surface-2)]">
                    <span className="text-[var(--text-muted)]">{pt.period}: </span>
                    <span className="font-bold tabular-nums">{formatCurrency(pt.expenses, false, pt.currency)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </motion.div>
      )}

      {/* B. Filters, Saved Views & Column Customizer */}
      <motion.div variants={cardVariants} className="p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search merchant, narration, or reference..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--blue-primary)]"
            />
          </div>

          <select
            value={filterType}
            onChange={(e) => { setFilterType(e.target.value as typeof filterType); setPage(1); }}
            className="px-2.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium"
          >
            <option value="all">All Types</option>
            <option value="income">Income</option>
            <option value="expense">Expense</option>
            <option value="transfer">Transfers</option>
            <option value="refund">Refunds</option>
          </select>

          <select
            value={selectedCategory}
            onChange={(e) => { setSelectedCategory(e.target.value); setPage(1); }}
            className="px-2.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium"
          >
            <option value="all">All Categories</option>
            {categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>

          <select
            value={selectedSubcategory}
            onChange={(e) => setSelectedSubcategory(e.target.value)}
            className="px-2.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium"
          >
            <option value="all">All Subcategories</option>
            {subcategories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>

          <select
            value={selectedRail}
            onChange={(e) => setSelectedRail(e.target.value)}
            className="px-2.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium"
          >
            <option value="all">All Rails</option>
            {rails.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>

          {currencies.length > 0 && (
            <select
              value={selectedCurrency}
              onChange={(e) => { setSelectedCurrency(e.target.value); setPage(1); }}
              className="px-2.5 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-medium"
            >
              <option value="all">All Currencies</option>
              {currencies.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          )}

          <button
            type="button"
            onClick={() => setReviewOnly((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border cursor-pointer ${reviewOnly
              ? "bg-[var(--warning-bg)] text-[var(--warning-text)] border-[var(--warning)]"
              : "bg-[var(--surface-2)] text-[var(--text-secondary)] border-[var(--border)]"
              }`}
          >
            Needs Review Only
          </button>

          <div className="relative">
            <button
              type="button"
              onClick={() => setShowColPicker((v) => !v)}
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] cursor-pointer flex items-center gap-1.5"
            >
              <Columns3 className="w-3.5 h-3.5" /> Columns
            </button>
            {showColPicker && (
              <div className="absolute right-0 mt-2 w-64 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] shadow-lg z-30 space-y-1.5">
                <div className="text-[11px] font-bold text-[var(--text-muted)] pb-1 border-b border-[var(--border)]">
                  Show / Reorder Columns
                </div>
                {columnOrder.map((key) => {
                  const meta = ALL_COLUMNS.find((c) => c.key === key)!;
                  return (
                    <div key={key} className="flex items-center justify-between text-xs">
                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={visibleCols[key]}
                          onChange={(e) => setVisibleCols((p) => ({ ...p, [key]: e.target.checked }))}
                        />
                        <span>{meta.label}</span>
                      </label>
                      <div className="flex gap-1">
                        <button type="button" onClick={() => moveColumn(key, -1)} className="px-1 text-[10px] bg-[var(--surface-2)] rounded">↑</button>
                        <button type="button" onClick={() => moveColumn(key, 1)} className="px-1 text-[10px] bg-[var(--surface-2)] rounded">↓</button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Date range, amount range, sort, saved views */}
        <div className="flex flex-wrap items-center gap-2.5 text-xs pt-2 border-t border-[var(--border)]">
          <input type="date" value={startDate} onChange={(e) => { setStartDate(e.target.value); setPage(1); }} className="px-2 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" aria-label="Start date" />
          <span className="text-[var(--text-muted)]">to</span>
          <input type="date" value={endDate} onChange={(e) => { setEndDate(e.target.value); setPage(1); }} className="px-2 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" aria-label="End date" />
          <input type="number" placeholder="Min amt" value={minAmount} onChange={(e) => setMinAmount(e.target.value)} className="w-24 px-2 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" />
          <input type="number" placeholder="Max amt" value={maxAmount} onChange={(e) => setMaxAmount(e.target.value)} className="w-24 px-2 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" />
          <select
            value={`${sortCol}:${sortOrder}`}
            onChange={(e) => {
              const [c, o] = e.target.value.split(":");
              setSortCol(c as typeof sortCol);
              setSortOrder(o as "asc" | "desc");
              setPage(1);
            }}
            className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] font-medium"
          >
            <option value="transaction_date:desc">Newest First</option>
            <option value="transaction_date:asc">Oldest First</option>
            <option value="amount:desc">Amount: High → Low</option>
            <option value="amount:asc">Amount: Low → High</option>
            <option value="merchant:asc">Merchant: A → Z</option>
            <option value="category:asc">Category: A → Z</option>
            <option value="transaction_type:asc">Type: A → Z</option>
          </select>

          {accounts.length > 0 && (
            <select
              value={selectedAccount}
              onChange={(e) => setSelectedAccount(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]"
            >
              <option value="all">All Accounts</option>
              {accounts.map((a) => <option key={a.id} value={a.name}>{a.name}</option>)}
            </select>
          )}

          <button type="button" onClick={handleClearFilters} className="px-2.5 py-1.5 rounded-lg text-[var(--blue-primary)] font-semibold hover:underline cursor-pointer">
            Clear All
          </button>

          <div className="ml-auto flex items-center gap-1.5">
            {savedViews.map((v) => (
              <button
                key={v.id}
                type="button"
                onClick={() => handleApplySavedView(v)}
                className="px-2 py-1 rounded-lg bg-[var(--blue-tint)] text-[var(--blue-primary)] text-[11px] font-semibold cursor-pointer flex items-center gap-1"
              >
                <Bookmark className="w-3 h-3" /> {v.name}
              </button>
            ))}
            <input
              type="text"
              placeholder="Save view..."
              value={newViewName}
              onChange={(e) => setNewViewName(e.target.value)}
              className="w-24 px-2 py-1 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-[11px]"
            />
            <button type="button" onClick={handleSaveView} className="px-2 py-1 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-[11px] font-semibold cursor-pointer">
              Save
            </button>
          </div>
        </div>
      </motion.div>

      {/* Bulk Correction Bar */}
      {selectedIds.length > 0 && (
        <div className="p-3.5 rounded-xl bg-[var(--blue-light)] border border-[var(--blue-primary)] flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs font-bold text-[var(--blue-primary)] flex items-center gap-2">
            <CheckSquare className="w-4 h-4" /> {selectedIds.length} transaction(s) selected
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              placeholder="New category..."
              value={bulkCategory}
              onChange={(e) => setBulkCategory(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs"
            />
            <input
              type="text"
              placeholder="Subcategory (optional)"
              value={bulkSubcategory}
              onChange={(e) => setBulkSubcategory(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs"
            />
            <button
              type="button"
              disabled={bulkSaving || !bulkCategory.trim()}
              onClick={() => void handleBulkCorrect()}
              className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              {bulkSaving ? "Applying..." : "Apply Bulk Correction"}
            </button>
            <button type="button" onClick={() => setSelectedIds([])} className="text-xs text-[var(--text-secondary)] cursor-pointer">
              Cancel
            </button>
          </div>
        </div>
      )}

      {pageError && (
        <div className="p-3 rounded-xl bg-[var(--danger-bg)] text-[var(--danger-text)] text-xs font-medium flex items-center justify-between">
          <span>{pageError}</span>
          <button type="button" onClick={() => void loadServerData()} className="underline font-semibold cursor-pointer flex items-center gap-1">
            <RefreshCw className="w-3 h-3" /> Retry
          </button>
        </div>
      )}

      {/* Configurable Table */}
      <motion.div variants={cardVariants} className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[var(--border)] bg-[var(--surface-2)] text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                <th className="py-3 px-3 w-8">
                  <input
                    type="checkbox"
                    aria-label="Select all visible rows"
                    checked={visibleRows.length > 0 && visibleRows.every((t) => selectedIds.includes(Number(t.id)))}
                    onChange={(e) => {
                      if (e.target.checked) setSelectedIds(visibleRows.map((t) => Number(t.id)));
                      else setSelectedIds([]);
                    }}
                  />
                </th>
                {orderedVisibleColumns.map((k) => {
                  const meta = ALL_COLUMNS.find((c) => c.key === k)!;
                  return (
                    <th key={k} className={`py-3 px-3 ${k === "amount" ? "text-right" : ""}`}>
                      {meta.label}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)] text-xs">
              {loadingPage ? (
                <tr>
                  <td colSpan={orderedVisibleColumns.length + 1} className="py-12 text-center text-[var(--text-muted)]">
                    Loading transactions...
                  </td>
                </tr>
              ) : visibleRows.length === 0 ? (
                <tr>
                  <td colSpan={orderedVisibleColumns.length + 1} className="py-12 text-center text-[var(--text-muted)]">
                    No transactions match the current filters.
                  </td>
                </tr>
              ) : (
                visibleRows.map((tx) => {
                  const numId = Number(tx.id);
                  const isIncome = tx.type === "income";
                  return (
                    <tr
                      key={tx.id}
                      onClick={() => void openDetail(tx)}
                      className="hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
                    >
                      <td className="py-3 px-3" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(numId)}
                          onChange={(e) => {
                            if (e.target.checked) setSelectedIds((p) => [...p, numId]);
                            else setSelectedIds((p) => p.filter((x) => x !== numId));
                          }}
                        />
                      </td>
                      {orderedVisibleColumns.map((col) => {
                        if (col === "date") return <td key={col} className="py-3 px-3 whitespace-nowrap text-[var(--text-secondary)]">{formatDate(tx.date)}</td>;
                        if (col === "merchant") return (
                          <td key={col} className="py-3 px-3 font-semibold text-[var(--text-primary)] whitespace-nowrap">
                            <div className="flex items-center gap-2">
                              <span className={`w-6 h-6 rounded-lg flex items-center justify-center shrink-0 ${isIncome ? "bg-[var(--success-bg)] text-[var(--success-text)]" : "bg-[var(--surface-2)] text-[var(--text-secondary)]"}`}>
                                {isIncome ? <ArrowDownLeft className="w-3 h-3" /> : <ArrowUpRight className="w-3 h-3" />}
                              </span>
                              <span>{tx.merchant || "—"}</span>
                            </div>
                          </td>
                        );
                        if (col === "description") return <td key={col} className="py-3 px-3 max-w-[220px] truncate text-[var(--text-secondary)]">{tx.description}</td>;
                        if (col === "category") return <td key={col} className="py-3 px-3"><span className="px-2 py-0.5 rounded-md bg-[var(--surface-2)] font-medium">{tx.category}</span></td>;
                        if (col === "subcategory") return <td key={col} className="py-3 px-3 text-[var(--text-muted)]">{tx.subcategory || "—"}</td>;
                        if (col === "type") return <td key={col} className="py-3 px-3"><StatusBadge variant={tx.isTransfer ? "info" : tx.isRefund ? "success" : tx.classificationStatus === "NEEDS_REVIEW" ? "warning" : "neutral"} status={tx.classificationStatus || tx.type} /></td>;
                        if (col === "amount") return <td key={col} className={`py-3 px-3 text-right font-bold tabular-nums whitespace-nowrap ${isIncome ? "text-[var(--success)]" : "text-[var(--text-primary)]"}`}>{isIncome ? "+" : "−"}{formatCurrency(Math.abs(tx.amount), true, tx.currency || "INR")}</td>;
                        if (col === "currency") return <td key={col} className="py-3 px-3 font-semibold">{tx.currency || "INR"}</td>;
                        if (col === "paymentMethod") return <td key={col} className="py-3 px-3 text-[var(--text-secondary)]">{tx.paymentMethod || "—"}</td>;
                        if (col === "account") return <td key={col} className="py-3 px-3 text-[var(--text-secondary)]">{tx.account}</td>;
                        if (col === "classificationSource") return <td key={col} className="py-3 px-3 text-[var(--text-muted)]">{tx.classificationSource || "—"}</td>;
                        return (
                          <td key={col} className="py-3 px-3">
                            {tx.reviewRequired ? (
                              <StatusBadge variant="warning" status="Review" />
                            ) : tx.confidence !== null && tx.confidence !== undefined ? (
                              <span className="tabular-nums text-[var(--text-secondary)]">{Math.round(tx.confidence * 100)}%</span>
                            ) : (
                              "—"
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
          <div className="flex items-center gap-2">
            <span>Rows per page:</span>
            <select value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }} className="px-2 py-1 rounded bg-[var(--surface-2)] border border-[var(--border)]">
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="p-1.5 rounded-lg bg-[var(--surface-2)] disabled:opacity-40 cursor-pointer">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-semibold tabular-nums">Page {page} of {Math.max(1, serverPages)}</span>
            <button type="button" disabled={page >= serverPages} onClick={() => setPage((p) => p + 1)} className="p-1.5 rounded-lg bg-[var(--surface-2)] disabled:opacity-40 cursor-pointer">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </motion.div>

      {/* C. Transaction Intelligence & Correction Side Panel */}
      <AnimatePresence>
        {selectedTx && (
          <div className="fixed inset-0 z-50 flex justify-end bg-black/25 backdrop-blur-[1px]">
            <motion.div
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="w-full max-w-lg bg-[var(--surface)] border-l border-[var(--border)] h-full shadow-2xl p-6 flex flex-col justify-between overflow-y-auto"
            >
              <div className="space-y-5">
                <div className="flex items-center justify-between pb-4 border-b border-[var(--border)]">
                  <div>
                    <h3 className="text-base font-bold text-[var(--text-primary)]">Transaction Intelligence</h3>
                    <p className="text-[11px] text-[var(--text-muted)]">ID #{selectedTx.id} · {selectedTx.account.includes("CSV") ? "Imported Statement" : "Linked Account"}</p>
                  </div>
                  <button type="button" onClick={() => setSelectedTx(null)} className="p-1.5 rounded-lg hover:bg-[var(--surface-2)] cursor-pointer">
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                  <div className="text-xs text-[var(--text-muted)]">{selectedTx.merchant}</div>
                  <div className={`text-2xl font-extrabold tabular-nums mt-1 ${selectedTx.type === "income" ? "text-[var(--success)]" : "text-[var(--text-primary)]"}`}>
                    {selectedTx.type === "income" ? "+" : "−"}{formatCurrency(Math.abs(selectedTx.amount), true, selectedTx.currency || "INR")}
                  </div>
                  <div className="text-[11px] text-[var(--text-secondary)] mt-1">
                    {formatDate(selectedTx.date)} · {selectedTx.classificationStatus || selectedTx.type} · {selectedTx.paymentMethod || txIntel?.payment_rail || "Unspecified rail"}
                  </div>
                </div>

                {/* Original Narration & Provenance */}
                <div className="space-y-2 text-xs">
                  <div className="p-3 rounded-xl bg-[var(--surface-2)]">
                    <div className="text-[10px] font-bold uppercase text-[var(--text-muted)]">Original Bank Narration</div>
                    <div className="font-mono text-[11px] mt-1 break-all text-[var(--text-primary)]">{txIntel?.original_narration || selectedTx.description}</div>
                  </div>
                  {loadingIntel ? (
                    <div className="text-[var(--text-muted)]">Loading ML/AI provenance...</div>
                  ) : txIntel && (
                    <div className="grid grid-cols-2 gap-2">
                      <div className="p-2.5 rounded-xl bg-[var(--surface-2)]">
                        <div className="text-[10px] text-[var(--text-muted)]">Classification Source</div>
                        <div className="font-semibold mt-0.5">{txIntel.classification_source || "—"}</div>
                      </div>
                      <div className="p-2.5 rounded-xl bg-[var(--surface-2)]">
                        <div className="text-[10px] text-[var(--text-muted)]">Confidence</div>
                        <div className="font-semibold mt-0.5">{txIntel.confidence !== null ? `${Math.round(txIntel.confidence * 100)}%` : "—"}</div>
                      </div>
                      {txIntel.ml_prediction && (
                        <div className="col-span-2 p-2.5 rounded-xl bg-[var(--surface-2)]">
                          <div className="text-[10px] text-[var(--text-muted)] flex items-center gap-1"><Sparkles className="w-3 h-3" /> ML Shadow Signal ({txIntel.ml_prediction.model_version})</div>
                          <div className="font-semibold mt-0.5">{txIntel.ml_prediction.predicted_category} ({Math.round((txIntel.ml_prediction.confidence || 0) * 100)}%)</div>
                        </div>
                      )}
                      {txIntel.gemini_evidence && (
                        <div className="col-span-2 p-2.5 rounded-xl bg-[var(--blue-tint)] text-[var(--blue-primary)]">
                          <div className="text-[10px] font-bold">Gemini Evidence ({txIntel.gemini_evidence.suggestion_status || "pending"})</div>
                          <div className="text-[11px] mt-0.5">{txIntel.gemini_evidence.summary}</div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Correction Form */}
                <div className="p-4 rounded-xl border border-[var(--border)] space-y-3">
                  <div className="text-xs font-bold text-[var(--text-primary)]">Correct Classification (Authoritative)</div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <input value={corrMerchant} onChange={(e) => setCorrMerchant(e.target.value)} placeholder="Normalized merchant" className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" />
                    <input value={corrCategory} onChange={(e) => setCorrCategory(e.target.value)} placeholder="Category" className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" />
                    <input value={corrSubcategory} onChange={(e) => setCorrSubcategory(e.target.value)} placeholder="Subcategory" className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)]" />
                    <label className="flex items-center gap-2 text-xs px-2">
                      <input type="checkbox" checked={corrIsBusiness} onChange={(e) => setCorrIsBusiness(e.target.checked)} /> Business expense
                    </label>
                  </div>
                  <label className="flex items-center gap-2 text-[11px] text-[var(--text-secondary)]">
                    <input type="checkbox" checked={corrApplyHistorical} onChange={(e) => setCorrApplyHistorical(e.target.checked)} /> Apply to historical matching transactions
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" disabled={savingCorrection} onClick={() => void handleSaveCorrection("confirm")} className="px-3 py-1.5 rounded-lg bg-[var(--blue-primary)] text-white text-xs font-semibold cursor-pointer">
                      {savingCorrection ? "Saving..." : "Save Correction"}
                    </button>
                    {selectedTx.classificationStatus === "NEEDS_REVIEW" && (
                      <>
                        <button type="button" disabled={savingCorrection} onClick={() => void handleSaveCorrection("confirm", "EXPENSE")} className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold cursor-pointer flex items-center gap-1">
                          <AlertTriangle className="w-3 h-3 text-[var(--warning)]" /> Confirm Expense
                        </button>
                        <button type="button" disabled={savingCorrection} onClick={() => void handleSaveCorrection("confirm", "INCOME")} className="px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold cursor-pointer">
                          Confirm Income
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {/* Related Merchant History */}
                {relatedMerchantInfo && (
                  <div className="space-y-2 text-xs">
                    <div className="font-bold text-[var(--text-primary)]">
                      Related {relatedMerchantInfo.merchant} Transactions ({relatedMerchantInfo.total_count})
                    </div>
                    <div className="space-y-1 max-h-36 overflow-y-auto">
                      {(relatedMerchantInfo.recent_transactions || []).slice(0, 5).map((rt: { id: number; transaction_date: string; amount: number; currency: string; category: string }) => (
                        <div key={rt.id} className="flex justify-between px-2.5 py-1.5 rounded-lg bg-[var(--surface-2)]">
                          <span>{rt.transaction_date} · {rt.category}</span>
                          <span className="font-bold tabular-nums">{formatCurrency(rt.amount, true, rt.currency)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};
