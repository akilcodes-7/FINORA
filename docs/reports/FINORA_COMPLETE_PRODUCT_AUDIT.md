# FINORA — Phase 0: Complete Product & Codebase Audit

**Audit Date**: 2026-11-28  
**Scope**: Full-stack audit of all 10 FINORA modules, shared AI/ML/financial services, database models, authentication, and test coverage prior to Phase 1–9 platform transformation.

---

## 1. Platform Architecture Snapshot

- **Frontend (`frontend/src`)**: Next.js 16.4.6 (App Router + Turbopack), React, TypeScript, Tailwind CSS, Framer Motion, Recharts. Primary shell is `AppShell.tsx` + `PremiumSidebar.tsx` + `TopBar.tsx` (note: legacy `Sidebar.tsx`, `Header.tsx`, `FigmaSidebar.tsx`, `FigmaHeader.tsx`, `FigmaDashboardView.tsx` still exist in the repo as dead/unreferenced files).
- **Backend (`backend/app`)**: FastAPI + SQLAlchemy (`finora_postgres_test` PostgreSQL in dev, SQLite in unit tests), HTTP-only cookie + Bearer JWT auth (`get_current_user`), deterministic financial core (`financial_core.py`, `services/__init__.py`, `transaction_intelligence.py`, `pipeline.py`), ML Shadow Mode (`shadow_classifier.py`, V1 & V2), and Gemini provider (`ai_provider.py`, `gemini-3.5-flash-lite`).
- **Database Models (`backend/app/models.py`)**: `User`, `Account`, `Transaction`, `Budget`, `Goal`, `GoalContribution`, `UserCorrection`, `ImportBatch`, `ShadowPredictionLog`, `DeletionAuditLog`.
- **Test Baseline**: `145 passed, 4 skipped, 0 failed` (`pytest backend/tests`), live PostgreSQL integration verified, `npm run build` clean, Playwright E2E verified for auth, CSV import, and Clear All Data.

---

## 2. Module-by-Module Audit (All 10 Modules)

### Module 1: Overview (`OverviewView.tsx`)
- **Existing Functionality**: Displays Net Worth / Account Balance, Monthly Inflow, Monthly Outflow, Savings Rate, 6m/12m Cash Flow chart, Recent Transactions, and Budget Health summary.
- **Backend Data Sources**: `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/cash-flow`, `GET /api/accounts`, `GET /api/transactions`, `GET /api/v1/budgets`.
- **Frontend Data Sources**: `AppShell.tsx` passes `overview`, `cashFlow`, `transactions`, `budgets`, `accounts`.
- **Mock / Hardcoded Values**: None in `OverviewView.tsx` (`MOCK_*` removed; `mockData.ts` still exists in `src/lib/mockData.ts` unused by Overview).
- **Incorrect Calculations**: None observed; uses backend `overview` totals and `sumAccountBalances(accounts)` returning `null` when no accounts exist.
- **Currency Inconsistencies**: Uses `overview?.currency || transactions[0]?.currency || accounts[0]?.currency || "USD"`; however, mixed-currency portfolios return `null` totals without a dedicated mixed-currency selector banner.
- **Missing API Integrations**: No `/api/v1/analytics/financial-health` score widget, no `/api/v1/recurring/intelligence` upcoming commitments widget, and no inline alert banner for `needs_review_count > 0`.
- **Missing AI Capabilities**: No Gemini-generated executive summary or month-over-month narrative explanation.
- **Missing ML Capabilities**: Anomaly/forecast signals (`/api/v1/intelligence/behavior`, `/api/v1/intelligence/forecast`) are not surfaced on Overview.
- **UX Problems**: When no accounts are linked (`CSV`-only users), `"No accounts linked yet"` is shown, but there is no quick CTA to add/link an opening balance account or inspect net cash flow vs bank balance.
- **Security & Isolation**: Properly scoped via `get_current_user`; `401` clears `api.ts` session cache.
- **Test Coverage**: Covered by `test_chennai_250_csv_import.py`, `test_ledger_integrity.py`, and Playwright E2E.

