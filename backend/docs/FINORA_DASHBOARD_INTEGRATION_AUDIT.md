# FINORA — Dashboard Backend Integration Audit

**Audit Scope**: Full-stack read-only inspection of `frontend/src/` and `backend/app/main.py` (`/` dashboard, all 10 navigation tabs, modals/drawers, `finoraApi`, and backend `/api/*` + `/api/v1/*` endpoints).  
**Code Changes**: None (audit only).

---

## 1. Executive Summary

FINORA has a **mature, authenticated FastAPI backend** (45+ endpoints across `/api/*` compatibility routes and `/api/v1/*` versioned routes, all gated by `get_current_user` with user-scoped SQLAlchemy queries). However, the Next.js frontend dashboard is **only partially connected** to it:

- **Live & Authenticated (Read-mostly)**: `TransactionsView` (`GET /api/transactions`), `SettingsView` health check (`GET /api/health`) and CSV export, and `AriaView` / `AriaDrawer` chat (`POST /api/chat`) hit real backend endpoints with `credentials: "include"`.
- **Silent Mock Fallbacks on Empty/New Accounts**: `AnalyticsView`, `BudgetsView`, `SavingsGoalsView`, and `InsightsView` import `@/lib/mockData` and silently render **Alex Morgan demo data** (`MOCK_CASH_FLOW`, `MOCK_CATEGORY_STATS`, `MOCK_BUDGETS`, `MOCK_GOALS`, `MOCK_INSIGHTS`, `MOCK_RECURRING`) whenever the authenticated user's backend array is `[]` (e.g., any newly registered user).
- **Completely Hardcoded / Local-Only Views**: `OverviewView` hardcodes Net Worth (`$48,562.00`), Monthly Inflow (`$8,400.00`), Monthly Outflow (`$3,210.00`), greeting (`Good morning, Alex.`), and category bars. `SafeToSpendView` hardcodes `daysInMonth = 30`, `currentDay = 22`, and 3 fake upcoming bills. `SimulatorView` and `SimulatorModal` run local-only JS compounding on hardcoded `CATEGORIES` without calling `/api/v1/simulator/savings` or `/api/simulate`.
- **Broken / Non-Persistent Mutations**:
  - `finoraApi.addTransaction()` sends a hardcoded `account_id: "acc_chk_01"` (`api.ts:323`), which **raises an unhandled `500 ValueError: Account 'acc_chk_01' not found`** in `backend/app/services/pipeline.py:307` for any new user — yet `api.ts:339` silently appends the unsaved transaction to `localTransactions` anyway.
  - `finoraApi.updateBudget()`, `finoraApi.updateGoalProgress()`, and `finoraApi.cancelRecurring()` mutate only in-memory arrays in `api.ts` and never call backend `PUT`/`POST` endpoints.

**Honest Verdict**: **Partially backend-integrated** (with strong backend coverage, but heavy reliance on frontend demo fallbacks, hardcoded overview metrics, and non-persistent mutations).

---

## 2. Feature-by-Feature Integration Table

