# FINORA AI implementation roadmap

## Current state (inspected 22 Nov 2026)

Completed baseline: database-backed transaction CRUD/import, simple text rules, analytics aggregates, budgets, goals, deterministic savings reduction simulation, category-spike/budget anomaly checks, basic recurring candidate detection, one deterministic insights wrapper, SQLAlchemy and one initial migration. Three tests cover parsing/import and analytics only. `/api/v1` has no authentication or tenant scope. Legacy `/api/...` is seeded in-memory demo code. No ML datasets, model artifacts or evaluated models exist.

## Delivery stages and gates

| Stage | Deliverable | Gate / status |
| --- | --- | --- |
| 1. Research and architecture | Research, architecture, dataset registry, implementation decisions | Initial review complete; most dataset candidates remain pending/rejected pending independent license/provenance review. |
| 2. Data pipeline | Immutable downloads, hashes, schema/quality audit, normalized data, merchant/template grouped splits | Prototype complete for pinned synthetic dataset: immutable raw copy, SHA-256, AST-only generator inspection, 970 source rows, 112 exact duplicates removed, 858 unique records, 21 labels. Other datasets remain pending. |
| 3. First categorizer | Rule + word/char TF-IDF LogisticRegression baseline; training CLI, metrics, artifacts, confidence abstention | Prototype trained and evaluated; character TF-IDF won validation, grouped holdout accuracy 43.46%, macro-F1 0.424 across 21 labels; research-only. Results and low-confidence fallback are not production ready. |
| 4. Merchant intelligence and anomalies | normalization, conservative alias resolver, personalized robust MAD and duplicate candidates | Pure services and unit tests added. No persistence for corrections; no model/threshold precision study. |
| 5. Recurrence and forecasts | recurring intervals/price changes; month-end pace forecast and rolling median backtest | Recurrence service integrated into existing candidate endpoint; forecast/backtest service tested, but no forecast API route yet. |
| 6. Behavior/budget/savings/health | descriptive profile, budget pace/recommendations, deterministic scenarios, explainable health components | Pure deterministic services and tests added. No single composite score, no account balance assumptions. |
| 7. Insight ranking and query engine | typed claims, evidence, dedupe/ranking/status, constrained natural language query plan | Insight ranking/dedup is integrated in `/insights`; safe intent plan parser is implemented but not connected to DB execution. |
| 8. ARIA foundation | provider protocol, secure tool allow-list, schemas, injection tests, rate limits and disabled-by-default adapters | Provider-independent contracts, versioned prompt policy, principal-scoped tool registry/router, timeout, token counters and rate limiter added. No provider or external financial-data call is enabled. Async orchestration not exercised by this Windows test suite. |
| 9. Integration/evaluation | additive API routes, tenant security, regression suite, evaluation reports, model rollback | Existing anomalies/recurrence/insight routes enhanced without new paths. No tenant identity/auth; new tenant-sensitive API routes and production rollout remain blocked. Model artifacts are local, checksum-registered and research-only. |

## Next implementation sequence

1. Resolve identity/tenant design and add tenant scoping before enabling shared data or ARIA tools.
2. Acquire and review an independent real-world opt-in evaluation set; present synthetic evaluation as synthetic only.
3. Improve the classifier only with evidence: inspect its confusion matrix/low-support categories and compare calibration/abstention on fresh grouped validation data.
4. Add prediction metadata, correction storage, forecast and behavior API routes after tenant-aware migrations and auth are ready.
5. Add evaluated alert thresholds, real-world recurring labels, forecast backtesting against the simple pace baseline, and insight lifecycle/feedback persistence.

## Model promotion policy

Every run stores code revision, dataset manifest hash, preprocessing/features, split IDs, random seeds, package versions, parameters and metric report. Promotion requires no leakage, group-held-out metrics, category support review, calibration and a verified baseline comparison. A model must be shadowed before user-visible predictions; rollback is an artifact pointer change. Synthetic-only performance is labeled synthetic-only and cannot satisfy the real-world acceptance gate.

## First model run record

Latest prototype version: `tfidf_logreg_char_20261122T122007Z`. Dataset revision `8c1257ed776f74f83871a182ac06548efd8c1308`; source file SHA-256 `b05043a303e4e5ef83d0140c884d9dffd15cac8dddab084a31d3a5a9d3abf589`; 970 source records -> 858 after exact deduplication. Group holdout: 130 train groups, 33 validation groups, 41 test groups. Selected by validation macro-F1 among word, char, combined word+char. Test: accuracy 0.4346, macro-F1 0.4237, weighted-F1 0.4134, support 191, 21 categories. Brier 0.8099 and top-label ECE 0.2747 on raw uncalibrated probabilities. This result does not meet deployment acceptance criteria; artifact remains research-only. Artifacts/reports are local and git-ignored, while registry metadata is in `ml/models/registry.json`.