### Module 2: Cash Flow (`AnalyticsView.tsx`)
- **Existing Functionality**: Period selector (`1M`, `3M`, `6M`, `1Y`, `Custom`), Period Inflow/Outflow/Net Retained/Savings Rate KPIs, Area/Bar Cash Flow chart, Category Spending bar chart, and Period Comparison table.
- **Backend Data Sources**: `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/cash-flow`, `GET /api/v1/analytics/spending-by-category`.
- **Frontend Data Sources**: Fetches directly on `range` change.
- **Mock / Hardcoded Values**: None.
- **Incorrect Calculations**: Uses backend values; however, if `overview.total_income === null` (mixed currency), UI defaults `totalIncome = 0` instead of showing `"Mixed Currency — Unavailable"`.
- **Currency Inconsistencies**: Fixed chart `tickFormatter` to use `formatCompactCurrency(..., displayCurrency)`, but lacks per-currency filtering when `mixed_currency === true`.
- **Missing API Integrations**: Missing merchant contribution breakdown, payment-rail breakdown (`UPI`, `NEFT`, `POS`, `ACH`), and forecast scenario overlays (`/api/v1/intelligence/forecast`).
- **Missing AI Capabilities**: No Gemini explanation of *why* cash flow or category spending changed compared to the prior period.
- **Missing ML Capabilities**: No behavioral/anomaly/forecast signals integrated into Cash Flow trends.
- **UX Problems**: Only 2 chart views; lacks drill-down from category bar -> underlying transactions.
- **Security & Isolation**: Authenticated and user-scoped.
- **Test Coverage**: Covered by `test_chennai_250_csv_import.py` and `test_financial_analytics.py`.

### Module 3: Transactions (`TransactionsView.tsx` + `ImportCsvModal.tsx` + `AddTransactionModal.tsx`)
- **Existing Functionality**: Search box, `All Entries | Income | Expense | Transfer | Refund` filter, Category filter, Sort dropdown, CSV Export, CSV Bank Statement Import modal, Add Transaction modal, and simple Transaction Audit Record modal.
- **Backend Data Sources**: `GET /api/transactions` (legacy unpaginated route!), `POST /api/transactions`, `POST /api/v1/transactions/import`.
- **Frontend Data Sources**: `transactions` array from `AppShell.tsx`.
- **Mock / Hardcoded Values**: None (removed `"across 4 institutions"`).
- **Incorrect Calculations**: Summary KPI bar (total transactions, income, expenses, transfers, refunds, uncategorized, needs review) is **missing** from the top of `TransactionsView`.
- **Currency Inconsistencies**: Per-row `tx.currency` is formatted properly with `₹`/`$`.
- **Missing API Integrations (Critical)**:
  - Uses legacy `GET /api/transactions` instead of `GET /api/v1/transactions` (which supports server-side search, date range, category, merchant, account, `review_required`, sorting, and pagination).
  - **Not wired**: `GET /api/v1/transactions/review-queue` (review queue UI), `POST /api/v1/transactions/{id}/correct` (category/merchant correction UI!), `PUT/DELETE /api/v1/transactions/{id}`, `GET /api/v1/ml/shadow-metrics`.
  - No Merchant Detail Drawer/View (total spent, tx count, average, trend, payment methods, recurring status).
  - Transaction detail modal does not display `reference_id`, `payment_method`, `refund_of_transaction_id`, ML prediction vs authoritative category, or Gemini `notes`/evidence!
