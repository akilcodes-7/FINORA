# FINORA Backend Completion & Architectural Audit
**Date**: November 2026  
**Auditor**: Principal Backend Architect & Financial Systems Lead  
**Status**: APPROVED FOR CONVERGENCE & UNIFICATION

---

## 1. Executive Summary

FINORA was initiated with two divergent backend codebases:
1. **`backend/main.py`**: A lightweight in-memory prototype providing mock-seeded endpoints (`/api/accounts`, `/api/transactions`, `/api/categories`, `/api/goals`, `/api/subscriptions`, `/api/financial-health`, `/api/cash-flow`, `/api/simulate`, `/api/chat`). It used floats for monetary values and retained state only in process memory.
2. **`backend/app/main.py`**: A robust, deterministic, SQLite/SQLAlchemy 2 engine using `Decimal(14, 2)` precision for all financial operations, accompanied by modular intelligence packages (`app/intelligence/*`, `app/ai/*`, `ml/*`) mounted under `/api/v1/*`.

This audit establishes the concrete plan to unify these into a **single, production-grade, persistent architecture** where `finora.db` is the source of truth, `Decimal` is standard for all internal arithmetic, user isolation is strictly enforced via JWT and foreign keys, the transaction intelligence pipeline handles all ingestion, and both legacy `/api/*` and versioned `/api/v1/*` contracts operate with 100% fidelity.

---

## 2. Component-by-Component Audit

### 2.1 Storage & Data Models (`backend/app/models.py`)
- **Current State**:
  - `Transaction`, `Budget`, `Goal`, `ImportBatch` are mapped in SQLAlchemy.
  - **Gaps Identified**:
    1. **Missing `User` entity**: No persistent user table for authentication or multi-tenant scoping.
    2. **Missing `Account` entity**: Accounts exist only as in-memory data in `backend/main.py`. Transactions lack strict foreign keys to accounts.
    3. **Missing `UserCorrection` / `MerchantMapping` entity**: User feedback and categorization overrides were not persisted.
    4. **Missing Transaction Attributes**: `is_transfer`, `is_refund`, `transfer_account_id`, `review_required`, `confidence`, `account_id`, `account_name`.
    5. **Goal Contributions**: No ledger table tracking historical goal contributions.

### 2.2 Security, Authentication & User Isolation
- **Current State**: No auth was enforced on endpoints; single-tenant assumptions.
- **Remediation**:
  - Implement PBKDF2-HMAC-SHA256 password hashing (cross-platform, zero C-extension risks) and JWT access token handling (`python-jose`).
  - Introduce `User` model with `email`, `hashed_password`, `full_name`, `is_active`.
  - Add `get_current_user` dependency for authenticated routes and `get_optional_current_user` fallback to the primary seed user for local development and zero-downtime frontend continuity.
  - Enforce user isolation: all queries on accounts, transactions, budgets, goals, and corrections filter strictly by `user_id`.

### 2.3 Transaction Intelligence Pipeline
- **Modules present in `backend/app/intelligence/`**:
  - `merchants.py`: Normalizes rails (UPI, POS, ACH, DEBIT) and resolves aliases.
  - `recurring.py`: Detects cadence (weekly, monthly, annual) and price changes.
  - `anomalies.py`: Category spike detection, personalized median MAD for large transactions, and candidate duplicate detection.
  - `forecasting.py`: Median-run-rate month-end forecasting with historical bounds.
  - `behavior.py`: Weekend spending bias, discretionary ratio, and transaction velocity.
  - `data_quality.py`: Detection of narrative gaps, missing calendar months, and currency checks.
- **Pipeline Integration**:
  - Combine raw transaction ingestion into a multi-stage pipeline:
    1. String & rail sanitization.
    2. Deduplication check (via SHA-256 dedupe key).
    3. Transfer & refund pattern detection.
    4. Multi-tier categorization: User Corrections $\rightarrow$ Canonical Merchant Rules $\rightarrow$ ML Inference $\rightarrow$ Review Queue ("Uncategorized").
    5. Automatic account balance adjustment.

### 2.4 Financial Math & Calculation Precision
- **Audit of Decimal usage**:
  - `Decimal` is strictly used in `app/services.py` and `app/intelligence/`.
  - Precision is 2 decimal places (`ROUND_HALF_UP`).
  - Safe-to-Spend formula:
    $$\text{Safe-to-Spend Daily} = \frac{\text{Liquid Cash} - \text{Pending Recurring Bills} - \text{Monthly Savings Targets} - \text{Discretionary Spent}}{\text{Days Remaining in Cycle}}$$
  - Financial Health Score:
    Deterministic composite of Savings Rate (30%), Expense Ratio (25%), Liquid Runway (25%), and Budget Discipline (20%). Never uses ungrounded AI estimates.

### 2.5 ARIA AI Assistant
- **Current State**: Two parallel implementations existed:
  - `backend/services/ai_copilot.py`: Deterministic fallback matching regex intents.
  - `backend/app/ai/orchestrator.py` & `app/intelligence/query.py`: Allowlisted tool registry requiring scoped user authorization.
- **Remediation**:
  - Wire `aria_ask` and `/api/chat` into the grounded `FinancialToolRegistry`, ensuring all answers derive from database queries and deterministic calculations.

---

## 3. Backward Compatibility & Frontend Readiness
- **Zero Frontend Code Modifications**:
  - The Next.js frontend calls `http://127.0.0.1:8000/api/*` (`/health`, `/accounts`, `/transactions`, `/categories`, `/goals`, `/subscriptions`, `/financial-health`, `/cash-flow`, `/simulate`, `/chat`).
  - The unified backend will mount these exact routes under `/api/*`, backed by the persistent SQLite database, converting Decimals to compliant JSON numbers/strings as expected by the frontend.
  - The full RESTful API will be mounted under `/api/v1/*` for authenticated programmatic clients, CSV batch operations, and administrative tooling.

---

## 4. Test Verification Plan
- Unit tests: Pipeline stages, math formulas, and query parser.
- Integration tests: End-to-end CRUD for accounts, transactions, budgets, goals.
- Multi-user isolation tests: Verify that User A cannot read or write User B's accounts, transactions, or budgets.
- Target: 100% passing tests across all test suites via `pytest`.
