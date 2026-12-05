# FINORA PHASE 3 — OVERVIEW AND CASH FLOW INTELLIGENCE REPORT

**Date**: 2026-11-28  
**Scope**: Backend-only Overview, Cash Flow, Financial Health Score, Forecasting, and `IntelligenceOrchestrator` integration (no frontend redesign, no Lovable integration, Phase 4 not started).

---

## 1. Architecture

Implemented a dedicated SQL-aggregated service (`backend/app/services/overview_cashflow.py`) using `Decimal` arithmetic (`ROUND_HALF_UP` to `0.01`), dialect-agnostic SQL `COUNT`/`SUM`/`CASE`/`GROUP BY` aggregations (avoiding full-table Python loads), and strict currency separation:

- **`get_overview_intelligence(db, user_id, start_date, end_date, currency=None)`**: Computes total income, gross expenses, refunds, net expenses, net cash flow, savings rate (when `income > 0`), trusted transaction count + total ledger entries, uncategorized count, needs-review count, verified account balances (never invented; `None` with explicit `missing_data` when no accounts exist), upcoming verified recurring commitments (with `supporting_transaction_id`), top 5 categories, top 5 merchants, and equal-length period-over-period deltas.
- **`get_cash_flow_intelligence(db, user_id, group_by, start_date, end_date, currency=None)`**: Aggregates daily buckets in SQL per currency and rolls up to `day`, `week`, or `month`, alongside `category_contribution`, `merchant_contribution`, `payment_rail_breakdown`, `period_comparison`, and 6-month `historical_spending_trends`.
- **`get_cash_flow_forecast(db, user_id, category=None, currency=None)`**: Aggregates up to 12 historical months + current MTD in SQL per currency to produce `projected_expenses`, `projected_income` (only when historical or MTD income exists; never invented), `projected_cash_flow`, `spending_trend` (`increasing`/`decreasing`/`stable`/`insufficient_history`), and `uncertainty_range` (`low`, `high`, `confidence`).

---

## 2. Endpoints Changed & Added (`backend/app/main.py`)

### Backward-Compatible Enriched Endpoints
- **`GET /api/v1/analytics/overview`**: Accepts optional `currency`; preserves all legacy fields (`total_income`, `total_expenses`, `net_savings`, `savings_rate`, `transaction_count` excluding transfers/`NEEDS_REVIEW`, `total_ledger_entries`, `balance`, `currency`, `mixed_currency`) and adds `gross_expenses`, `net_expenses`, `refund_total`, `account_balances`, `upcoming_recurring_commitments`, `top_categories`, `top_merchants`, `period_over_period`, `by_currency`, `missing_data`, `provenance`.
- **`GET /api/v1/analytics/cash-flow`**: Accepts optional `currency`; powered by SQL-aggregated `get_cash_flow_intelligence`; never sums mixed currencies (returns currency-tagged rows when mixed without a `currency` filter).
- **`GET /api/v1/analytics/financial-health`**: Accepts optional `currency`; powered by upgraded `calculate_deterministic_health_score`.
- **`GET /api/v1/intelligence/forecast`**: Accepts optional `currency` & `category`; preserves `current_month_spend`, `forecast`, `historical_months_used`, `limitations` while adding `projected_expenses`, `projected_income`, `projected_cash_flow`, `spending_trend`, `uncertainty_range`, `by_currency`, `assumptions`, `is_hypothetical`.

### New Structured Intelligence Endpoints
- **`GET /api/v1/analytics/overview/intelligence`**: Calls `intelligence_orchestrator.orchestrate_financial_overview(...)` with optional `currency` and `include_ai_summary`.
- **`GET /api/v1/analytics/cash-flow/intelligence`**: Returns full structured Cash Flow Intelligence (`series`, `series_by_currency`, `category_contribution`, `merchant_contribution`, `payment_rail_breakdown`, `period_comparison`, `historical_spending_trends`) plus optional `ai_interpretation`.

---

## 3. Calculation Methodology & Currency Handling

