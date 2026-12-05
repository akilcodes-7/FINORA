# FINORA PHASE 4 — SMART BUDGETS AND SAFE-TO-SPEND INTELLIGENCE REPORT

**Date**: 2026-11-28  
**Scope**: Backend-only Smart Budget Intelligence, Safe-to-Spend Engine, Hypothetical Financial Scenarios, and `IntelligenceOrchestrator` integration (no frontend redesign, no Lovable integration, Phase 5 not started).

---

## 1. Architecture

Implemented a dedicated SQL-aggregated budget and scenario service (`backend/app/services/budget_intelligence.py`) alongside an upgraded currency-aware Safe-to-Spend engine (`backend/app/services/financial_core.py`) and `IntelligenceOrchestrator` integration (`backend/app/services/intelligence_orchestrator.py`):

- **`compute_budget_metrics` & `get_budget_intelligence`**: Computes per-budget metrics via SQL `SUM`/`CASE`/`COUNT` filtered strictly by `(user_id, category, currency, period_start..today)`, excluding transfers and `NEEDS_REVIEW` transactions, and offsetting gross expenses by refunds.
- **`calculate_deterministic_safe_to_spend`**: Separates **Verified Account Liquidity** (`verified_account_liquidity`) from **Estimated Discretionary Headroom** (`estimated_discretionary_headroom`, `is_bank_balance=False`), filters by currency, and prevents double-counting recurring bills already paid in the current month.
- **`simulate_budget_and_cashflow_scenario`**: Pure `Decimal`, strictly read-only (`is_hypothetical=True`) scenario simulator comparing current vs proposed spending, budget limits, savings, and discretionary headroom.

---

## 2. Formulas (Decimal `ROUND_HALF_UP` to `0.01`)

### Smart Budget Metrics
- `actual_spending = max(0.00, gross_spending - refund_amount)`
- `remaining_amount = limit_amount - actual_spending`
- `utilization_percentage = (actual_spending * 100) / limit_amount` (if `limit_amount > 0`)
- `daily_velocity = actual_spending / elapsed_days`
- `projected_period_end_spending = daily_velocity * total_days_in_period`
- `monthly_velocity = projected_period_end_spending` (if `period == "monthly"`) else `daily_velocity * 30`
- `projected_overspending = max(0.00, projected_period_end_spending - limit_amount)`
- `historical_monthly_avg`: SQL-aggregated net spending over the prior 90 days divided by 3 (`None` if no prior transactions); `budget_appears_unrealistic = True` when `historical_monthly_avg > limit_amount * 1.25`.

### Safe-to-Spend Discretionary Headroom
- `remaining_discretionary = max(0.00, verified_income_this_month - unpaid_recurring_commitments - planned_savings - spent_this_month)`
- `safe_to_spend_daily = remaining_discretionary / days_remaining_in_month`
- `safe_to_spend_monthly = safe_to_spend_daily * days_remaining_in_month`
- `verified_account_liquidity`: `liquid_cash_available` from linked `checking`/`savings`/`high_yield_savings` accounts (`None` with `verified=False` when no accounts are linked).

---

## 3. API & Schema Changes

- **Updated Schemas (`backend/app/schemas.py`)**: Enriched `BudgetOut` with `gross_spending`, `refund_amount`, `daily_velocity`, `monthly_velocity`, `projected_period_end_spending`, `projected_overspending`, and `adherence_status`; added `BudgetScenarioIn`.
- **PostgreSQL Constraint Fix (`finora_postgres_test`)**: Replaced legacy global `budgets_category_key` (`UNIQUE(category)`) with multi-tenant, multi-currency `uq_budgets_user_category_currency` (`UNIQUE(user_id, category, currency)`).
- **Updated / New Endpoints (`backend/app/main.py`)**:
  - `GET /api/v1/budgets` & `POST /api/v1/budgets`: Currency-separated `(category, currency)` uniqueness and SQL-computed `budget_row`.
  - `GET /api/v1/budgets/intelligence`: Orchestrated budget assessment (`currency`, `include_ai_summary`).
  - `POST /api/v1/budgets/simulate`: Read-only hypothetical scenario simulation (`expense_reduction_pct`, `extra_monthly_savings`, `recurring_adjustment`, `budget_limit_overrides`).
  - `GET /api/v1/analytics/safe-to-spend`: Accepts optional `currency`; returns separated `verified_account_liquidity`, `estimated_discretionary_headroom`, `unpaid_recurring_commitments`, and `paid_recurring_commitments`.
  - `GET /api/v1/analytics/safe-to-spend/intelligence`: Orchestrated Safe-to-Spend assessment (`currency`, `include_ai_summary`).

---

## 4. AI Integration & Currency Handling

- `orchestrate_budget_assessment` and `orchestrate_safe_to_spend_assessment` (`backend/app/services/intelligence_orchestrator.py`) pass only deterministic SQL facts and `supporting_transaction_ids` to Gemini when `include_ai_summary=True` and `not mixed_currency`.
- Gemini never modifies budget limits or financial records; when Gemini is unavailable (`AI_ENABLED=false` or unconfigured), `ai_interpretation.status` degrades gracefully to `"unavailable"`.
- INR and USD budgets/transactions are never summed together; mixed-currency queries withhold top-level combined totals (`summary=None`, `mixed_currency=True`) and expose currency-specific maps under `by_currency`.

---

## 5. Verification & Regression Results

- **Phase 4 Dedicated Suite (`backend/tests/test_phase4_budgets_safetospend.py`)**: Covered Budget CRUD, `(category, currency)` 409 uniqueness, cross-user 403 isolation, refund-adjusted spending, transfer/`NEEDS_REVIEW` exclusions, mixed-currency separation, missing account balances, paid vs unpaid recurring commitments (no double counting), Decimal precision, hypothetical scenario isolation, and Gemini-unavailable degradation.
- **Complete SQLite Pytest Suite (`AI_ENABLED=false`)**: Exit code `0` — **`155 passed, 4 skipped, 0 failed`** in `58.93s` (4 skipped are PostgreSQL-only tests in `test_postgresql_live.py`).
- **Live PostgreSQL Integration (`finora_postgres_test`)**: Exit code `0` — **`5 passed, 0 failed`** (`test_postgresql_live.py` `4/4` + `test_phase4_budgets_safetospend.py` `1/1`).
- **Frontend Production Build (`frontend/npm run build`)**: Exit code `0` — Next.js 16.4.6 (Turbopack) + TypeScript check succeeded.

---

## 6. Known Limitations

1. **Recurring Commitment Detection Threshold**: `detect_recurring` requires at least 3 prior occurrences with consistent intervals; 1–2 prior bills are not yet classified as recurring commitments.
2. **No Cross-Currency FX Conversion**: Multi-currency budgets/scenarios require an explicit `currency` filter for combined projections.
3. **Frontend Unchanged**: Per Phase 4 scope, the Next.js UI was not modified to consume the new `/intelligence` and `/simulate` endpoints.
