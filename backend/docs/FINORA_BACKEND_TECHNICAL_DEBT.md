# FINORA — Backend Technical Debt & Prioritized Roadmap

**Date:** 2026-11-27  
**Current Test Suite Status:** **107 passed, 0 failed, 0 skipped, 1 warning** (`pytest backend/tests`)

---

## 1. Prioritized Technical Debt Register

| Priority | Area | Description | Recommended Fix |
| :--- | :--- | :--- | :--- |
| **P0** | Security / Auth | Production endpoints use `get_optional_current_user` which falls back to User 1 when no `Authorization` header is sent. | Require `get_current_user` on all `/api/v1/*` routes and gate dev fallback behind `ENV=development` + `ALLOW_UNAUTHENTICATED_DEV=true`. |
| **P0** | Financial Accuracy | `financial_core.py` injects hardcoded demo numbers (`8500`, `4650`, `53270.50`, `2568`) when a user has zero balances/transactions. | Return genuine `0.00` / `None` with an `is_estimated: false` / `has_data: false` flag so new users never see fabricated wealth. |
| **P1** | Data Integrity | `update_transaction_v1` and `delete_transaction_v1` do not reverse/reconcile `Account.balance`. | Wrap balance adjustment deltas in `update_transaction_v1` and `delete_transaction_v1` within the DB transaction. |
| **P1** | Categorization Consistency | `import_csv()` uses a 10-rule `categorize()` function instead of `pipeline.resolve_merchant_and_category()`, and doesn't pass `transaction_id` to `record_shadow_prediction`. | Route `import_csv()` rows through `pipeline.resolve_merchant_and_category()` and flush `tx.id` before calling `record_shadow_prediction()` in batch at commit. |
| **P1** | Architecture | `backend/app/main.py` is 1,020+ lines mixing route definitions, SQL queries, and business logic. | Split into `backend/app/routers/` (`auth.py`, `transactions.py`, `accounts.py`, `budgets.py`, `goals.py`, `analytics.py`, `ml.py`). |
| **P2** | Migrations | Alembic `0001_initial.py` is out of sync with `models.py`; `init_db.py` uses ad-hoc `ALTER TABLE` statements. | Generate a consolidated Alembic migration matching `models.py` and retire ad-hoc `PRAGMA` migrations. |
| **P2** | Performance | `list_transactions_v1` runs `len(db.scalars(q).all())` to count total rows before applying `.offset().limit()`, loading all rows into memory. | Replace with `SELECT func.count()` query. |
| **P2** | Financial Precision | `run_deterministic_savings_simulation()` uses `float` instead of `Decimal`. | Convert simulation loop to `Decimal` + `money()`. |
| **P3** | Security / ML | `get_shadow_model_v2()` loads `model.joblib` without SHA-256 verification. | Verify artifact SHA-256 against `model_metadata.json` on load. |
| **P3** | Dependency / Testing | `starlette.testclient` logs `httpx` deprecation warning in `pytest`. | Pin compatible `httpx` / `starlette` versions in `requirements.txt`. |

---

## 2. Next Recommended Engineering Task

**Task:** **Harden Authentication & Unify CSV Import with `pipeline.resolve_merchant_and_category()`**
1. Enforce `get_current_user` on `/api/v1/*` routes (with an explicit dev-mode config flag for `/api/*` compatibility).
2. Remove hardcoded demo fallbacks from `financial_core.py` so zero-balance users see true `0.00` figures.
3. Unify `import_csv()` to use `pipeline.resolve_merchant_and_category()` and reconcile `Account.balance` on transaction updates/deletes.