| Feature | Frontend Component | API Endpoint Called | Backend Implementation | Data Source | Auth Status | Integration Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Overview KPIs (Net Worth, Inflow, Outflow, Savings Rate)** | `OverviewView.tsx` | None (`accounts` & `/api/v1/analytics/overview` not called) | `GET /api/v1/analytics/overview`, `GET /api/accounts` exist | Hardcoded constants (`48562`, `8400`, `3210`) | N/A | **Hardcoded / Demo** |
| **Overview Cash Flow Chart** | `OverviewView.tsx` | `GET /api/v1/analytics/cash-flow` (via `AppShell`) | `cash_flow()` (`main.py:670`) | Real DB when non-empty; `fallbackChart` when `[]` | Cookie (`include`) | **Partial (falls back to mock)** |
| **Overview Recent Transactions** | `OverviewView.tsx` | `GET /api/transactions` (via `AppShell`) | `api_transactions()` (`main.py:139`) | Real DB (empty `[]` for new user) | Cookie (`include`) | **Live (Read)** |
| **Transactions List, Search, Filter, Export** | `TransactionsView.tsx` | `GET /api/transactions` | `api_transactions()` (`main.py:139`) | Real DB; client-side filter/sort/CSV | Cookie (`include`) | **Live (Read-only, unpaginated)** |
| **Transaction Creation** | `AddTransactionModal.tsx` -> `api.ts` | `POST /api/transactions` | `api_create_transaction()` (`main.py:184`) | **Fails 500** for users without `acc_chk_01`; pushed to `localTransactions` | Cookie (`include`) | **Broken for new users** |
| **Transaction Edit / Delete / CSV Import / Review** | None in UI | None (`PUT`/`DELETE`/`import`/`correct` unused) | `/api/v1/transactions/*` (`main.py:558-643`) | Backend ready; no UI | N/A | **Not integrated** |
| **Analytics Cash Flow & Category Stats** | `AnalyticsView.tsx` | `GET /api/v1/analytics/cash-flow`, `GET /api/categories` | `cash_flow()` (`main.py:670`), `api_categories()` (`main.py:233`) | Real DB when non-empty; **falls back to `MOCK_*`** when `[]`; `changePct` schema mismatch | Cookie (`include`) | **Partial (mock fallback + schema mismatch)** |
| **Budgets List & Progress** | `BudgetsView.tsx` | `GET /api/categories` (not `/api/v1/budgets`) | `api_categories()` (`main.py:233`) | Real spend when non-empty; **falls back to `MOCK_BUDGETS`** when `[]` | Cookie (`include`) | **Partial (mock fallback)** |
| **Budget Edit / Create / Delete** | `BudgetsView.tsx` -> `api.ts` | None (local memory only) | `/api/v1/budgets*` (`main.py:745-785`) | `localBudgets` array in memory | N/A | **Local-only (non-persistent)** |
| **Safe to Spend** | `SafeToSpendView.tsx` | None (`/api/v1/analytics/safe-to-spend` unused) | `get_safe_to_spend_v1()` (`main.py:700`) | Hardcoded `currentDay=22`, `daysInMonth=30`, 3 fake bills + `budgets` prop | N/A | **Hardcoded / Local math** |
| **Savings Goals List & Create** | `SavingsGoalsView.tsx` | `GET /api/goals`, `POST /api/goals` | `api_goals()` (`main.py:267`), `api_create_goal()` (`main.py:289`) | Real DB when non-empty; **falls back to `MOCK_GOALS`** when `[]` | Cookie (`include`) | **Partial (mock fallback)** |
| **Savings Goal Contributions** | `SavingsGoalsView.tsx` -> `api.ts` | None (`POST /api/v1/goals/{id}/contributions` unused) | `add_contribution` (`main.py:851`) | `localGoals` array in memory | N/A | **Local-only (non-persistent)** |
| **Savings Simulator** | `SimulatorView.tsx`, `SimulatorModal.tsx` | None (`/api/v1/simulator/savings` & `/api/simulate` unused) | `api_simulate()` (`main.py:379`), `main.py:866` | Hardcoded `CATEGORIES` + local JS loop | N/A | **Local-only / Demo** |
| **Insights & Anomalies** | `InsightsView.tsx`, `NotificationsDrawer.tsx` | `GET /api/v1/insights` | `insights_v1()` (`main.py:971`) | **Schema mismatch** (unmapped fields) + **falls back to `MOCK_INSIGHTS`** when `[]` | Cookie (`include`) | **Broken schema + mock fallback** |
| **Recurring Subscriptions** | `InsightsView.tsx` | `GET /api/subscriptions` | `api_subscriptions()` (`main.py:329`) | Real DB when non-empty; **falls back to `MOCK_RECURRING`** when `[]`; cancel is local-only | Cookie (`include`) | **Partial (mock fallback + local cancel)** |
| **Behavior, Data Quality, Forecast, ML Shadow** | None in UI | None | `/api/v1/intelligence/*`, `/api/v1/ml/shadow-metrics` (`main.py:999-1074`) | Backend ready; no UI | N/A | **Not integrated** |
| **ARIA Assistant Chat** | `AriaView.tsx`, `AriaDrawer.tsx` | `POST /api/chat` | `api_chat()` (`main.py:383`) -> `aria_service` | Real deterministic backend (`200`); **hardcoded Alex fallback** on error + hardcoded side panel | Cookie (`include`) | **Partial (live chat, hardcoded cards/fallback)** |
| **ARIA Advisor Card** | `AriaAdvisorCard.tsx` | None | N/A | Hardcoded `"November Plan Review"` text | N/A | **Hardcoded** |
| **Settings Health & Export** | `SettingsView.tsx` | `GET /api/health` | `api_health()` (`main.py:105`) | Real DB health check + `getTransactions()` CSV export | Public `/api/health`, Cookie for txs | **Live** |

---

## 3. Mock Data, Hardcoded Values & Frontend-Only Calculations

