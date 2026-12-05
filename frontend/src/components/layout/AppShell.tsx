"use client";

import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  NavTab,
  Account,
  Transaction,
  CashFlowMonth,
  BudgetCategory,
  SavingsGoal,
  CategorySpendStat,
  FinancialInsight,
  RecurringPayment,
} from "@/types/finance";
import {
  finoraApi,
  AnalyticsOverview,
  FinancialHealthSummary,
  SafeToSpendData,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { PremiumSidebar } from "./PremiumSidebar";
import { TopBar } from "./TopBar";
import { pageVariants } from "@/lib/motion";

// Dedicated Views
import { OverviewView } from "@/components/dashboard/OverviewView";
import { AnalyticsView } from "@/components/analytics/AnalyticsView";
import { SpendingAnalysisView } from "@/components/analytics/SpendingAnalysisView";
import { MerchantIntelligenceView } from "@/components/merchants/MerchantIntelligenceView";
import { TransactionsView, TransactionInitialFilter } from "@/components/transactions/TransactionsView";
import { ReviewCenterView } from "@/components/transactions/ReviewCenterView";
import { BudgetsView } from "@/components/budgets/BudgetsView";
import { SafeToSpendView } from "@/components/safetospend/SafeToSpendView";
import { SavingsGoalsView } from "@/components/goals/SavingsGoalsView";
import { SimulatorView } from "@/components/simulator/SimulatorView";
import { AriaView } from "@/components/aria/AriaView";
import { InsightsView } from "@/components/insights/InsightsView";
import { SettingsView } from "@/components/settings/SettingsView";

// Modals & Drawers
import { ActivityModal } from "@/components/activity/ActivityModal";
import { SimulatorModal } from "@/components/simulator/SimulatorModal";
import { AriaDrawer } from "@/components/aria/AriaDrawer";
import { AddTransactionModal } from "@/components/transactions/AddTransactionModal";
import { ImportCsvModal } from "@/components/transactions/ImportCsvModal";
import { QuickSearchModal } from "@/components/common/QuickSearchModal";
import { NotificationsDrawer } from "@/components/common/NotificationsDrawer";
import { X } from "lucide-react";

function AppContent() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  // Dialog and Drawer states
  const [isActivityModalOpen, setIsActivityModalOpen] = useState(false);
  const [isSimulatorModalOpen, setIsSimulatorModalOpen] = useState(false);
  const [isAriaDrawerOpen, setIsAriaDrawerOpen] = useState(false);
  const [isAddTxOpen, setIsAddTxOpen] = useState(false);
  const [isImportCsvOpen, setIsImportCsvOpen] = useState(false);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);

  // Core Financial Data State
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [cashFlow, setCashFlow] = useState<CashFlowMonth[]>([]);
  const [budgets, setBudgets] = useState<BudgetCategory[]>([]);
  const [goals, setGoals] = useState<SavingsGoal[]>([]);
  const [categoryStats, setCategoryStats] = useState<CategorySpendStat[]>([]);
  const [insights, setInsights] = useState<FinancialInsight[]>([]);
  const [recurring, setRecurring] = useState<RecurringPayment[]>([]);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [financialHealth, setFinancialHealth] = useState<FinancialHealthSummary | null>(null);
  const [safeToSpend, setSafeToSpend] = useState<SafeToSpendData | null>(null);
  const [isOverviewLoading, setIsOverviewLoading] = useState<boolean>(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [txInitialFilter, setTxInitialFilter] = useState<TransactionInitialFilter | null>(null);

  const handleDrillDownTransactions = (filter: TransactionInitialFilter) => {
    setTxInitialFilter(filter);
    setActiveTab("transactions");
  };

  const refreshOverviewData = async () => {
    setIsOverviewLoading(true);
    setOverviewError(null);
    try {
      const [accs, txs, cf, bdgs, gls, cats, ins, rec, ov, fh, sts] = await Promise.all([
        finoraApi.getAccounts(),
        finoraApi.getTransactions(),
        finoraApi.getCashFlow(12),
        finoraApi.getBudgets(),
        finoraApi.getGoals(),
        finoraApi.getCategoryStats(),
        finoraApi.getInsights(),
        finoraApi.getRecurringPayments(),
        finoraApi.getOverview(),
        finoraApi.getFinancialHealth(),
        finoraApi.getSafeToSpend(),
      ]);
      setAccounts(accs);
      setTransactions(txs);
      setCashFlow(cf);
      setBudgets(bdgs);
      setGoals(gls);
      setCategoryStats(cats);
      setInsights(ins);
      setRecurring(rec);
      setOverview(ov);
      setFinancialHealth(fh);
      setSafeToSpend(sts);
    } catch (err) {
      setOverviewError(
        err instanceof Error ? err.message : "Failed to load dashboard overview."
      );
    } finally {
      setIsOverviewLoading(false);
    }
  };

  // Load verified ledger data for the authenticated user
  useEffect(() => {
    let cancelled = false;
    async function loadInitial() {
      try {
        const [accs, txs, cf, bdgs, gls, cats, ins, rec, ov, fh, sts] = await Promise.all([
          finoraApi.getAccounts(),
          finoraApi.getTransactions(),
          finoraApi.getCashFlow(12),
          finoraApi.getBudgets(),
          finoraApi.getGoals(),
          finoraApi.getCategoryStats(),
          finoraApi.getInsights(),
          finoraApi.getRecurringPayments(),
          finoraApi.getOverview(),
          finoraApi.getFinancialHealth(),
          finoraApi.getSafeToSpend(),
        ]);
        if (cancelled) return;
        setAccounts(accs);
        setTransactions(txs);
        setCashFlow(cf);
        setBudgets(bdgs);
        setGoals(gls);
        setCategoryStats(cats);
        setInsights(ins);
        setRecurring(rec);
        setOverview(ov);
        setFinancialHealth(fh);
        setSafeToSpend(sts);
        setOverviewError(null);
      } catch (err) {
        if (cancelled) return;
        setOverviewError(
          err instanceof Error ? err.message : "Failed to load dashboard overview."
        );
      } finally {
        if (!cancelled) {
          setIsOverviewLoading(false);
        }
      }
    }
    void loadInitial();
    return () => {
      cancelled = true;
    };
  }, [user?.id]);

  // Global keyboard shortcuts (Cmd+K for search)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setIsSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const handleTabChange = (tab: NavTab) => {
    if (tab === "activity") {
      setIsActivityModalOpen(true);
    } else if (tab === "simulate") {
      setIsSimulatorModalOpen(true);
    } else {
      setActiveTab(tab);
    }
  };

  const handleApplySimulatedSavings = (annualAmount: number) => {
    const diningBudget = budgets.find((b) =>
      b.category.toLowerCase().includes("dining")
    );
    if (diningBudget) {
      void finoraApi
        .updateBudget(
          diningBudget.id,
          Math.max(100, diningBudget.allocated - Math.round(annualAmount / 12)),
          diningBudget.category,
          diningBudget.period ?? "monthly"
        )
        .then((updated) => {
          setBudgets((p) => p.map((b) => (b.id === updated.id ? updated : b)));
        })
        .catch(() => {
          // Ignore if budget update fails from simulator modal
        });
    }
  };

  return (
    <div
      className="flex h-screen overflow-hidden antialiased"
      style={{ background: "var(--bg-base)" }}
    >
      {/* Desktop Sidebar */}
      <div className="hidden md:flex h-full">
        <PremiumSidebar
          activeTab={activeTab}
          onTabChange={handleTabChange}
          collapsed={isSidebarCollapsed}
          onToggleCollapse={() => setIsSidebarCollapsed((p) => !p)}
          user={user}
          onLogout={logout}
        />
      </div>

      {/* Mobile Sidebar Overlay */}
      <AnimatePresence>
        {isMobileMenuOpen && (
          <div className="fixed inset-0 z-50 md:hidden flex">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsMobileMenuOpen(false)}
              className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            />
            <motion.div
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", damping: 28, stiffness: 300 }}
              className="relative w-64 h-full z-10 flex flex-col"
              style={{ background: "var(--surface)" }}
            >
              <div
                className="flex items-center justify-between p-4 border-b"
                style={{ borderColor: "var(--border)" }}
              >
                <div className="flex items-center gap-2">
                  <div
                    className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold text-white"
                    style={{ background: "var(--blue-primary)" }}
                  >
                    F
                  </div>
                  <span className="font-extrabold text-sm tracking-wide text-[var(--text-primary)]">
                    FINORA
                  </span>
                </div>
                <button
                  onClick={() => setIsMobileMenuOpen(false)}
                  className="p-1 rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  aria-label="Close mobile menu"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="flex-1 overflow-y-auto">
                <PremiumSidebar
                  activeTab={activeTab}
                  onTabChange={(t) => {
                    setIsMobileMenuOpen(false);
                    handleTabChange(t);
                  }}
                  collapsed={false}
                  onToggleCollapse={() => { }}
                  user={user}
                  onLogout={logout}
                />
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content Viewport */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Header Bar with quick search, theme switch, notifications */}
        <TopBar
          activeTab={activeTab}
          onOpenMobileMenu={() => setIsMobileMenuOpen(true)}
          onOpenSearch={() => setIsSearchOpen(true)}
          onOpenNotifications={() => setIsNotificationsOpen(true)}
          onOpenAriaChat={() => setIsAriaDrawerOpen(true)}
          hasUnreadNotifications={insights.length > 0}
          user={user}
          onLogout={logout}
        />

        {/* Primary Viewport Canvas */}
        <main
          className="flex-1 overflow-y-auto"
          style={{ background: "var(--bg-base)" }}
        >
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              variants={pageVariants}
              initial="hidden"
              animate="visible"
              exit="exit"
            >
              {activeTab === "overview" && (
                <OverviewView
                  user={user}
                  accounts={accounts}
                  overview={overview}
                  financialHealth={financialHealth}
                  safeToSpend={safeToSpend}
                  cashFlow={cashFlow}
                  transactions={transactions}
                  budgets={budgets}
                  goals={goals}
                  insights={insights}
                  recurring={recurring}
                  isLoading={isOverviewLoading}
                  error={overviewError}
                  onRetry={() => void refreshOverviewData()}
                  onOpenActivityModal={() => setIsActivityModalOpen(true)}
                  onOpenSimulatorModal={() => setIsSimulatorModalOpen(true)}
                  onOpenAriaChat={() => setIsAriaDrawerOpen(true)}
                  onOpenAddTransaction={() => setIsAddTxOpen(true)}
                  onNavigateTab={(t) => setActiveTab(t as NavTab)}
                  onDrillDownTransactions={handleDrillDownTransactions}
                />
              )}

              {activeTab === "cashflow" && (
                <AnalyticsView
                  cashFlow={cashFlow}
                  categoryStats={categoryStats}
                  transactions={transactions}
                />
              )}

              {activeTab === "transactions" && (
                <TransactionsView
                  transactions={transactions}
                  accounts={accounts}
                  recurring={recurring}
                  initialFilter={txInitialFilter}
                  onOpenAddTransaction={() => setIsAddTxOpen(true)}
                  onOpenImportCsv={() => setIsImportCsvOpen(true)}
                  onDataUpdated={refreshOverviewData}
                />
              )}

              {activeTab === "spending" && (
                <SpendingAnalysisView
                  defaultCurrency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "INR"}
                  onDrillDownTransactions={handleDrillDownTransactions}
                />
              )}

              {activeTab === "merchants" && (
                <MerchantIntelligenceView
                  defaultCurrency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "INR"}
                />
              )}

              {activeTab === "review" && (
                <ReviewCenterView onDataUpdated={refreshOverviewData} />
              )}

              {activeTab === "budgets" && (
                <BudgetsView
                  budgets={budgets}
                  currency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "INR"}
                  isLoading={isOverviewLoading}
                  error={overviewError}
                  onRetry={() => void refreshOverviewData()}
                  onCreateBudget={async (input) => {
                    const created = await finoraApi.createBudget(input);
                    setBudgets((p) => [...p, created]);
                    void refreshOverviewData();
                  }}
                  onUpdateBudget={async (id, amt, category, period) => {
                    const updated = await finoraApi.updateBudget(
                      id,
                      amt,
                      category,
                      period
                    );
                    setBudgets((p) =>
                      p.map((b) => (b.id === updated.id ? updated : b))
                    );
                    void refreshOverviewData();
                  }}
                  onDeleteBudget={async (id) => {
                    await finoraApi.deleteBudget(id);
                    setBudgets((p) => p.filter((b) => b.id !== id));
                    void refreshOverviewData();
                  }}
                />
              )}

              {activeTab === "safetospend" && (
                <SafeToSpendView
                  safeToSpend={safeToSpend}
                  overview={overview}
                  accounts={accounts}
                  budgets={budgets}
                  recurring={recurring}
                  isLoading={isOverviewLoading}
                  error={overviewError}
                  onRetry={() => void refreshOverviewData()}
                  onOpenAddTransaction={() => setIsAddTxOpen(true)}
                />
              )}

              {activeTab === "insights" && (
                <InsightsView
                  insights={insights}
                  recurring={recurring}
                  currency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "INR"}
                  isLoading={isOverviewLoading}
                  error={overviewError}
                  onRetry={() => void refreshOverviewData()}
                />
              )}

              {activeTab === "goals" && (
                <SavingsGoalsView
                  goals={goals}
                  currency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "INR"}
                  isLoading={isOverviewLoading}
                  error={overviewError}
                  onRetry={() => void refreshOverviewData()}
                  onAddGoal={async (g) => {
                    const created = await finoraApi.addGoal(g);
                    setGoals((p) => [...p, created]);
                    void refreshOverviewData();
                  }}
                  onUpdateGoal={async (id, g) => {
                    const updated = await finoraApi.updateGoal(id, g);
                    setGoals((p) =>
                      p.map((item) => (item.id === id ? updated : item))
                    );
                    void refreshOverviewData();
                  }}
                  onDeleteGoal={async (id) => {
                    await finoraApi.deleteGoal(id);
                    setGoals((p) => p.filter((item) => item.id !== id));
                    void refreshOverviewData();
                  }}
                  onUpdateGoalProgress={async (id, amt, notes) => {
                    const updated = await finoraApi.updateGoalProgress(
                      id,
                      amt,
                      notes
                    );
                    setGoals((p) =>
                      p.map((item) => (item.id === id ? updated : item))
                    );
                    void refreshOverviewData();
                  }}
                />
              )}

              {activeTab === "simulator" && (
                <SimulatorView
                  categoryStats={categoryStats}
                  budgets={budgets}
                  goals={goals}
                  currency={overview?.currency || accounts[0]?.currency || transactions[0]?.currency || "USD"}
                />
              )}

              {activeTab === "aria" && (
                <AriaView
                  key={user?.id ?? "anon"}
                  overview={overview}
                  safeToSpend={safeToSpend}
                  accounts={accounts}
                />
              )}

              {activeTab === "settings" && (
                <SettingsView
                  onDataCleared={async () => {
                    await refreshOverviewData();
                  }}
                />
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      {/* Global Modals & Drawers */}
      <ActivityModal
        isOpen={isActivityModalOpen}
        onClose={() => setIsActivityModalOpen(false)}
        transactions={transactions}
      />

      <SimulatorModal
        isOpen={isSimulatorModalOpen}
        onClose={() => setIsSimulatorModalOpen(false)}
        categoryStats={categoryStats}
        budgets={budgets}
      />

      <AriaDrawer
        key={user?.id ?? "anon"}
        isOpen={isAriaDrawerOpen}
        onClose={() => setIsAriaDrawerOpen(false)}
      />

      <AddTransactionModal
        isOpen={isAddTxOpen}
        onClose={() => setIsAddTxOpen(false)}
        accounts={accounts}
        onCreateAccount={async (accInput) => {
          const created = await finoraApi.createAccount(accInput);
          setAccounts((p) => [...p, created]);
          return created;
        }}
        onAddTransaction={async (tx) => {
          const created = await finoraApi.addTransaction(tx);
          setTransactions((p) => [created, ...p]);
          await refreshOverviewData();
        }}
      />

      <ImportCsvModal
        isOpen={isImportCsvOpen}
        onClose={() => setIsImportCsvOpen(false)}
        onImportCsv={async (file, currency) => {
          const res = await finoraApi.importTransactionsCsv(file, currency);
          if (res.imported > 0) {
            await refreshOverviewData();
          }
          return res;
        }}
      />

      <QuickSearchModal
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
        onNavigate={(t) => setActiveTab(t)}
        transactions={transactions}
      />

      <NotificationsDrawer
        isOpen={isNotificationsOpen}
        onClose={() => setIsNotificationsOpen(false)}
        insights={insights}
        onNavigateTab={(t) => setActiveTab(t)}
      />
    </div>
  );
}

export const AppShell: React.FC = () => {
  const { user } = useAuth();
  if (!user) return null;
  return <AppContent key={user.id} />;
};
