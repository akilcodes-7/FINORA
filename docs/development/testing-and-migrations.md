# Testing, Migrations & Troubleshooting

## 1. Frontend Verification

```bash
cd frontend
npm run lint
npm run build
```

**Verified Status (as of 2026-12-05):**
- `npm run build` (`next build` 16.4.6 Turbopack + TypeScript): **Passed** (exit code `0`).
- `npm run lint`: Exited `1` due to `24` pre-existing lint issues (`8` errors, `16` warnings) in legacy frontend components (`AriaView.tsx`, `AnimatedCounter.tsx`, `NotificationsDrawer.tsx`, `theme.ts`, etc.).

---

## 2. Backend Verification

Run pytest from the **repository root** (`D:\Finnova` or cloned root) so relative ML model paths (`backend/ml/models/...`) resolve properly:

```bash
# Windows PowerShell
$env:AI_ENABLED="false"
$env:ENVIRONMENT="test"
$env:PYTHONPATH="backend;."
pytest backend/tests --ignore=backend/tests/test_postgresql_live.py -v
```

**Verified Status (as of 2026-12-05):**
- `151 passed, 4 failed` (`test_postgresql_live.py` excluded because it requires a live PostgreSQL instance).
- Known pre-existing failures:
  - `test_chennai_250_csv_import.py` & `test_shadow_mode_v2.py`: Date-window sensitivity (`spent_this_month` / `30d` window vs November 2026 fixture dates when system date is December 2026).
  - `test_aria_copilot.py`: Checks `"health_score"` key instead of `"score"` in `grounded_metrics`.
  - `test_unified_api.py`: `/api/categories` returned `[]` in the compatibility test fixture.

---

## 3. Database Migrations (Alembic)

Run from `backend/`:

```bash
alembic current
alembic heads
alembic upgrade head
```

---

## 4. Common Troubleshooting

- **`FileNotFoundError: backend/ml/models/transaction_classifier_v1/model.joblib` during pytest:** Ensure you run `pytest` from the **repository root**, not from inside `backend/`.
- **Production startup error (`SECRET_KEY must be explicitly configured`):** In `staging` or `production`, set a random `SECRET_KEY` ($\ge 32$ characters) and `DEV_AUTH_BYPASS_ENABLED=false`.
- **PostgreSQL tests skipped/excluded:** Set `DATABASE_URL=postgresql+psycopg://...` to a running PostgreSQL instance before running `test_postgresql_live.py`.
