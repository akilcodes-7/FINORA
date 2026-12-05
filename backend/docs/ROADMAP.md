# Backend roadmap

## Phase 1 — audit and foundations (completed for the current prototype)

System audit, research notes, dataset registry, reproducible pinned dataset pipeline, grouped evaluation and architecture/security constraints documented. Financial arithmetic remains deterministic.

## Phase 2 — data intelligence (partial)

Merchant normalization/resolution primitives and categorization research baseline exist. Next: authenticated ownership, correction/merchant-alias persistence, import preview/data-quality report, transfer/refund signals and reviewed licensed labels. Do not enable auto-categorization before evaluation gates.

## Phase 3 — core intelligence (partial)

Anomaly and recurrence candidates are integrated in current routes; behavior, data quality, forecast, budget guidance, savings scenarios and health components have reusable services. Behavior, data quality and forecast now have API routes. Next: API-level tests, richer import quality diagnostics, historical backtests and safe-to-spend design from explicit verified cash/reserve/commitments.

## Phase 4 — prediction (baseline only)

Current forecast is a pace/history baseline without false confidence intervals. Next: chronological rolling-origin benchmark against naive, moving average and exponential smoothing when history is sufficient.

## Phase 5 — ARIA (fallback implemented; provider planned)

`POST /api/v1/aria/ask` supports finite intents and backend-derived results. Provider-neutral tool architecture exists but no provider is enabled. Broaden tools after authentication/isolation; external provider requires explicit consent, data minimization and redaction controls.

## Phase 6 — production hardening (not complete)

Add authentication/tenant boundaries, migration discipline, PostgreSQL integration/isolation tests, retention controls, model approval/drift monitoring, observability and reviewed real-data validation before shared deployment.
