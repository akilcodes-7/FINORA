# FINORA intelligence architecture

## Current baseline and constraints

`app/main.py` combines route handlers and a portion of business logic; `app/services.py` contains CSV ingestion, simple categorization, dedupe, analytics and parsing. SQLAlchemy models are unscoped: transactions, budgets and goals have no user/account foreign key. The old `main.py` is a separate seeded in-memory demo with float arithmetic and a deterministic/placeholder AI service. Do not connect ARIA or new model inference to that seeded service. Existing `/api/v1` contracts are maintained while new intelligence modules are introduced.

Before multi-user production, tenant identity and authorization are blocking architecture work. Every new repository/service interface must accept an authenticated `user_id`; the present schema cannot safely isolate users. ML models must not be exposed for real users until this is resolved.

## Target flow

```mermaid
flowchart LR
  Client --> API[FastAPI routers /api/v1]
  API --> Auth[Authentication and tenant scope]
  Auth --> Services[Domain services]
  Services --> Repo[Repositories with user scope]
  Repo --> DB[(PostgreSQL)
  Services --> Rules[Deterministic financial calculations]
  Services --> Inference[Versioned local model interfaces]
  Inference --> Registry[Model registry / artifacts]
  Import[Upload adapters + preview] --> Quarantine[Private raw import staging]
  Quarantine --> Normalize[Normalized transaction pipeline]
  Normalize --> Repo
  Services --> Tools[Allow-listed ARIA tools]
  Tools --> Provider[Future provider adapter]
```

All monetary sums, comparisons, budget calculations, savings scenarios and cash-flow projections remain in Decimal-based services. Statistical models return classifications, candidate scores or forecasts with uncertainty and provenance; they never mutate a transaction or budget without user confirmation.

## Module boundaries

- **API:** schemas, authorization, validation, rate limits, stable versioning and response envelopes. No SQL snippets, feature engineering or fitting inside routes.
- **Repositories:** typed persistence operations, always tenant scoped. Existing direct SQLAlchemy in route handlers should migrate gradually without changing wire contracts.
- **Transactions/import:** raw source is private, immutable and retention-governed; each import run stores adapter/version, selected mapping, per-row outcome, confidence and errors. Preview and confirmation precede commit for uncertain mappings. Preserve unmodified description separately from normalized merchant.
- **Merchant resolution:** normalization -> exact aliases/user correction -> deterministic rules -> fuzzy candidate ranking with threshold and best-vs-second margin -> abstain. User correction is tenant-scoped and outranks global model inference. Store canonical merchant ID, confidence, method and model/version.
- **Categorization:** user correction -> exact merchant/alias -> deterministic category rules -> versioned ML classifier -> confidence threshold -> Uncategorized/review. Store predicted category/confidence/model version separately from final user-approved category.
- **Analytics/behavior:** aggregate only authorized transaction scopes. Baselines use user's history, minimum support and comparable calendar windows; missing history returns insufficient-data state. Balance is only an imported statement balance/account balance source, never inferred from partial transactions.
- **Anomaly/recurring/forecast:** domain services return typed evidence and uncertainty, not bare scores. Current period data is compared with duration-matched prior windows. Recurring candidates remain candidates until confirmed.
- **Insights:** consumes verified service outputs and deduplicates on `(user, type, entity, period, rule_version)`. Ranking is deterministic and explainable. Persist lifecycle states (new, dismissed, acted) and feedback without using another user's private data.
- **Financial query:** parser/intent classifier creates a constrained query plan with whitelisted fields, categories and date bounds; services execute it. Never permit natural language to become production SQL.
- **ARIA:** provider interface, prompt templates, response schema, timeout/token limits, per-user rate limits and allow-listed tools. Tools receive auth context and expose aggregate results, not unrestricted DB handles. Treat descriptions/imports as quoted untrusted values. Provider default is disabled; no financial context leaves the service absent explicit consent/configuration.
- **Implemented intelligence package:** `app/intelligence/` provides conservative merchant alias resolution, category median/MAD anomalies, possible duplicate detection, recurring cadence and price changes, deterministic pace/monthly-median forecasts with backtesting, descriptive behavior features, historical budget guidance, scenario-based savings, component-only health data, constrained query plans and deduplicated/ranked insights. Current `/insights` endpoints consume the available anomaly/recurrence functions; other intelligence services remain internal until tenant-aware API contracts exist.
- **Implemented AI boundary:** `app/ai/` supplies strict tool argument models, principal-scoped dispatch, provider protocol/router, disabled-by-default provider configuration, prompt versioning, timeout/rate-limit/token tracking and structured answers. Provider adapters and API integration are deliberately absent; current data has no principal identity, so the tool registry cannot yet be safely connected to the database.
- **ML lifecycle:** `ml/data` registry and immutable manifests; preparation; group/time split; features; training; evaluation; local artifacts; model metadata; shadow inference; promotion/rollback. Raw and artifacts are ignored by git; manifest/code/tests are versioned.

## Suggested service interfaces

Use narrow protocols and typed result objects: `Categorizer.predict(features) -> CategoryPrediction[]`; `MerchantResolver.resolve(text, user_aliases) -> MerchantMatch`; `AnomalyDetector.detect(user_history, candidate_period) -> Anomaly[]`; `Forecaster.forecast(history, horizon) -> Forecast`; `FinancialTool.execute(user_id, validated_arguments) -> GroundedResult`. Each output carries `method`, `model_version` or rule version, evidence window, confidence/interval, and `insufficient_data` status as appropriate.

## Dataset and artifact layout

```text
ml/data/raw/<dataset>/<revision>/       # immutable local downloads, never commit
ml/data/processed/<dataset>/<hash>/     # deterministic normalized rows + manifest
ml/data/splits/<dataset>/<hash>/        # train/validation/test row IDs + split groups
ml/data/registry.yaml                   # source, license, provenance, review status
ml/artifacts/<model>/<version>/         # model file + model_card.json + checksums
ml/evaluation/reports/<run_id>/         # metrics, confusion, groups, evaluation data manifest
ml/experiments/                         # small configs and run metadata; no private data
```

Never overwrite raw. A new revision or preprocessing version creates a new path. Model artifact download/loading is limited to trusted local paths/checksums; do not deserialize arbitrary uploaded pickle files.

## Data privacy, security and operations

- Current database schema has no users, sessions, auth, retention, encryption policy or tenant boundary. Treat it as single-user local development only.
- Keep raw uploads out of logs; safe logs contain request/import IDs, row counts and sanitized error codes, not narration, merchant or amounts.
- Use per-user authorization at query boundary, upload content/size checks, no path-derived filenames, CSV formula-injection protection in any export, and untrusted-input handling for prompts.
- External AI calls remain disabled until purpose-specific consent, redaction, region/retention review, provider contract and user-level opt out are implemented.
- Version APIs and model outputs; monitor drift only on aggregated, consented, privacy-safe telemetry. Provide model rollback and user correction override.
- Do not use global peer comparisons or financial health scoring without validated methodology and disclosed missingness.

## Migration strategy

Add new optional response fields or new `/intelligence/*` routes; preserve `/api/v1/transactions`, analytics, budgets, goals, simulator and insights payloads. Keep new model predictions separate from persisted user category until reviewed. Introduce identity/tenant migrations before enabling shared hosting. Do not convert legacy demo routes in place as part of the model prototype.
