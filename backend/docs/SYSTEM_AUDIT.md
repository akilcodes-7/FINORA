# FINORA backend system audit

Audit date: 22 November 2026. Scope: `backend/` source, API, SQLAlchemy models/migration, import path, analytics, tests, docs, ML assets, deterministic intelligence and ARIA scaffold.

## Architecture and what works

- FastAPI exposes a database-backed `/api/v1` router. SQLAlchemy 2 models transactions, budgets, goals and import batches; the initial Alembic migration is present. SQLite is used for local development and PostgreSQL is the intended deployment database.
- Transaction CRUD, duplicate-key protection, paginated filtering, CSV import, overview/category/cash-flow/trend/comparison analytics, budgets, goals/contributions and deterministic savings simulation are implemented. Monetary fields use `Decimal`.
- CSV import accepts common date, description, amount, debit and credit headers, records import batches, skips duplicates and reports malformed rows. It currently imports into one shared local dataset; it has no user/account boundary.
- Existing anomaly, recurring-payment and insight routes work. Month-to-date comparisons use comparable dates; large transaction flags use within-category median/MAD history; recurrence outputs remain candidates and include cadence/price evidence.
- `app/intelligence/` contains deterministic services for merchant normalization/resolution, anomaly checks, recurring candidates, behavior descriptions, forecasting/backtests, budget guidance, savings scenarios, health components, query plans and insight ranking. The new `/aria/ask` route is a bounded deterministic local fallback.
- ML pipeline downloads a pinned synthetic classification dataset, audits/normalizes it, splits by generated merchant/template group, compares word/character TF-IDF logistic regression candidates with baselines, persists versioned artifacts and evaluates a fixed test set. Inference marks probabilities uncalibrated and supports abstention. Research artifacts do not drive API writes.
- ARIA provider contracts, tool allow-list, provider router, timeout/rate controls and consent gate exist. No actual provider is configured. Fallback identifies itself and uses no external model.

## Main gaps and risks

1. **No identity or tenant scoping.** CRUD, analytics and tool services operate on a shared database. Do not host for multiple users or connect a provider until authentication, ownership keys, migrations and isolation tests exist.
2. **Legacy demo boundary.** `backend/main.py` and `services/ai_copilot.py` include seeded/demo behavior, separate from DB-backed `/api/v1`. The frontend/API migration needs an explicit contract before removing legacy routes.
3. **Import limitations.** CSV only; no preview/mapping workflow, declared currency/account metadata, transfer/refund classification, robust locale inference or complete quality report.
4. **Categorization limitations.** Rule categorization is simple; the trained model has synthetic examples only and modest held-out macro-F1. There is no persistent correction/feedback table, personalized model or production inference route.
5. **Intelligence integration is partial.** Forecast, behavior, budget guidance, savings scenarios and health components are reusable services but not all public API contracts. No safe-to-spend endpoint exists because there is no verified account balance or explicit reserve/commitment input.
6. **Forecast reliability.** Month-end pace/history blend is a baseline, not a fitted seasonal model; historical min/max is not represented as a confidence interval. Chronological real-user backtests are unavailable.
7. **Budget/goal assumptions.** Budgets and goals are user entered; no feasibility/tradeoff analysis accounts for verified cash, debt or obligations. Do not infer bank balance from imported transactions.
8. **Testing gaps.** Unit tests cover deterministic services and ML split/abstention. API integration, authentication/isolation, PostgreSQL migration, upload security and real-data performance remain unverified. Windows asyncio/TestClient behavior blocked earlier end-to-end checks.
9. **Operational ML gaps.** Registry and checksums exist, but no retraining scheduler, drift monitor, artifact signing, approval workflow or production model pointer. Raw data and artifacts are local ignored files.
10. **Financial data controls.** Upload size and extension are bounded; auth, rate limiting, per-account quotas, retention/deletion/export and comprehensive audit trails are absent.

## Math and product integrity review

- Transaction-derived totals are imported-row aggregates, not a verified bank balance. API returns `balance: null`.
- Forecasts expose method/history/limitations; no unsupported statistical interval is returned.
- Recurrence is periodic-payment evidence, not proof of a subscription. Anomaly thresholds are user-history-relative, not global currency thresholds.
- Health reports components and no composite score. “Fixed” expense grouping is a category-name heuristic.
- Savings reductions are scenarios, not claims of avoidable spend or guaranteed savings. Budget overrun probability is null because it is not calibrated.
- Category model scores are synthetic-only, not real-world or production validation.

## Improvement roadmap

1. Keep the local single-user boundary explicit; add authenticated ownership and scope every query/import/tool, then test cross-tenant denial.
2. Add data-quality reporting, CSV preview/column mapping and correction persistence; retain raw descriptions and provenance.
3. Integrate deterministic services behind typed endpoints with evidence/coverage fields; collect corrections only after ownership exists.
4. Obtain licensed representative labels, evaluate by user/merchant/time, calibrate on validation, then shadow-test before categorization.
5. Backtest forecasts chronologically; expose safe-to-spend only with explicit verified cash, reserves and commitments.
6. Add provider integration only after consent, tenant isolation, minimization and redaction tests; tools must use verified service outputs, never arbitrary SQL.
7. Add migration, API integration, isolation and operational monitoring coverage before shared deployment.