- **`frontend/src/components/dashboard/OverviewView.tsx`**:
  - Lines 56–63: `fallbackChart` with 6 hardcoded months (`Jun`–`Nov`, `$8,400` income, `$3,210` expenses).
  - Lines 68–72: `totalNetWorth = 48562.0`, `monthlyInflow = 8400.0`, `monthlyOutflow = 3210.0`.
  - Lines 75–80: Hardcoded `categories` breakdown (`Bills & commitments: 2100`, `Dining & food: 780`, `Shopping & apparel: 660`, `Transit & rides: 340`).
  - Lines 93, 96, 132, 150, 186: Hardcoded `"Good morning, Alex."`, `"All 4 accounts verified"`, `"+$2,310 (4.9%) this month"`, `"Bi-weekly principal retainer"`, `"+$5,190 net saved this month"`.
- **`frontend/src/components/analytics/AnalyticsView.tsx`**:
  - Line 19: Imports `MOCK_CASH_FLOW, MOCK_CATEGORY_STATS` from `@/lib/mockData`.
  - Lines 47–48: `const rawCf = cashFlow.length > 0 ? cashFlow : MOCK_CASH_FLOW;` and `const cats = categoryStats.length > 0 ? categoryStats : MOCK_CATEGORY_STATS;`.
- **`frontend/src/components/budgets/BudgetsView.tsx`**:
  - Line 7: Imports `MOCK_BUDGETS`.
  - Line 28: `const data = budgets.length > 0 ? budgets : MOCK_BUDGETS;`.
- **`frontend/src/components/safetospend/SafeToSpendView.tsx`**:
  - Lines 33–34: Hardcoded `daysInMonth = 30`, `currentDay = 22`.
  - Lines 49–53: Hardcoded `upcomingCommitments` (`Apple Services`, `Equinox`, `AWS`).
  - Lines 37–62: Entire calculation done locally from `budgets` prop instead of `GET /api/v1/analytics/safe-to-spend`.
- **`frontend/src/components/goals/SavingsGoalsView.tsx`**:
  - Line 7: Imports `MOCK_GOALS`.
  - Line 32: `const data = goals.length > 0 ? goals : MOCK_GOALS;`.
- **`frontend/src/components/simulator/SimulatorView.tsx` & `SimulatorModal.tsx`**:
  - `SimulatorView.tsx` lines 19–24: Hardcoded `CATEGORIES` (`dining: 780`, `shopping: 660`, `subscriptions: 207`, `transport: 340`).
  - `SimulatorView.tsx` lines 39–68 & `SimulatorModal.tsx` lines 39–50: Local compound interest loops instead of `POST /api/v1/simulator/savings`.
- **`frontend/src/components/insights/InsightsView.tsx`**:
  - Line 19: Imports `MOCK_INSIGHTS, MOCK_RECURRING`.
  - Lines 38–39: `const insightData = insights.length > 0 ? insights : MOCK_INSIGHTS;` and `const recurringData = recurring.length > 0 ? recurring : MOCK_RECURRING;`.
- **`frontend/src/components/aria/AriaView.tsx`, `AriaDrawer.tsx`, `AriaAdvisorCard.tsx`**:
  - `AriaView.tsx` lines 88–97 & 116: Hardcoded fallback replies (`11.2 months`, `$39,320.50`, `$48,562`, `61.8%`, `Bloomberg Terminal $79.99/mo`).
  - `AriaView.tsx` lines 276–286: Hardcoded right-rail metrics (`+$5,190.00 / month`, `+$8,400 income vs $3,210 expenses`, `11.2 Months`).
  - `AriaDrawer.tsx` lines 60–67 & 83: Hardcoded fallback replies (`11.2 months`, `$5,190`).
  - `AriaAdvisorCard.tsx` line 56: Hardcoded `"November Plan Review: Dining velocity is tracking 18% higher than projected..."`.
- **`frontend/src/lib/api.ts`**:
  - Line 323: Hardcoded `account_id: "acc_chk_01"` in `addTransaction()`.
  - Lines 371–378 (`updateBudget`), 442–449 (`updateGoalProgress`), 500–503 (`cancelRecurring`): In-memory array mutations only.
- **Legacy / Unused Components with Hardcoded Data**:
  - `FigmaHeader.tsx:21-24`, `FigmaSidebar.tsx:137`, `Sidebar.tsx:191-192` still contain `"Alexander Laurent"` / `48562.0` / `61.8` (not rendered by `AppShell`, but still present in `src/components/`).

---

## 4. API Contract Mismatches & Missing Integrations

