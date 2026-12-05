# FINORA — PRODUCT-LED DASHBOARD REDESIGN REPORT
## Module 1: Financial Command Centre

**Date**: 2026-11-28  
**Scope**: Dashboard module only (renamed from Overview → Dashboard). No other modules were redesigned in this phase.

---

## 1. Previous Dashboard Problems

1. **Unclear Information Hierarchy**: Contained an oversized welcome banner, mixed Net Worth/Health Score cards even when no accounts were linked, and lacked a single plain-language "Money Story" answering what happened during the period.
2. **Count Discrepancies vs. Ledger**: Dashboard defaulted to current month (`this_month`) without surfacing active period bounds, verified vs. excluded transfer/needs-review counts, or total ledger entries.
3. **USD Default Bias**: Defaulted to `USD` (`$`) in fallbacks when currency was absent.
4. **Missing Analytical Depth**: Lacked side-by-side Cash Flow vs. Spending Breakdown (Category / Merchant / Payment Method), "One Thing Worth Noticing", period-over-period comparisons, separated confirmed/paid/unpaid recurring commitments, and classification quality / forecast transparency.

---

## 2. New Product Logic & Information Hierarchy

Built around the five core user questions:
1. **What is happening to my money?** → Compact `DashboardHeader` + `FinancialSummaryHero` (**Net Cash Flow = Verified Income − Net Expenses**, plain-language surplus/deficit summary, and 3 supporting metrics: **Money Received**, **Money Spent**, **Savings Rate**).
2. **Where is my money going?** → Side-by-side 50/50 **Cash Flow** (`CashFlowChart`) and **Where Your Money Goes** (`SpendingBreakdownChart` with Category / Merchant / Payment Method modes).
3. **Am I doing better or worse?** → `InsightOfThePeriod` (**One Thing Worth Noticing**) + `DashboardFirstScroll` (**Your Spending Habits** & **How This Period Compares**).
4. **What payments or financial commitments are coming?** → **Coming Up** (separating unpaid vs. already-paid recurring commitments), **Budget Progress**, and **Goals You're Working Toward**.
5. **What needs my attention?** → `DashboardSecondScroll` (**Unusual Spending**, **Data & Categorization Quality**, **Cash-Flow Forecast**, **Financial Resilience**).

---

## 3. Exact First-Screen Layout (Above the Fold)

1. **Compact Header (`DashboardHeader`)**: `"Dashboard"`, subtitle `"Your financial picture, clearly understood."`, active period pill, active currency pill, last-updated timestamp, Reporting Period selector (default **This Month**; also Last Month, Last 3 Months, Last 6 Months, This Year, Overall, Custom Range), Refresh, Add Transaction, and Ask ORION shortcut.
2. **Primary Money Story + 3 Supporting Cards (`FinancialSummaryHero`)**: 5-column Net Cash Flow hero + 7-column 3-card grid (**Money Received**, **Money Spent**, **Savings Rate**).
3. **Two Equal-Height Side-by-Side Charts**: `CashFlowChart` (left, 50%) + `SpendingBreakdownChart` (right, 50%).
4. **Single Highlighted Insight (`InsightOfThePeriod`)**: Compact `"One Thing Worth Noticing"` banner with supporting stat and drill-down button.

---

## 4. Components Created & Changed

- **Created**:
  - `frontend/src/components/dashboard/DashboardPeriodUtils.ts`
  - `frontend/src/components/dashboard/DashboardHeader.tsx`
  - `frontend/src/components/dashboard/FinancialSummaryHero.tsx`
  - `frontend/src/components/dashboard/CashFlowChart.tsx`
  - `frontend/src/components/dashboard/SpendingBreakdownChart.tsx`
  - `frontend/src/components/dashboard/InsightOfThePeriod.tsx`
  - `frontend/src/components/dashboard/DashboardFirstScroll.tsx`
  - `frontend/src/components/dashboard/DashboardSecondScroll.tsx`
- **Updated**:
  - `frontend/src/components/dashboard/OverviewView.tsx` (refactored as modular Dashboard orchestrator)
  - `frontend/src/components/layout/PremiumSidebar.tsx` (renamed `"Overview"` → `"Dashboard"`)
  - `frontend/src/components/layout/AppShell.tsx` (passed `safeToSpend`, `goals`, `insights`, `recurring` to `OverviewView`)