- **Missing AI Capabilities**: Gemini reasoning evidence (`notes`) is stored in DB but not surfaced cleanly in the UI; no inline "Explain / Re-check with AI" or confirm/reject AI suggestion flow.
- **Missing ML Capabilities**: ML shadow prediction & confidence are logged in `ShadowPredictionLog` but invisible in Transaction Details; no bulk category correction or uncategorized review queue.
- **UX Problems**: Still behaves largely like a searchable table rather than a full transaction & merchant intelligence workspace.
- **Security & Isolation**: `user_id` enforced on all backend transaction routes.
- **Test Coverage**: Strong backend coverage (`test_chennai_250_csv_import.py`, `test_financial_intelligence_and_clear_data.py`, `test_advanced_ledger_integrity.py`) and Playwright E2E for CSV import.

### Module 4: Budgets (`BudgetsView.tsx`)
- **Existing Functionality**: Category budget CRUD (create, edit, delete), summary cards (Total Allocated, Consumed, Remaining), progress bars, warning/over-budget badges.
- **Backend Data Sources**: `GET/POST /api/v1/budgets`, `PUT/DELETE /api/v1/budgets/{id}`, `GET /api/v1/analytics/financial-health`.
- **Frontend Data Sources**: `budgets` from `AppShell.tsx`.
- **Mock / Hardcoded Values**: Hardcoded USD strings remain in validation/UI labels (`"$0.00"` at lines 123, 154, 449; `"Limit Amount ($)"` at line 543; `"Allocation Limit ($)"` at line 623; `"$"` prefix inside input boxes).
- **Incorrect Calculations**: `budget_row()` in `main.py` computes spending in `b.period` without filtering transactions by `b.currency` (risk if mixed currencies exist).
- **Currency Inconsistencies**: Input labels hardcode `($)` instead of active currency symbol (`₹` / `$`), and `BudgetIn` defaults to `"USD"` if `currency` is not passed from frontend.
- **Missing API Integrations**: No historical period comparison, spending velocity / projected month-end overrun (`forecast_month_end` exists in `main.py:1056` but is unused by BudgetsView!).
- **Missing AI Capabilities**: No Gemini explanation for why a budget is exceeded or AI-proposed budget adjustment scenarios.
- **Missing ML Capabilities**: No spending velocity / forecast signal shown per budget category.
- **UX Problems**: Lacks category spending velocity indicator and AI adjustment recommendations.
- **Security & Isolation**: Ownership verified (`b.user_id != current_user.id -> 403`).
- **Test Coverage**: `test_budgets_integration.py` (CRUD, spending, isolation); no Playwright E2E for Budgets with INR.

### Module 5: Safe to Spend (`SafeToSpendView.tsx`)
- **Existing Functionality**: Daily & monthly Safe-to-Spend headroom, breakdown of Month Income, Spent This Month, Committed Bills, Planned Savings, Liquid Reserves, Budget daily breakdown, and Recurring commitments list.
- **Backend Data Sources**: `GET /api/v1/analytics/safe-to-spend`, `GET /api/v1/analytics/overview`, `GET /api/v1/budgets`, `GET /api/subscriptions`, `GET /api/accounts`.
- **Frontend Data Sources**: `AppShell.tsx`.
- **Mock / Hardcoded Values**: None (fixed `"$0.00/day"` -> `${formatCurrency(0)}/day`).
- **Incorrect Calculations**: Backend double-counting of paid recurring bills was **fixed** in `financial_core.py` (`last_transaction < start_of_month`). However, `SafeToSpendView` still calls legacy `/api/subscriptions` instead of `/api/v1/recurring/intelligence` for recurring commitments display.
- **Currency Inconsistencies**: Formats with `safeToSpend.currency`; if `mixed_currency` is true (`safe_to_spend_daily === null`), UI falls back to `0` (`safeToSpend?.safe_to_spend_daily ?? 0`) instead of showing `"Unavailable (mixed currencies)"`.
- **Missing API Integrations**: Missing `/api/v1/recurring/intelligence` evidence/classification badges.
- **Missing AI Capabilities**: No interactive "Can I spend ₹X today?" AI simulation/explanation on this page.
- **Missing ML Capabilities**: Recurring bills are deterministic; no anomaly/spike warning on Safe-to-Spend.
- **UX Problems**: Should visually separate **(1) Verified Account Liquidity** vs **(2) Income-Based Estimated Discretionary Headroom** more distinctly so users with 0 linked accounts understand why liquidity is `"No accounts"` while daily headroom is populated.
- **Security & Isolation**: User-scoped.
- **Test Coverage**: `test_financial_analytics.py`, `test_financial_intelligence_and_clear_data.py` (`test_safe_to_spend_no_double_counting_paid_recurring_bills`).