1. **`POST /api/transactions` Account Ownership Crash (`P0` / `P1`)**:
   - `api.ts:323` hardcodes `account_id: "acc_chk_01"`.
   - Verified via `TestClient`: for a newly registered user with no `"acc_chk_01"` account, `backend/app/services/pipeline.py:307` raises `ValueError: Account 'acc_chk_01' not found` (HTTP 500). `api.ts:339` then silently adds the failed transaction to `localTransactions`.
   - Furthermore, there is **no UI to create an Account** (`POST /api/v1/accounts`), nor does `AddTransactionModal` load `finoraApi.getAccounts()`.
2. **`GET /api/v1/insights` Schema Mismatch (`P1`)**:
   - Backend (`main.py:978-997`) returns `{ type, title, explanation, message, supporting_data, relevant_period, period, impact_amount, severity, confidence, related_category, merchant, recommendation, action, status, date, values }`.
   - Frontend `FinancialInsight` (`types/finance.ts:60-70`) expects `{ id, type, title, description, metric?, metricLabel?, category?, timestamp, actionableText? }`.
   - `api.ts:461` assigns `localInsights = data` without mapping fields, leaving `id`, `description`, `timestamp`, and `actionableText` undefined.
3. **`GET /api/v1/analytics/cash-flow` Date Range Mismatch (`P1`)**:
   - `api.ts:507` calls `/api/v1/analytics/cash-flow` with **no query params**.
   - Backend (`main.py:673-674`) defaults `start_date` to the 1st of the current month (`date.today().replace(day=1)`), returning at most **1 month** instead of the 6–12 months expected by `OverviewView` and `AnalyticsView`.
4. **`GET /api/categories` `change_pct` vs `changePct` (`P2`)**:
   - Backend (`main.py:262`) returns `change_pct` (snake_case); `api.ts:555` reads `c.changePct` (camelCase), which is always `0`.
5. **Budgets Endpoint Mismatch (`P1`)**:
   - `api.ts:346` calls `GET /api/categories` instead of `GET /api/v1/budgets`, so budgets with zero spend never appear, and `updateBudget()` never calls `PUT /api/v1/budgets/{budget_id}` or `POST /api/v1/budgets`.
6. **Goals ID Format Mismatch (`P1`)**:
   - `GET /api/goals` (`main.py:276`) returns `"id": f"goal_{g.id}"`, whereas `POST /api/v1/goals/{goal_id}/contributions` (`main.py:851`) expects an integer `goal_id`.
7. **Unused Backend Endpoints**:
   - Accounts CRUD (`/api/v1/accounts*`), Transactions Edit/Delete/Import/Review (`/api/v1/transactions/*`), Analytics Overview (`/api/v1/analytics/overview`), Safe-to-Spend (`/api/v1/analytics/safe-to-spend`), Financial Health (`/api/v1/analytics/financial-health`), Budgets CRUD (`/api/v1/budgets*`), Goal Contributions (`/api/v1/goals/{id}/contributions`), Simulator (`/api/v1/simulator/savings`), Intelligence (`/api/v1/intelligence/behavior`, `data-quality`, `forecast`), and ML Shadow Metrics (`/api/v1/ml/shadow-metrics`).

---

## 5. Security, Data Isolation & Caching Concerns

- **Authentication & User Scoping (Intact on Backend)**: Every data route in `backend/app/main.py` (`/api/*` and `/api/v1/*`) depends on `get_current_user` and scopes queries by `user_id`. No unauthenticated data endpoints were found (only `/api/health`, `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/logout` are public).
- **Frontend Session Isolation (Intact)**: `AppShell` keys `<AppContent key={user.id} />`, `<AriaView>`, and `<AriaDrawer>` on `user.id`, and `finoraApi.clearSessionCache()` clears module-level arrays on `login()`, `logout()`, and `401`.
- **Silent Demo Data Leakage Risk (`P0` Financial Correctness)**: Because `OverviewView`, `AnalyticsView`, `BudgetsView`, `SavingsGoalsView`, `InsightsView`, and `AriaView`/`AriaDrawer` fall back to `MOCK_*` or hardcoded Alex Morgan numbers when backend arrays are empty (`[]`) or requests fail, a **new authenticated user sees fabricated balances (`$48,562.00`), income (`$8,400`), and alerts (`Bloomberg Terminal $79.99/mo`)** presented as their own verified ledger.
- **ARIA Empty-State Boilerplate (`P2`)**: Verified via `TestClient` that `POST /api/chat` for a fresh user with 0 transactions returns `"Strong liquid cash reserves of $0.00"` and `"Consistent net monthly surplus generating 0.0% savings rate"` in `grounded_metrics.strengths`.

---

## 6. Prioritized Issues

