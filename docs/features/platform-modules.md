# Platform Modules Guide

FINORA organizes personal financial management into focused modules coordinated by `frontend/src/components/layout/AppShell.tsx` and powered by backend intelligence services.

---

## 1. Financial Command Centre (Dashboard / Overview)
- **Metrics:** Total income, gross expenses, refunds, refund-adjusted net expenses, net cash flow, savings rate, verified account balances, uncategorized/needs-review counts.
- **Interactive Visualizations:**
  - **Cash Flow Chart:** Decoupled historical range (`3M`, `6M`, `12M`) with automatic daily fallback when monthly history has $\le 1$ bucket, plus clickable Peak Income, Peak Spend, and Best Net highlights.
  - **Spending Breakdown & Drill-Down:** Synchronized donut chart and ranked legend across Category, Merchant, and Payment Method modes with an inline `SpendingCategoryDetail` panel.
  - **Spending Rhythm:** 8-week (56-day) daily spending heatmap with hover readout and click-to-inspect day transactions.
  - **Recent Activity Feed & Needs Attention:** Date-grouped activity feed with inline `All`/`Income`/`Expenses`/`Refunds` filters and separated alerts for Needs Review, Budget Warnings, and Unusual Spending.

## 2. Transactions, CSV Import & Review Center
- **CSV Statement Import (`POST /api/v1/transactions/import`):** Parses Indian bank/UPI/card CSV statements, normalizes payment rails, deduplicates via SHA-256 `dedupe_key`, detects internal transfers, and links refunds.
- **Review Queue (`GET /api/v1/transactions/review-queue`):** Surfaces low-confidence or uncategorized transactions for single (`POST /api/v1/transactions/{id}/correct`) or bulk correction (`POST /api/v1/transactions/bulk-correct`), recording `UserCorrection` rules for future imports.

## 3. Smart Budgets & Safe-to-Spend
- **Smart Budgets (`backend/app/services/budget_intelligence.py`):** Tracks budget limit, gross vs. refund-adjusted net spending, utilization %, daily/monthly spending velocity, projected period-end spend, and overspend warnings.
- **Safe-to-Spend (`GET /api/v1/analytics/safe-to-spend/intelligence`):** Computes liquid cash / remaining runway without fabricating unknown opening balances.

## 4. Recurring Payments, Goals & Simulator
- **Recurring Payments (`GET /api/v1/recurring/intelligence`):** Identifies verified recurring commitments and upcoming outflows.
- **Savings Goals & Contributions (`GET/POST /api/v1/goals`, `POST /api/v1/goals/{id}/contributions`):** Tracks goal targets and contribution history.
- **What-If Simulator (`POST /api/v1/simulator/savings`, `POST /api/v1/budgets/simulate`):** Deterministic scenario modeling for category reductions and savings trajectories.

## 5. ORION / ARIA Financial Assistant
- **Grounded Copilot (`POST /api/v1/aria/ask`, `POST /api/v1/aria/chat`):** Uses `backend/app/services/aria_copilot.py` and `backend/app/intelligence/aria_fallback.py` to answer user questions from grounded SQLAlchemy metrics.
- When `AI_ENABLED=false` or no provider key is configured, ARIA falls back deterministically with zero external LLM calls.