### Module 6: Insights (`InsightsView.tsx`)
- **Existing Functionality**: Filterable insight cards (warning, alert, positive, info) and Recurring Payment list.
- **Backend Data Sources**: `GET /api/v1/insights` (combines `anomalies_v1` + `subscriptions_v1`), `GET /api/subscriptions`.
- **Frontend Data Sources**: `insights` & `recurring` from `AppShell.tsx`.
- **Mock / Hardcoded Values**: None in `InsightsView.tsx`; however, `backend/app/main.py` `/api/v1/insights` builds simple text strings without supporting transaction IDs, dismiss/confirm actions, or confidence/evidence metadata.
- **Incorrect Calculations**: `anomalies_v1` in `main.py:921` checks `detect_large_transaction` and `detect_category_spike`, but **does not exclude `NEEDS_REVIEW`** transactions!
- **Currency Inconsistencies**: `InsightsView` uses `currency` prop, but `main.py` `/api/v1/insights` formats or emits `impact_amount` without currency metadata.
- **Missing API Integrations**:
  - Not wired to `/api/v1/recurring/intelligence` (so 6-state recurring classes `confirmed_subscription`, `probable_subscription`, `recurring_utility_or_bill`, `repeated_ordinary_purchase`, `one_time_purchase`, `insufficient_evidence` and their `evidence` arrays are NOT shown in the UI!).
  - Missing endpoints to dismiss, confirm, or flag insights as incorrect.
  - Missing `/api/v1/intelligence/behavior` and `/api/v1/intelligence/data-quality` integration.
- **Missing AI Capabilities**: Insights are static templates; no Gemini explanation of *what happened*, *which transactions support it*, *why it's unusual*, or *recommended next action*.
- **Missing ML Capabilities**: No ML anomaly/pattern signals surfaced with confidence scores.
- **UX Problems**: Users cannot click an insight to inspect the supporting transactions or dismiss/confirm it.
- **Security & Isolation**: User-scoped.
- **Test Coverage**: Basic API tests; no dedicated UI/E2E test for 6-state recurring intelligence or insight dismissal.

### Module 7: Savings Goals (`SavingsGoalsView.tsx`)
- **Existing Functionality**: Create/edit/delete goals, add contributions, progress bars, target dates, monthly contribution requirements.
- **Backend Data Sources**: `GET/POST /api/v1/goals`, `PUT/DELETE /api/v1/goals/{id}`, `POST /api/v1/goals/{id}/contributions`.
- **Frontend Data Sources**: `goals` from `AppShell.tsx`.
- **Mock / Hardcoded Values**: Hardcoded USD literals remain in labels & quick-deposit buttons (`"$0.00"` at lines 115, 147; `"Deposit Amount ($)"` at line 496; `"+$${quick}"` at line 540; `"Target Amount ($)"` at line 645; `"Monthly Contribution ($)"` at line 683).
- **Incorrect Calculations**: None in backend (`goal_row` uses Decimal).
- **Currency Inconsistencies**: Modal labels & quick-add buttons hardcode `$` instead of active currency symbol; `GoalIn` defaults to `"USD"` if frontend omits `currency`.
- **Missing API Integrations**: Contribution history (`GoalContribution` records) is stored in DB but there is no `GET /api/v1/goals/{id}/contributions` endpoint or UI history view!
- **Missing AI Capabilities**: No Gemini feasibility analysis comparing required monthly savings against actual user `net_cash_flow` / `safe_to_spend`.
- **Missing ML Capabilities**: None.
- **UX Problems**: Missing contribution history drawer and feasibility indicator ("Achievable / Tight / Unlikely based on current surplus").
- **Security & Isolation**: Ownership verified (`g.user_id != current_user.id -> 403`).
- **Test Coverage**: `test_goals_integration.py`.

