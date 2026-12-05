import {
  Account,
  Transaction,
  BudgetCategory,
  SavingsGoal,
  FinancialInsight,
  RecurringPayment,
  CashFlowMonth,
  CategorySpendStat,
} from "@/types/finance";

function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  if (typeof window !== "undefined" && window.location?.hostname) {
    const host = window.location.hostname;
    if (configured) {
      try {
        const url = new URL(configured);
        const isLoopback = (h: string) => h === "localhost" || h === "127.0.0.1";
        if (isLoopback(host) && isLoopback(url.hostname)) {
          url.hostname = host;
          return url.toString().replace(/\/$/, "");
        }
      } catch {
        // Ignore malformed configured URL and fall back below
      }
      return configured;
    }
    return `${window.location.protocol}//${host}:8000/api`;
  }
  return configured || "http://127.0.0.1:8000/api";
}

const API_BASE_URL = getApiBaseUrl();

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthActionResult {
  ok: boolean;
  error?: string;
  status?: number;
}

// Per-session in-memory cache (cleared on logout / user switch / 401)
let localAccounts: Account[] = [];
let localTransactions: Transaction[] = [];
let localBudgets: BudgetCategory[] = [];
let localGoals: SavingsGoal[] = [];
let localInsights: FinancialInsight[] = [];
let localRecurring: RecurringPayment[] = [];

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function handleAuthStatus(res: Response): void {
  if (res.status === 401) {
    finoraApi.clearSessionCache();
    if (unauthorizedHandler) {
      unauthorizedHandler();
    }
  }
}

interface ApiErrorPayload {
  detail?:
    | string
    | {
        message?: string;
        errors?: Array<{ msg?: string }>;
      };
}

interface BackendAccount {
  id: string;
  name: string;
  type: Account["type"] | "high_yield_savings";
  balance: number | string | null;
  currency?: string;
  institution: string;
  mask: string;
}

interface BackendTransaction {
  id: string;
  date: string;
  amount: number;
  currency?: string;
  transaction_type?: "income" | "expense";
  classification_status?: Transaction["classificationStatus"];
  is_transfer?: boolean;
  is_refund?: boolean;
  payment_method?: string | null;
  reference_id?: string | null;
  refund_of_transaction_id?: number | null;
  description: string;
  category?: string;
  merchant: string;
  account_name?: string;
  status?: Transaction["status"];
  tags?: string[];
  notes?: string;
}

interface BackendCategory {
  category: string;
  budget: number;
  amount: number;
  percentage?: number;
  changePct?: number;
}

interface BackendBudget {
  id: number;
  user_id?: number | null;
  category: string;
  limit_amount: number | string;
  period: "monthly" | "weekly" | "yearly";
  actual_spending: number | string;
  remaining_amount: number | string;
  utilization_percentage: number | string;
  over_budget: boolean;
  warning: boolean;
}

function mapBackendBudget(b: BackendBudget): BudgetCategory {
  return {
    id: String(b.id),
    category: b.category,
    allocated: Number(b.limit_amount),
    spent: Number(b.actual_spending),
    period: b.period,
    remainingAmount: Number(b.remaining_amount),
    utilizationPercentage: Number(b.utilization_percentage),
    overBudget: b.over_budget,
    warning: b.warning,
    iconName: "Receipt",
  };
}

interface BackendGoal {
  id: number;
  user_id?: number | null;
  name: string;
  title?: string | null;
  category: string;
  target_amount: number | string;
  current_amount: number | string;
  target_date?: string | null;
  monthly_contribution: number | string;
  priority?: "low" | "medium" | "high";
  status?: "active" | "completed" | "paused";
  remaining_amount: number | string;
  progress_percentage: number | string;
  required_monthly_savings?: number | string | null;
  estimated_completion?: string | null;
}

function mapBackendGoal(g: BackendGoal, idx = 0): SavingsGoal {
  const emeraldColors = ["#10b981", "#059669", "#34d399", "#065f46", "#047857"];
  const cat = g.category || "General";
  return {
    id: String(g.id),
    title: g.title || g.name,
    category: cat.charAt(0).toUpperCase() + cat.slice(1),
    targetAmount: Number(g.target_amount),
    currentAmount: Number(g.current_amount),
    deadline: g.target_date ?? "",
    monthlyContribution: Number(g.monthly_contribution),
    priority: g.priority ?? "medium",
    status: g.status ?? "active",
    remainingAmount: Number(g.remaining_amount),
    progressPercentage: Number(g.progress_percentage),
    requiredMonthlySavings:
      g.required_monthly_savings === null || g.required_monthly_savings === undefined
        ? null
        : Number(g.required_monthly_savings),
    estimatedCompletion: g.estimated_completion ?? null,
    color: emeraldColors[idx % emeraldColors.length],
  };
}