---

## 5. Backend Endpoints Consumed

- `GET /api/v1/analytics/overview/intelligence` (authoritative SQL overview, verified account balances, period-over-period comparisons, forecast, Safe-to-Spend)
- `GET /api/v1/analytics/cash-flow/intelligence` (SQL-aggregated `day`/`week`/`month` series, category contribution, merchant contribution, payment-rail breakdown)
- `GET /api/v1/transactions/summary` (equivalent previous-period category comparison)
- Existing user-scoped `accounts`, `budgets`, `goals`, `insights`, `recurring`, and `transactions` state from `AppShell`.

---

## 6. Financial Calculations & Definitions

- **Net Cash Flow** = `Verified Income − Net Expenses` (never labeled net worth, bank balance, or Safe to Spend).
- **Net Expenses** = `max(0, Gross Expenses − Refunds)`.
- **Savings Rate** = `(Net Cash Flow / Verified Income) * 100` (shows `—` when verified income `<= 0`).
- **Exclusions**: Transfers and `NEEDS_REVIEW` transactions are excluded from verified income/expense totals and breakdowns.

---

## 7. Chart Interactions

- **Cash Flow (`CashFlowChart`)**: Toggle `day`/`week`/`month` interval; toggle Income (blue), Expenses (coral/red), and Net Cash Flow (teal) series; hover tooltips with exact currency values; click daily bars to drill down to Transactions; data-grounded summary below.
- **Spending Breakdown (`SpendingBreakdownChart`)**: Switch between **Category** (default), **Merchant**, and **Payment Method** (showing only rails present in user data); hover slices for center readout (name, amount, %, tx count); click slice/row to drill down; toggle grouping for `> 7` items; `"View Transactions"` link.

---

## 8. Currency Fixes

- Default currency preference is `INR` (`₹` with `en-IN` Indian grouping via `formatCurrency` / `formatCompactCurrency`).
- Multi-currency datasets display a currency selector in `DashboardHeader`; INR and USD are never summed together, and foreign currencies preserve their native symbol/code.

---

## 9. Data Reconciliation Results

- `FinancialSummaryHero` explicitly displays:
  - Active reporting period (`bounds.label`) and currency (`activeCurrency`)
  - `verifiedCount` (`total_ledger_entries - TRANSFER - NEEDS_REVIEW`)
  - `excludedTransferCount` and `needsReviewCount`
- `DashboardSecondScroll` (`Data & Categorization Quality`) shows Verified, Needs Review, and Categorization Coverage %, matching the backend SQL ledger counts used by Transactions.

---

## 10. Test & Verification Results

- **ESLint (`npx eslint` on all 10 Dashboard/Sidebar files)**: Exit code `0` — **0 errors, 0 warnings**.
- **Frontend Production Build (`frontend/npm run build`)**: Exit code `0` — Next.js 16.4.6 (Turbopack) compiled and TypeScript type-check passed cleanly.
- **Live Server Health Check**:
  - `GET http://localhost:3000/` → HTTP `200`
  - `GET http://127.0.0.1:8000/api/health` → HTTP `200` (`{"status": "healthy"}`)

---

## 11. Screenshots of the Completed Dashboard

- **Status**: Live browser screenshot capture via `chrome_devtools` MCP could not be executed in this environment because Google Chrome was not running with remote debugging enabled (`Could not find DevToolsActivePort for chrome at C:\Users\HP\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`).
- Once Chrome remote debugging is enabled (`chrome://inspect/#remote-debugging`), `http://localhost:3000` is live and ready for visual capture.

---

## 12. Remaining Limitations & Backend Dependencies

1. **Previous-Period Category Comparison**: Requires an extra `GET /api/v1/transactions/summary` call for the previous period when `hasEquivalentPrevious` is true; could be bundled into `/api/v1/analytics/overview/intelligence` in a future optimization.
2. **Essential vs. Discretionary Filter**: Not shown because the current backend category taxonomy does not yet carry an authoritative `essential`/`discretionary` flag per category.
3. **Browser Screenshots**: Pending Chrome remote debugging availability as noted in Section 11.