### Module 8: Simulator (`SimulatorView.tsx` + `SimulatorModal.tsx`)
- **Existing Functionality**: Category-trimming slider simulator projecting monthly/annual/multi-year savings and impact on an active goal.
- **Backend Data Sources**: `POST /api/v1/simulator/savings` (`run_deterministic_savings_simulation` in `financial_core.py`).
- **Frontend Data Sources**: `categoryStats`, `budgets`, `goals` from `AppShell.tsx`.
- **Mock / Hardcoded Values**: Hardcoded `"$0.00"` at line 349 of `SimulatorView.tsx` and `"Monthly $"` placeholder at line 316.
- **Incorrect Calculations**: Only supports category expense reduction — **cannot simulate** buying a car, buying a home, education, emergency fund, debt repayment, travel, or loan amortization (principal, down payment, interest rate, tenure, best/base/conservative scenarios).
- **Currency Inconsistencies**: Input placeholder `"Monthly $"` and fallback `"$0.00"` hardcode `$`.
- **Missing API Integrations**: `run_deterministic_savings_simulation()` in `financial_core.py` supports `current_savings`, `monthly_income`, `monthly_expenses`, `annual_return_rate`, `inflation_rate`, `major_purchase_amount`, `major_purchase_month`, **but `/api/v1/simulator/savings` only exposes category trimming (`SimulationIn`)**!
- **Missing AI Capabilities**: No Gemini trade-off reasoning or risk explanation for major purchase scenarios.
- **Missing ML Capabilities**: None.
- **UX Problems**: Limited to category sliders; lacks major purchase / loan / emergency runway scenarios and explicit `"Hypothetical Simulation"` badge.
- **Security & Isolation**: Authenticated endpoint.
- **Test Coverage**: `test_financial_analytics.py` (`test_deterministic_savings_simulation`).

### Module 9: ORION (`AriaView.tsx` + `AriaDrawer.tsx` + `AriaAdvisorCard.tsx` + `aria_copilot.py`)
- **Existing Functionality**: Chat UI + floating drawer + dashboard card calling `POST /api/v1/aria/ask` / `/api/chat`.
- **Backend Data Sources**: `aria_copilot.py` (`DeterministicAriaAssistant`) querying `financial_core`, `analytics`, `category_spend`, `detect_recurring`, and optional `GeminiProvider.generate_grounded_summary()`.
- **Frontend Data Sources**: Local React state (`messages` array) — **no persistent conversation history in PostgreSQL!**
- **Mock / Hardcoded Values**: `AriaDrawer.tsx` still has hardcoded `$` prompt suggestions (`"Can I afford a $1,500 vacation?"`, `"Simulate trimming dining by $200"`), and `AriaView.tsx` lines 56 & 64 have `$1,800` and `$250`.
- **Incorrect Calculations**: Fixed previous cross-user `category_spend` leak and fake 4-subscription fallback.
- **Currency Inconsistencies**: Prompt suggestions in `AriaView` and `AriaDrawer` hardcode `$` even for INR users.
- **Missing API Integrations**:
  - **No conversation history persistence** (`OrionConversation` / `OrionMessage` DB models do not exist; `clearAllFinancialData` only clears browser storage because backend has no ORION history table!).
  - **Not a tool-selecting agent**: `aria_copilot.py` uses rigid keyword `if/elif` matching and cannot answer:
    - General knowledge / system questions ("What is today's date?", "What day is it?", "Explain compound interest")
    - Complex affordability & multi-step reasoning ("Can I afford a car worth ₹20 lakh?", "Can I buy a car worth ₹2 crore?", "What happens if I lose my income for six months?") using deterministic scenario tools + clarification questions + Gemini reasoning!