interface BackendInsight {
  type?: string;
  title?: string;
  explanation?: string;
  message?: string;
  relevant_period?: string;
  period?: string;
  impact_amount?: number | string;
  severity?: string;
  confidence?: string;
  related_category?: string | null;
  merchant?: string | null;
  recommendation?: string | null;
  date?: string;
}

function mapInsightSeverity(severity?: string, backendType?: string): FinancialInsight["type"] {
  const sev = (severity || "").toLowerCase();
  if (sev === "alert" || sev === "critical" || sev === "high" || backendType === "budget_exceeded") {
    return "alert";
  }
  if (sev === "warning" || sev === "medium") {
    return "warning";
  }
  if (sev === "positive") {
    return "positive";
  }
  return "info";
}
interface BackendSubscription {
  id: string;
  name: string;
  category: string;
  amount: number;
  next_billing_date: string;
  status: RecurringPayment["status"];
  annual_cost: number;
}

interface BackendCashFlowItem {
  period?: string;
  month?: string;
  income?: number;
  expenses?: number;
  netSavings?: number;
  net?: number;
}

function extractApiError(data: ApiErrorPayload | null, fallback: string): string {
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (data.detail?.message) return data.detail.message;
  if (Array.isArray(data.detail?.errors) && data.detail.errors.length > 0) {
    return data.detail.errors[0]?.msg || fallback;
  }
  return fallback;
}

export interface BackendStatus {
  connected: boolean;
  service: string;
  version: string;
  url: string;
}

export interface AnalyticsOverview {
  start_date: string;
  end_date: string;
  total_income: number | null;
  total_expenses: number | null;
  net_savings: number | null;
  savings_rate: number | null;
  transaction_count: number;
  total_ledger_entries?: number;
  refund_total?: number;
  unlinked_refund_count?: number;
  balance: number | null;
  currency?: string | null;
  currencies?: string[];
  mixed_currency?: boolean;
  currency_note?: string | null;
}

export interface CategorySpendingItem {
  category: string;
  total_amount: number;
  percentage: number;
  transaction_count: number;
}

export interface FinancialHealthSummary {
  score?: number;
  composite_score?: number;
  grade?: string;
  summary?: string;
}

export interface SafeToSpendData {
  safe_to_spend_daily: number | null;
  safe_to_spend_monthly: number | null;
  liquid_cash_available: number | null;
  account_balance_known?: boolean;
  balance_note?: string | null;
  days_remaining_in_month: number;
  committed_bills: number | null;
  planned_savings: number | null;
  spent_this_month: number | null;
  currency?: string | null;
  currencies?: string[];
  mixed_currency?: boolean;
  currency_note?: string | null;
}

export interface SimulationCategoryInput {
  category: string;
  current_monthly_spending: number;
  reduction_percentage: number;
}

export interface SimulationCategoryResult {
  category: string;
  current_monthly_spending: number;
  reduced_monthly_spending: number;
  monthly_savings: number;
  annual_savings: number;
  projected_savings: number;
}

export interface SimulationResponse {
  categories: SimulationCategoryResult[];
  monthly_savings: number;
  annual_savings: number;
  projected_savings: number;
  projection_months: number;
}

export interface CsvImportRowError {
  row: number;
  error: string;
}

export interface CsvImportResult {
  total_rows: number;
  imported: number;
  duplicates: number;
  failed: number;
  errors: CsvImportRowError[];
  batch_id: number;
  type_counts?: Record<string, number>;
  currencies?: Record<string, number>;
  linked_refunds?: number;
  unlinked_refunds?: number;
}