### P0 — Critical Security or Financial Correctness
1. **Remove all `MOCK_*` fallbacks and hardcoded Alex Morgan financial figures** from `OverviewView`, `AnalyticsView`, `BudgetsView`, `SavingsGoalsView`, `InsightsView`, `AriaView`, `AriaDrawer`, and `AriaAdvisorCard` — render honest empty/zero states when a user has no data.
2. **Fix `POST /api/transactions` crash & silent fake persistence**: Load user accounts from `GET /api/v1/accounts` (and provide account creation via `POST /api/v1/accounts`), stop hardcoding `account_id: "acc_chk_01"`, and throw/surface API errors instead of pushing failed writes into `localTransactions`.

### P1 — Core Functionality Broken
3. **Wire `OverviewView` to real backend endpoints**: Fetch `GET /api/v1/accounts`, `GET /api/v1/analytics/overview`, and `GET /api/v1/analytics/financial-health` instead of hardcoded constants.
4. **Fix `GET /api/v1/analytics/cash-flow` date range**: Pass explicit `start_date` (6 or 12 months back) and `end_date` from `finoraApi.getCashFlow()`.
5. **Persist Budget & Goal mutations**: Connect `BudgetsView` to `GET/POST/PUT/DELETE /api/v1/budgets` and `SavingsGoalsView` deposits to `POST /api/v1/goals/{id}/contributions` (using numeric IDs).
6. **Fix `GET /api/v1/insights` schema mapping** in `api.ts` so `description`, `metric`, `category`, `timestamp`, and `actionableText` map from backend fields (`explanation`/`message`, `impact_amount`, `related_category`, `date`, `recommendation`).

### P2 — Incomplete Integration
7. **Connect `SafeToSpendView`** to `GET /api/v1/analytics/safe-to-spend` (removing hardcoded `currentDay=22`, `daysInMonth=30`, and fake bills).
8. **Connect `SimulatorView` & `SimulatorModal`** to `POST /api/v1/simulator/savings` and real user category spend.
9. **Add Transactions Edit, Delete, CSV Import, and Review Queue UI** backed by `/api/v1/transactions/*`.
10. **Map `change_pct` -> `changePct`** in `finoraApi.getCategoryStats()` and guard division by zero when `cfData.length === 0` in `AnalyticsView`.
11. **Integrate `/api/v1/intelligence/*` (behavior, data-quality, forecast)** into Insights/Analytics and improve `aria_copilot.py` empty-ledger messaging.

### P3 — Polish & Optimization
12. **Server-side pagination & filtering** in `TransactionsView` using `/api/v1/transactions` query parameters.
13. **Remove unused legacy components** (`FigmaHeader.tsx`, `FigmaSidebar.tsx`, `Sidebar.tsx`, `mockData.ts`) and resolve remaining 8 pre-existing ESLint errors.

---

## 7. Recommended Implementation Sequence (Independently Testable)

1. **Step 1 — Honest Empty States & Error Surfacing**: Remove `MOCK_*` fallbacks across all views + surface API errors in `api.ts` instead of silent local fallback. *Test*: Fresh user sees `$0.00` / empty states with zero Alex Morgan data.
2. **Step 2 — Accounts + Transaction Creation Fix**: Add Account selector/creation (`GET/POST /api/v1/accounts`) to `AddTransactionModal` and remove hardcoded `acc_chk_01`. *Test*: Fresh user creates an account, records a transaction, reloads page, and sees it persisted in DB.
3. **Step 3 — Overview & Cash Flow Range Wiring**: Connect `OverviewView` to `/api/v1/accounts` + `/api/v1/analytics/overview` + `/api/v1/analytics/financial-health`, and pass 6m/12m `start_date`/`end_date` to `/api/v1/analytics/cash-flow`. *Test*: KPIs and chart match DB transactions across reloads.
4. **Step 4 — Budgets & Goals Persistence**: Migrate `finoraApi` budgets to `/api/v1/budgets*` and goal deposits to `/api/v1/goals/{id}/contributions`. *Test*: Budget edits and goal deposits survive page reload.
5. **Step 5 — Safe-to-Spend, Insights Schema & Simulator**: Wire `SafeToSpendView` to `/api/v1/analytics/safe-to-spend`, fix `getInsights()` field mapping, and connect `SimulatorView` to `/api/v1/simulator/savings`. *Test*: Each tab reflects real DB calculations.
6. **Step 6 — Full Transaction Lifecycle & Intelligence**: Add Transaction edit/delete/CSV import/review queue UI and surface behavior/data-quality/forecast endpoints. *Test*: End-to-end CRUD + CSV import + intelligence verification.
