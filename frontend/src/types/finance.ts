export type NavTab =
  | "overview"
  | "cashflow"
  | "safetospend"
  | "simulate"
  | "activity"
  | "aria"
  | "transactions"
  | "spending"
  | "merchants"
  | "review"
  | "analytics"
  | "insights"
  | "budgets"
  | "goals"
  | "simulator"
  | "settings";

export interface Transaction {
  id: string;
  date: string;
  relativeDate?: string; // e.g. "Today · Income", "Yesterday · Subscription"
  amount: number; // positive = income, negative = expense
  currency?: string;
  description: string;
  category: string;
  subcategory?: string | null;
  classificationSource?: string | null;
  isBusiness?: boolean;
  aiSuggestionStatus?: string | null;
  confidence?: number | null;
  reviewRequired?: boolean;
  merchant: string;
  account: string;
  accountId?: string;
  type: "income" | "expense";
  classificationStatus?: "INCOME" | "EXPENSE" | "TRANSFER" | "REFUND" | "NEEDS_REVIEW";
  isTransfer?: boolean;
  isRefund?: boolean;
  paymentMethod?: string | null;
  referenceId?: string | null;
  refundOfTransactionId?: number | null;
  status: "completed" | "pending";
  tags?: string[];
  notes?: string;
}

export interface Account {
  id: string;
  name: string;
  type: "checking" | "savings" | "investment" | "credit";
  balance: number | null;
  currency?: string;
  institution: string;
  mask: string;
}

export interface BudgetCategory {
  id: string;
  category: string;
  allocated: number;
  spent: number;
  period?: "monthly" | "weekly" | "yearly";
  remainingAmount?: number;
  utilizationPercentage?: number;
  overBudget?: boolean;
  warning?: boolean;
  color?: string;
  iconName?: string;
}

export interface SavingsGoal {
  id: string;
  title: string;
  category: string;
  targetAmount: number;
  currentAmount: number;
  deadline: string;
  monthlyContribution: number;
  priority?: "low" | "medium" | "high";
  status?: "active" | "completed" | "paused";
  remainingAmount?: number;
  progressPercentage?: number;
  requiredMonthlySavings?: number | null;
  estimatedCompletion?: string | null;
  color: string;
}

export interface FinancialInsight {
  id: string;
  type: "warning" | "alert" | "positive" | "info";
  backendType?: string;
  severity?: string;
  confidence?: string;
  title: string;
  description: string;
  impactAmount?: number;
  metric?: string;
  metricLabel?: string;
  category?: string;
  timestamp: string;
  actionableText?: string;
}

export interface RecurringPayment {
  id: string;
  merchant: string;
  category: string;
  amount: number;
  frequency: "Monthly" | "Annual";
  nextDue: string;
  status: "active" | "flagged_unused" | "price_increase";
  annualizedCost: number;
}

export interface CategorySpendStat {
  category: string;
  amount: number;
  percentage: number;
  budget: number;
  color: string;
  changePct: number;
}

export interface CashFlowMonth {
  month: string;
  income: number;
  expenses: number;
  netSavings: number;
}