export const finoraApi = {
  clearSessionCache(): void {
    localAccounts = [];
    localTransactions = [];
    localBudgets = [];
    localGoals = [];
    localInsights = [];
    localRecurring = [];
  },

  async getMe(): Promise<AuthUser | null> {
    try {
      const res = await fetch(`${API_BASE_URL}/v1/auth/me`, {
        credentials: "include",
        cache: "no-store",
      });
      if (!res.ok) {
        return null;
      }
      return (await res.json()) as AuthUser;
    } catch {
      return null;
    }
  },

  async login(email: string, password: string): Promise<AuthActionResult> {
    try {
      const res = await fetch(`${API_BASE_URL}/v1/auth/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-Mode": "cookie",
        },
        credentials: "include",
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        return {
          ok: false,
          status: res.status,
          error: extractApiError(data, "Incorrect email or password"),
        };
      }
      this.clearSessionCache();
      return { ok: true, status: res.status };
    } catch {
      return { ok: false, error: "Unable to reach FINORA authentication service." };
    }
  },

  async register(email: string, password: string, fullName: string): Promise<AuthActionResult> {
    try {
      const res = await fetch(`${API_BASE_URL}/v1/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email, password, full_name: fullName }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        return {
          ok: false,
          status: res.status,
          error: extractApiError(data, "Registration failed. Please check your details."),
        };
      }
      return { ok: true, status: res.status };
    } catch {
      return { ok: false, error: "Unable to reach FINORA authentication service." };
    }
  },

  async logout(): Promise<void> {
    this.clearSessionCache();
    try {
      await fetch(`${API_BASE_URL}/v1/auth/logout`, {
        method: "POST",
        credentials: "include",
      });
    } catch {
      // Clear client state even if backend is unreachable
    }
  },

  async checkBackendHealth(): Promise<BackendStatus> {
    try {
      const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        return {
          connected: true,
          service: data.service || "Finora Intelligence Core",
          version: data.version || "1.0.0",
          url: API_BASE_URL,
        };
      }
    } catch {
      // Backend not reached
    }
    return {
      connected: false,
      service: "Local Deterministic Engine",
      version: "1.0.0 (Offline)",
      url: API_BASE_URL,
    };
  },

  async getAccounts(): Promise<Account[]> {
    try {
      const res = await fetch(`${API_BASE_URL}/accounts`, {
        credentials: "include",
        cache: "no-store",
      });
      handleAuthStatus(res);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          localAccounts = (data as BackendAccount[]).map((a) => ({
            id: a.id,
            name: a.name,
            type: a.type === "high_yield_savings" ? "savings" : a.type,
            balance: a.balance === null || a.balance === undefined ? null : Number(a.balance),
            institution: a.institution,
            mask: a.mask,
          }));
          return localAccounts;
        }
      }
    } catch (e) {
      console.warn("Backend accounts fetch error:", e);
    }
    return [...localAccounts];
  },

  async createAccount(input: {
    name: string;
    type: Account["type"];
    balance?: number;
    institution?: string;
    mask?: string;
  }): Promise<Account> {
    const id = `acc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const res = await fetch(`${API_BASE_URL}/v1/accounts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        id,
        name: input.name.trim(),
        type: input.type,
        balance: Number(input.balance ?? 0).toFixed(2),
        institution: input.institution?.trim() || "Primary Institution",
        mask: input.mask?.trim() || String(Math.floor(1000 + Math.random() * 9000)),
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(extractApiError(data as ApiErrorPayload | null, "Failed to create account."));
    }
    const created = data as BackendAccount;
    const account: Account = {
      id: created.id,
      name: created.name,
      type: created.type === "high_yield_savings" ? "savings" : created.type,
      balance: Number(created.balance || 0),
      institution: created.institution,
      mask: created.mask,
    };
    localAccounts = [...localAccounts, account];
    return account;
  },

  async getTransactions(): Promise<Transaction[]> {
    try {
      const res = await fetch(`${API_BASE_URL}/transactions`, {
        credentials: "include",
        cache: "no-store",
      });
      handleAuthStatus(res);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          localTransactions = (data as (BackendTransaction & {
            subcategory?: string | null;
            classification_source?: string | null;
            is_business?: boolean;
            ai_suggestion_status?: string | null;
            confidence?: number | string | null;
            review_required?: boolean;
          })[]).map((t) => ({
            id: t.id,
            date: t.date,
            amount: t.amount,
            currency: t.currency || "INR",
            description: t.description,
            category: t.category || "Other",
            subcategory: t.subcategory ?? null,
            classificationSource: t.classification_source ?? null,
            isBusiness: Boolean(t.is_business),
            aiSuggestionStatus: t.ai_suggestion_status ?? null,
            confidence: t.confidence !== null && t.confidence !== undefined ? Number(t.confidence) : null,
            reviewRequired: Boolean(t.review_required),
            merchant: t.merchant,
            account: t.account_name || "CSV Statement (Unlinked)",
            accountId: (t as BackendTransaction & { account_id?: string }).account_id,
            type: (t.transaction_type ?? (t.amount > 0 ? "income" : "expense")) as "income" | "expense",
            classificationStatus: t.classification_status,
            isTransfer: Boolean(t.is_transfer),
            isRefund: Boolean(t.is_refund),
            paymentMethod: t.payment_method ?? null,
            referenceId: t.reference_id ?? null,
            refundOfTransactionId: t.refund_of_transaction_id ?? null,
            status: t.status || "completed",
            tags: t.tags || [],
            notes: t.notes,
          }));
          return localTransactions;
        }
      }
    } catch (e) {
      console.warn("Backend transactions fetch error:", e);
    }
    return [...localTransactions];
  },

  async addTransaction(newTx: Omit<Transaction, "id" | "status">): Promise<Transaction> {
    if (!newTx.accountId) {
      throw new Error("Please select or create an account before saving a transaction.");
    }

    const res = await fetch(`${API_BASE_URL}/transactions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        date: newTx.date,
        amount: newTx.amount,
        description: newTx.description,
        category: newTx.category,
        merchant: newTx.merchant,
        account_id: newTx.accountId,
        account_name: newTx.account,
        is_recurring: false,
        status: "completed",
        tags: newTx.tags || [],
        notes: newTx.notes || "",
      }),
    });
    handleAuthStatus(res);

    const payload = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(payload as ApiErrorPayload | null, "Failed to save transaction.")
      );
    }

    const serverTx = payload as BackendTransaction & { account_id?: string };
    const saved: Transaction = {
      id: String(serverTx.id),
      date: serverTx.date || newTx.date,
      amount: Number(serverTx.amount ?? newTx.amount),
      description: serverTx.description || newTx.description,
      category: serverTx.category || newTx.category,
      merchant: serverTx.merchant || newTx.merchant,
      account: serverTx.account_name || newTx.account,
      accountId: serverTx.account_id || newTx.accountId,
      type: Number(serverTx.amount ?? newTx.amount) > 0 ? "income" : "expense",
      status: serverTx.status || "completed",
      tags: serverTx.tags || newTx.tags || [],
      notes: serverTx.notes ?? newTx.notes,
    };

    localTransactions = [saved, ...localTransactions];
    return saved;
  },

  async importTransactionsCsv(file: File, currency?: string): Promise<CsvImportResult> {
    const formData = new FormData();
    formData.append("file", file);
    if (currency) {
      formData.append("currency", currency);
    }

    const res = await fetch(`${API_BASE_URL}/v1/transactions/import`, {
      method: "POST",
      credentials: "include",
      body: formData,
    });
    handleAuthStatus(res);

    const data = await res.json().catch(() => null);
    if (!res.ok || !data) {
      throw new Error(
        extractApiError(
          data as ApiErrorPayload | null,
          "Failed to import CSV bank statement."
        )
      );
    }
    return data as CsvImportResult;
  },

  async clearAllFinancialData(): Promise<{ status: string; deleted: Record<string, number> }> {
    const res = await fetch(`${API_BASE_URL}/v1/account/financial-data`, {
      method: "DELETE",
      credentials: "include",
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to clear financial data.")
      );
    }
    this.clearSessionCache();
    return data as { status: string; deleted: Record<string, number> };
  },

  async getBudgets(): Promise<BudgetCategory[]> {
    const res = await fetch(`${API_BASE_URL}/v1/budgets`, {
      credentials: "include",
      cache: "no-store",
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to load budgets.")
      );
    }
    if (!Array.isArray(data)) return [];
    localBudgets = (data as BackendBudget[]).map(mapBackendBudget);
    return localBudgets;
  },

  async createBudget(input: {
    category: string;
    limitAmount: number;
    period?: "monthly" | "weekly" | "yearly";
  }): Promise<BudgetCategory> {
    const res = await fetch(`${API_BASE_URL}/v1/budgets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        category: input.category.trim(),
        limit_amount: Number(input.limitAmount).toFixed(2),
        period: input.period ?? "monthly",
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to create budget.")
      );
    }
    const created = mapBackendBudget(data as BackendBudget);
    localBudgets = [...localBudgets, created];
    return created;
  },

  async updateBudget(
    id: string,
    newAllocated: number,
    category: string,
    period: "monthly" | "weekly" | "yearly" = "monthly"
  ): Promise<BudgetCategory> {
    const res = await fetch(`${API_BASE_URL}/v1/budgets/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        category,
        limit_amount: Number(newAllocated).toFixed(2),
        period,
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to update budget.")
      );
    }
    const updated = mapBackendBudget(data as BackendBudget);
    localBudgets = localBudgets.map((b) => (b.id === id ? updated : b));
    return updated;
  },

  async deleteBudget(id: string): Promise<void> {
    const res = await fetch(`${API_BASE_URL}/v1/budgets/${encodeURIComponent(id)}`, {
      method: "DELETE",
      credentials: "include",
    });
    handleAuthStatus(res);
    if (!res.ok) {
      const data = await res.json().catch(() => null);
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to delete budget.")
      );
    }
    localBudgets = localBudgets.filter((b) => b.id !== id);
  },

  async getGoals(): Promise<SavingsGoal[]> {
    const res = await fetch(`${API_BASE_URL}/v1/goals`, {
      credentials: "include",
      cache: "no-store",
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to load savings goals.")
      );
    }
    if (!Array.isArray(data)) return [];
    localGoals = (data as BackendGoal[]).map((g, idx) => mapBackendGoal(g, idx));
    return localGoals;
  },

  async addGoal(newGoal: Omit<SavingsGoal, "id" | "color">): Promise<SavingsGoal> {
    const res = await fetch(`${API_BASE_URL}/v1/goals`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        name: newGoal.title.trim(),
        title: newGoal.title.trim(),
        category: newGoal.category.toLowerCase(),
        target_amount: Number(newGoal.targetAmount).toFixed(2),
        current_amount: Number(newGoal.currentAmount ?? 0).toFixed(2),
        target_date: newGoal.deadline || null,
        monthly_contribution: Number(newGoal.monthlyContribution ?? 0).toFixed(2),
        priority: newGoal.priority ?? "medium",
        status: newGoal.status ?? "active",
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to create savings goal.")
      );
    }
    const created = mapBackendGoal(data as BackendGoal, localGoals.length);
    localGoals = [...localGoals, created];
    return created;
  },

  async updateGoal(
    id: string,
    input: Omit<SavingsGoal, "id" | "color">
  ): Promise<SavingsGoal> {
    const res = await fetch(`${API_BASE_URL}/v1/goals/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        name: input.title.trim(),
        title: input.title.trim(),
        category: input.category.toLowerCase(),
        target_amount: Number(input.targetAmount).toFixed(2),
        current_amount: Number(input.currentAmount ?? 0).toFixed(2),
        target_date: input.deadline || null,
        monthly_contribution: Number(input.monthlyContribution ?? 0).toFixed(2),
        priority: input.priority ?? "medium",
        status: input.status ?? "active",
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to update savings goal.")
      );
    }
    const updated = mapBackendGoal(data as BackendGoal);
    localGoals = localGoals.map((g) => (g.id === id ? updated : g));
    return updated;
  },

  async deleteGoal(id: string): Promise<void> {
    const res = await fetch(`${API_BASE_URL}/v1/goals/${encodeURIComponent(id)}`, {
      method: "DELETE",
      credentials: "include",
    });
    handleAuthStatus(res);
    if (!res.ok) {
      const data = await res.json().catch(() => null);
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to delete savings goal.")
      );
    }
    localGoals = localGoals.filter((g) => g.id !== id);
  },

  async updateGoalProgress(
    id: string,
    addAmount: number,
    notes?: string
  ): Promise<SavingsGoal> {
    const res = await fetch(
      `${API_BASE_URL}/v1/goals/${encodeURIComponent(id)}/contributions`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          amount: Number(addAmount).toFixed(2),
          notes: notes?.trim() || null,
        }),
      }
    );
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to record contribution.")
      );
    }
    const updated = mapBackendGoal(data as BackendGoal);
    localGoals = localGoals.map((g) => (g.id === id ? updated : g));
    return updated;
  },

  async getInsights(): Promise<FinancialInsight[]> {
    const res = await fetch(`${API_BASE_URL}/v1/insights`, {
      credentials: "include",
      cache: "no-store",
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to load financial insights.")
      );
    }
    if (!Array.isArray(data)) return [];
    localInsights = (data as BackendInsight[]).map((raw, idx) => {
      const impact = Number(raw.impact_amount ?? 0);
      return {
        id: `ins_${idx}_${raw.type ?? "item"}_${raw.date ?? raw.period ?? ""}`,
        type: mapInsightSeverity(raw.severity, raw.type),
        backendType: raw.type,
        severity: raw.severity,
        confidence: raw.confidence,
        title: raw.title || "Financial Activity",
        description: raw.explanation || raw.message || "",
        impactAmount: impact,
        metric: impact > 0 ? `$${impact.toFixed(2)}` : undefined,
        metricLabel: raw.period ? `Impact (${raw.period})` : "Impact vs baseline",
        category: raw.related_category ?? undefined,
        timestamp: raw.date || raw.period || "",
        actionableText: raw.recommendation ?? undefined,
      };
    });
    return localInsights;
  },

  async getRecurringPayments(): Promise<RecurringPayment[]> {
    try {
      const res = await fetch(`${API_BASE_URL}/subscriptions`, {
        credentials: "include",
        cache: "no-store",
      });
      handleAuthStatus(res);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          localRecurring = (data as BackendSubscription[]).map((s) => ({
            id: s.id,
            merchant: s.name,
            category: s.category,
            amount: s.amount,
            frequency: "Monthly",
            nextDue: s.next_billing_date,
            status: s.status,
            annualizedCost: s.annual_cost,
          }));
          return localRecurring;
        }
      }
    } catch (e) {
      console.warn("Backend subscriptions fetch error:", e);
    }
    return [...localRecurring];
  },

  async cancelRecurring(id: string): Promise<boolean> {
    localRecurring = localRecurring.filter((r) => r.id !== id);
    return Promise.resolve(true);
  },

  async getCashFlow(months = 12): Promise<CashFlowMonth[]> {
    try {
      const end = new Date();
      const start = new Date(end.getFullYear(), end.getMonth() - (months - 1), 1);
      const startStr = start.toISOString().split("T")[0];
      const endStr = end.toISOString().split("T")[0];
      const res = await fetch(
        `${API_BASE_URL}/v1/analytics/cash-flow?group_by=month&start_date=${startStr}&end_date=${endStr}`,
        {
          credentials: "include",
          cache: "no-store",
        }
      );
      handleAuthStatus(res);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          return (data as BackendCashFlowItem[]).map((m) => {
            const income = Number(m.income || 0);
            const expenses = Number(m.expenses || 0);
            return {
              month: m.period ?? m.month ?? "",
              income,
              expenses,
              netSavings: Number(m.netSavings ?? m.net ?? income - expenses),
            };
          });
        }
      }
    } catch (e) {
      console.warn("Backend cash flow fetch error:", e);
    }
    return [];
  },

  async getCashFlowRange(
    startDate: string,
    endDate: string,
    groupBy: "day" | "week" | "month" = "month"
  ): Promise<CashFlowMonth[]> {
    const res = await fetch(
      `${API_BASE_URL}/v1/analytics/cash-flow?group_by=${groupBy}&start_date=${startDate}&end_date=${endDate}`,
      {
        credentials: "include",
        cache: "no-store",
      }
    );
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Failed to load cash flow analytics.")
      );
    }
    if (!Array.isArray(data)) return [];
    return (data as BackendCashFlowItem[]).map((m) => {
      const income = Number(m.income || 0);
      const expenses = Number(m.expenses || 0);
      return {
        month: m.period ?? m.month ?? "",
        income,
        expenses,
        netSavings: Number(m.netSavings ?? m.net ?? income - expenses),
      };
    });
  },

  async getSpendingByCategory(
    startDate: string,
    endDate: string
  ): Promise<CategorySpendingItem[]> {
    const res = await fetch(
      `${API_BASE_URL}/v1/analytics/spending-by-category?start_date=${startDate}&end_date=${endDate}`,
      {
        credentials: "include",
        cache: "no-store",
      }
    );
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw new Error(
        extractApiError(
          data as ApiErrorPayload | null,
          "Failed to load category spending breakdown."
        )
      );
    }
    if (!Array.isArray(data)) return [];
    return (data as Array<Record<string, unknown>>).map((c) => ({
      category: String(c.category ?? "Other"),
      total_amount: Number(c.total_amount ?? 0),
      percentage: Number(c.percentage ?? 0),
      transaction_count: Number(c.transaction_count ?? 0),
    }));
  },

  async getOverview(startDate?: string, endDate?: string): Promise<AnalyticsOverview> {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const qs = params.toString();
    const res = await fetch(
      `${API_BASE_URL}/v1/analytics/overview${qs ? `?${qs}` : ""}`,
      {
        credentials: "include",
        cache: "no-store",
      }
    );
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) {
      throw new Error(
        extractApiError(data as ApiErrorPayload | null, "Unable to load financial overview.")
      );
    }
    const raw = data as Record<string, unknown>;
    return {
      start_date: String(raw.start_date ?? ""),
      end_date: String(raw.end_date ?? ""),
      total_income: Number(raw.total_income ?? 0),
      total_expenses: Number(raw.total_expenses ?? 0),
      net_savings: Number(raw.net_savings ?? 0),
      savings_rate:
        raw.savings_rate === null || raw.savings_rate === undefined
          ? null
          : Number(raw.savings_rate),
      transaction_count: Number(raw.transaction_count ?? 0),
      balance:
        raw.balance === null || raw.balance === undefined ? null : Number(raw.balance),
    };
  },

  async getFinancialHealth(): Promise<FinancialHealthSummary | null> {
    try {
      const res = await fetch(`${API_BASE_URL}/v1/analytics/financial-health`, {
        credentials: "include",
        cache: "no-store",
      });
      handleAuthStatus(res);
      if (!res.ok) return null;
      return (await res.json()) as FinancialHealthSummary;
    } catch {
      return null;
    }
  },

  async getSafeToSpend(): Promise<SafeToSpendData> {
    const res = await fetch(`${API_BASE_URL}/v1/analytics/safe-to-spend`, {
      credentials: "include",
      cache: "no-store",
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) {
      throw new Error(
        extractApiError(
          data as ApiErrorPayload | null,
          "Failed to load Safe-to-Spend calculation."
        )
      );
    }
    const raw = data as Record<string, unknown>;
    return {
      safe_to_spend_daily: Number(raw.safe_to_spend_daily ?? 0),
      safe_to_spend_monthly: Number(raw.safe_to_spend_monthly ?? 0),
      liquid_cash_available: Number(raw.liquid_cash_available ?? 0),
      days_remaining_in_month: Number(raw.days_remaining_in_month ?? 1),
      committed_bills: Number(raw.committed_bills ?? 0),
      planned_savings: Number(raw.planned_savings ?? 0),
      spent_this_month: Number(raw.spent_this_month ?? 0),
    };
  },

  async simulateSavings(
    categories: SimulationCategoryInput[],
    projectionMonths: number
  ): Promise<SimulationResponse> {
    const res = await fetch(`${API_BASE_URL}/v1/simulator/savings`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        categories: categories.map((c) => ({
          category: c.category,
          current_monthly_spending: Number(c.current_monthly_spending).toFixed(2),
          reduction_percentage: Number(c.reduction_percentage).toFixed(2),
        })),
        projection_months: projectionMonths,
      }),
    });
    handleAuthStatus(res);
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) {
      throw new Error(
        extractApiError(
          data as ApiErrorPayload | null,
          "Failed to run savings simulation."
        )
      );
    }
    const raw = data as {
      categories?: Array<Record<string, unknown>>;
      monthly_savings?: number | string;
      annual_savings?: number | string;
      projected_savings?: number | string;
      projection_months?: number;
    };
    return {
      categories: Array.isArray(raw.categories)
        ? raw.categories.map((c) => ({
            category: String(c.category ?? ""),
            current_monthly_spending: Number(c.current_monthly_spending ?? 0),
            reduced_monthly_spending: Number(c.reduced_monthly_spending ?? 0),
            monthly_savings: Number(c.monthly_savings ?? 0),
            annual_savings: Number(c.annual_savings ?? 0),
            projected_savings: Number(c.projected_savings ?? 0),
          }))
        : [],
      monthly_savings: Number(raw.monthly_savings ?? 0),
      annual_savings: Number(raw.annual_savings ?? 0),
      projected_savings: Number(raw.projected_savings ?? 0),
      projection_months: Number(raw.projection_months ?? projectionMonths),
    };
  },

  async getCategoryStats(): Promise<CategorySpendStat[]> {
    try {
      const res = await fetch(`${API_BASE_URL}/categories`, {
        credentials: "include",
        cache: "no-store",
      });
      handleAuthStatus(res);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          const palette = ["#2563EB", "#16A085", "#E6A23C", "#75A9E8", "#E05B65"];
          return (data as BackendCategory[]).map((c, idx) => ({
            category: c.category,
            amount: Number(c.amount || 0),
            percentage: Number(c.percentage || 0),
            budget: Number(c.budget || 0),
            color: palette[idx % palette.length],
            changePct: Number(c.changePct || 0),
          }));
        }
      }
    } catch (e) {
      console.warn("Backend category stats fetch error:", e);
    }
    return [];
  },

  async chatWithAria(message: string): Promise<string | null> {
    try {
      const res = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ message }),
      });
      handleAuthStatus(res);
      if (res.ok) {
        const data = (await res.json()) as { response?: string };
        return data.response ?? null;
      }
    } catch (e) {
      console.warn("Backend ARIA chat error:", e);
    }
    return null;
  },

  async getTransactionsPage(params: {
    page?: number;
    pageSize?: number;
    category?: string;
    transactionType?: "income" | "expense";
    search?: string;
    startDate?: string;
    endDate?: string;
    sort?: "transaction_date" | "amount" | "merchant" | "category" | "transaction_type";
    order?: "asc" | "desc";
  } = {}): Promise<{ items: Transaction[]; page: number; page_size: number; total: number; pages: number }> {
    const qs = new URLSearchParams();
    if (params.page) qs.set("page", String(params.page));
    if (params.pageSize) qs.set("page_size", String(params.pageSize));
    if (params.category) qs.set("category", params.category);
    if (params.transactionType) qs.set("transaction_type", params.transactionType);
    if (params.search) qs.set("search", params.search);
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    if (params.sort) qs.set("sort", params.sort);
    if (params.order) qs.set("order", params.order);
    const res = await fetch(`${API_BASE_URL}/v1/transactions?${qs.toString()}`, {
      credentials: "include",
      cache: "no-store",
    });
    handleAuthStatus(res);
    if (!res.ok) throw new Error(await extractApiError(await res.json().catch(() => null), "Failed to load transactions."));
    const data = await res.json();
    const mapped: Transaction[] = (data.items || []).map((t: Record<string, unknown>) => {
      const amt = Number(t.amount || 0);
      const typ = String(t.transaction_type || "expense") as "income" | "expense";
      return {
        id: String(t.id),
        date: String(t.transaction_date),
        amount: typ === "income" ? Math.abs(amt) : -Math.abs(amt),
        currency: String(t.currency || "INR"),
        description: String(t.description || ""),
        category: String(t.category || "Uncategorized"),
        subcategory: (t.subcategory as string | null) ?? null,
        classificationSource: (t.classification_source as string | null) ?? null,
        isBusiness: Boolean(t.is_business),
        aiSuggestionStatus: (t.ai_suggestion_status as string | null) ?? null,
        confidence: t.confidence !== null && t.confidence !== undefined ? Number(t.confidence) : null,
        reviewRequired: Boolean(t.review_required),
        merchant: String(t.merchant || ""),
        account: String(t.account_name || "CSV Statement (Unlinked)"),
        accountId: t.account_id ? String(t.account_id) : undefined,
        type: typ,
        classificationStatus: (t.classification_status as Transaction["classificationStatus"]) || undefined,
        isTransfer: Boolean(t.is_transfer),
        isRefund: Boolean(t.is_refund),
        paymentMethod: (t.payment_method as string | null) ?? null,
        referenceId: (t.reference_id as string | null) ?? null,
        refundOfTransactionId: t.refund_of_transaction_id ? Number(t.refund_of_transaction_id) : null,
        status: (String(t.status || "completed") as "completed" | "pending"),
        notes: t.notes ? String(t.notes) : undefined,
      };
    });
    return { items: mapped, page: data.page ?? 1, page_size: data.page_size ?? 25, total: data.total ?? mapped.length, pages: data.pages ?? 1 };
  },

  async getTransactionsSummary(params: { currency?: string; startDate?: string; endDate?: string } = {}) {
    const qs = new URLSearchParams();
    if (params.currency) qs.set("currency", params.currency);
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    const res = await fetch(`${API_BASE_URL}/v1/transactions/summary?${qs.toString()}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load transaction summary.");
    return res.json();
  },

  async getTransactionIntelligence(id: string | number) {
    const res = await fetch(`${API_BASE_URL}/v1/transactions/${id}/intelligence`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load transaction intelligence.");
    return res.json();
  },

  async correctTransaction(
    id: string | number,
    payload: {
      clean_merchant?: string | null;
      category: string;
      subcategory?: string | null;
      is_business?: boolean;
      ai_action?: "confirm" | "reject";
      confirm_direction?: "INCOME" | "EXPENSE" | "TRANSFER" | "REFUND";
      apply_to_historical?: boolean;
    }
  ) {
    const res = await fetch(`${API_BASE_URL}/v1/transactions/${id}/correct`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(payload),
    });
    handleAuthStatus(res);
    if (!res.ok) throw new Error(await extractApiError(await res.json().catch(() => null), "Failed to correct transaction."));
    return res.json();
  },

  async bulkCorrectTransactions(payload: {
    transaction_ids: number[];
    clean_merchant?: string | null;
    category: string;
    subcategory?: string | null;
    is_business?: boolean;
    ai_action?: "confirm" | "reject";
    confirm_direction?: "INCOME" | "EXPENSE" | "TRANSFER" | "REFUND";
    apply_to_historical?: boolean;
  }) {
    const res = await fetch(`${API_BASE_URL}/v1/transactions/bulk-correct`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(payload),
    });
    handleAuthStatus(res);
    if (!res.ok) throw new Error(await extractApiError(await res.json().catch(() => null), "Failed to bulk correct transactions."));
    return res.json();
  },

  async getReviewQueue() {
    const res = await fetch(`${API_BASE_URL}/v1/transactions/review-queue`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load review queue.");
    return res.json();
  },

  async getMerchantSummaries(params: { currency?: string; startDate?: string; endDate?: string; search?: string; limit?: number } = {}) {
    const qs = new URLSearchParams();
    if (params.currency) qs.set("currency", params.currency);
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    if (params.search) qs.set("search", params.search);
    if (params.limit) qs.set("limit", String(params.limit));
    const res = await fetch(`${API_BASE_URL}/v1/transactions/merchants?${qs.toString()}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load merchants.");
    return res.json();
  },

  async getMerchantDetail(merchantName: string, currency?: string) {
    const qs = currency ? `?currency=${encodeURIComponent(currency)}` : "";
    const res = await fetch(`${API_BASE_URL}/v1/transactions/merchants/${encodeURIComponent(merchantName)}${qs}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load merchant detail.");
    return res.json();
  },

  async getPaymentRails(params: { currency?: string; startDate?: string; endDate?: string } = {}) {
    const qs = new URLSearchParams();
    if (params.currency) qs.set("currency", params.currency);
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    const res = await fetch(`${API_BASE_URL}/v1/transactions/payment-rails?${qs.toString()}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load payment rails.");
    return res.json();
  },

  async getOverviewIntelligence(params: { startDate?: string; endDate?: string; currency?: string; includeAiSummary?: boolean } = {}) {
    const qs = new URLSearchParams();
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    if (params.currency) qs.set("currency", params.currency);
    if (params.includeAiSummary) qs.set("include_ai_summary", "true");
    const res = await fetch(`${API_BASE_URL}/v1/analytics/overview/intelligence?${qs.toString()}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load overview intelligence.");
    return res.json();
  },

  async getCashFlowIntelligence(params: { groupBy?: "day" | "week" | "month"; startDate?: string; endDate?: string; currency?: string } = {}) {
    const qs = new URLSearchParams();
    if (params.groupBy) qs.set("group_by", params.groupBy);
    if (params.startDate) qs.set("start_date", params.startDate);
    if (params.endDate) qs.set("end_date", params.endDate);
    if (params.currency) qs.set("currency", params.currency);
    const res = await fetch(`${API_BASE_URL}/v1/analytics/cash-flow/intelligence?${qs.toString()}`, { credentials: "include", cache: "no-store" });
    handleAuthStatus(res);
    if (!res.ok) throw new Error("Failed to load cash flow intelligence.");
    return res.json();
  },
};