- **Decimal Precision**: All monetary totals and deltas use `Decimal` rounded via `ROUND_HALF_UP` to `0.01`.
- **Transfer & Needs-Review Exclusion**: `is_transfer=True` / `classification_status='TRANSFER'` and `classification_status='NEEDS_REVIEW'` are excluded from trusted income/expense/forecast totals.
- **Refund Offsetting**: Refunds (`is_refund=True` / `classification_status='REFUND'`) offset gross expenses in the matching currency, clamped at `>= 0.00`.
- **Strict Currency Separation**: INR and USD (or any other currencies) are never added together. When multiple currencies exist without a `currency` filter, top-level combined totals are `None`, `mixed_currency=True`, and currency-specific figures are returned under `by_currency` / `series_by_currency`.
- **Financial Health Score (`backend/app/services/financial_core.py`)**:
  - Returns `status: "insufficient_data"`, `score: None`, `grade: None` on empty datasets (0 trusted transactions and 0 accounts) or unfiltered mixed-currency datasets.
  - Otherwise computes a weighted composite (`0..100`) across observed factors: *Savings Rate Efficiency* (`0.30`), *Verified Liquid Emergency Runway* (`0.30`, included only when accounts exist), *Debt & Commitment Burden* (`0.20`), and *Long-Term Wealth / Budget Adherence / Cash-Flow Stability* (`0.20`), re-normalizing weights over active factors and removing hardcoded `$` symbols.
  - Note: Updated `backend/tests/test_ledger_integrity.py` line 345 (`test_15_and_16_no_fabricated_fallbacks_and_decimal_precision`) from `assert health["score"] >= 0` to `assert health["status"] == "insufficient_data"` and `assert health["score"] is None` for the empty user (`user_id=3`) to reflect the Phase 3 insufficient-data contract.

---

## 4. Forecast Methodology

- Blends current month-to-date daily expense run-rate (`cur_exp / today.day * days_in_month`) with historical monthly median expense (up to 12 prior months) weighted by elapsed month fraction.
- `uncertainty_range` spans `[min(hist_min, projected), max(hist_max, projected)]` when history exists, or `±15%` around run-rate with `confidence="low"` and `spending_trend="insufficient_history"` when `< 2` prior months exist.
- `projected_income` and `projected_cash_flow` are computed only when recorded historical or MTD income exists (`None` otherwise — never fabricated).

---

## 5. ML & Gemini Integration (`IntelligenceOrchestrator`)

- `orchestrate_financial_overview` (`backend/app/services/intelligence_orchestrator.py`) combines authoritative SQL Overview, Cash Flow, Safe-to-Spend, Financial Health Score, and Forecast facts with supporting transaction IDs (`transaction:<id>`).
- When `include_ai_summary=True` and Gemini is configured (`not mixed_currency`), Gemini generates grounded narrative explanations of spending changes, period comparisons, and cash-flow movements strictly from the deterministic facts payload.
- When Gemini is unavailable (`AI_ENABLED=false` or unconfigured), `ai_interpretation` degrades gracefully to `status="unavailable"`, `summary_text=None` while all authoritative metrics remain intact.

---

## 6. Verification & Regression Results

- **Phase 3 Dedicated Test Suite (`backend/tests/test_phase3_overview_cashflow.py`)**:
  - Covered INR-only, USD-only, mixed-currency separation, currency filtering, refunds, transfers, `NEEDS_REVIEW` exclusions, missing account balances, empty datasets, period-over-period comparisons, user isolation, Decimal precision, Gemini-unavailable degradation, and forecast boundaries.
- **Complete SQLite Pytest Suite (`AI_ENABLED=false`)**:
  - Exit code `0` — **`154 passed, 4 skipped, 0 failed`** in `50.69s` (4 skipped are PostgreSQL-only concurrency tests in `test_postgresql_live.py`).
- **Live PostgreSQL Integration (`finora_postgres_test`)**:
  - Exit code `0` — **`5 passed, 0 failed`** (`test_postgresql_live.py` `4/4` + `test_phase3_overview_cashflow.py` `1/1`).
- **Frontend Production Build (`frontend/npm run build`)**:
  - Exit code `0` — Next.js 16.4.6 (Turbopack) + TypeScript check succeeded.

---

## 7. Known Limitations

1. **No FX Conversion**: Mixed-currency accounts/transactions are separated cleanly by currency rather than converted using exchange rates.
2. **Forecast History Dependency**: Accurate trend classification (`increasing`/`decreasing`/`stable`) requires at least 3 historical months; fewer months report `insufficient_history` with `low` confidence.
3. **Frontend Unchanged**: Per Phase 3 scope, the existing Next.js UI was not modified to consume the new `/intelligence` endpoints yet.