- **Missing AI Capabilities**: Needs a proper tool-router architecture selecting among dedicated tools (Overview, Transactions, Merchant, Category, Cash Flow, Budgets, Safe-to-Spend, Recurring, Goals, Scenarios, Historical Comparisons) and asking clarification questions when assumptions (down payment, loan tenure, interest rate) are missing.
- **Missing ML Capabilities**: Does not query ML shadow/anomaly/forecast signals.
- **UX Problems**: Plain markdown text responses without rich financial answer cards/tables/scenario comparisons; duplicate/redundant sparkle icons in sidebar/top bar/drawer.
- **Security & Isolation**: User-scoped (`user_id` passed to all queries).
- **Test Coverage**: `test_aria_copilot.py`, `test_ai_transformation_complete.py`.

### Module 10: Settings (`SettingsView.tsx`)
- **Existing Functionality**: Theme toggle (Light/Dark/System), notification toggles (local state only!), FastAPI health check, CSV export, and **Clear All My Financial Data** (`DELETE /api/v1/account/financial-data` with `CLEAR MY DATA` typed confirmation).
- **Backend Data Sources**: `GET /api/health`, `GET /api/transactions`, `DELETE /api/v1/account/financial-data`.
- **Frontend Data Sources**: Local component state.
- **Mock / Hardcoded Values**: `currency` dropdown (`USD`), `notifications`, `anomalyAlerts`, `weeklyDigest` toggles are **local React state only** — they are NOT persisted to the backend and do not affect anything!
- **Incorrect Calculations**: None.
- **Currency Inconsistencies**: Settings `currency` state defaults to `"USD"` and is disconnected from user's actual ledger currency.
- **Missing API Integrations**: No `/api/v1/ai/health` status card showing active AI provider (`gemini` / `grok`), model (`gemini-3.5-flash-lite`), token/cost usage, or user preference persistence.
- **Missing AI / ML Capabilities**: No ML Shadow Mode metrics summary card (`/api/v1/ml/shadow-metrics`).
- **UX Problems**: Dead/unpersisted notification toggles and currency selector mislead users into thinking preferences are saved.
- **Security & Isolation**: `Clear All My Financial Data` is strictly authenticated, atomic, and user-scoped (`DeletionAuditLog` stores aggregate counts only).
- **Test Coverage**: `test_financial_intelligence_and_clear_data.py` + Playwright E2E `e2e_full_intelligence_and_clear_data.py`.

---

## 3. Cross-Cutting Findings & Priority Roadmap

1. **Shared Orchestration Layer Needed (Phase 1)**: Currently `ai_provider.py`, `shadow_classifier.py`, `financial_core.py`, and `aria_copilot.py` are called ad-hoc rather than through a unified `IntelligenceOrchestrator` that combines **(A) Authoritative Ledger**, **(B) ML Signals**, and **(C) Gemini Reasoning** with provenance, confidence, and uncertainty tracking.
2. **Legacy Unused Frontend Files**: `Sidebar.tsx`, `Header.tsx`, `FigmaSidebar.tsx`, `FigmaHeader.tsx`, `FigmaDashboardView.tsx`, and `src/lib/mockData.ts` should be audited/cleaned up in Phase 8.
3. **Database Schema Gaps**: Need `OrionMessage` (persisted user-scoped ORION history), `InsightAction` (dismiss/confirm state), `Transaction.subcategory` / `is_business` / `ai_evidence` (or structured evidence fields) for Phase 2 & 5 & 7.
4. **Remaining Hardcoded `$` Literals**: Must be eliminated from `BudgetsView.tsx`, `SavingsGoalsView.tsx`, `SimulatorView.tsx`, `AriaView.tsx`, and `AriaDrawer.tsx` in Phases 4, 6, 7, and 8.

---

**Phase 0 Status**: Complete. Ready to proceed to **Phase 1 — Shared Financial Intelligence Architecture** upon confirmation.
