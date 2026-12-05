# Financial intelligence services

## Implemented

- **Transaction/merchant primitives:** existing rule categorization and dedupe key; new narration normalization, exact alias precedence and conservative fuzzy resolution with ambiguity abstention.
- **Anomalies:** comparable month-to-date comparison, category-history median/MAD large-charge candidate, category spike and possible-duplicate helpers.
- **Recurring payments:** cadence and stable-amount candidates from weekly through annual intervals, with price-change evidence. They remain candidates pending user confirmation.
- **Behavior:** descriptive weekday/weekend, category, fixed/variable heuristic, merchant concentration, monthly totals and post-income spending; no psychological labels.
- **Forecasting:** month-end pace blended with historical median when available, high uncertainty for short history, plus median backtest MAE/RMSE/bias.
- **Budget/savings:** historical median budget reference and explicit arithmetic reduction scenarios.
- **Health:** component measures and coverage states, no composite score. Liquid runway requires an explicitly verified balance.
- **Data quality:** `/api/v1/intelligence/data-quality` reports row-field checks, calendar-month gaps, unknown currency and current duplicate-key protections without manufacturing a quality score.
- **Behavior and forecasting API:** `/api/v1/intelligence/behavior` exposes descriptive transaction-history features; `/api/v1/intelligence/forecast` exposes a month-end baseline with history and limitations.
- **Query/ARIA:** finite intent parser (never SQL) and `/api/v1/aria/ask` deterministic answers for spending summaries, category spend, month comparisons, recurring candidates and amount thresholds. Unsupported questions explain supported intents.

## Integration status

Existing API includes transaction CRUD/import; overview, category, cash-flow, period comparison and trends; budgets, goals/contributions and savings simulator; anomaly, subscription and insight routes. `POST /api/v1/aria/ask` accepts `{"question":"How much did I spend this month?"}` and returns `provider: deterministic_fallback`, grounded results and zero token counts. No external model is used.

Other new services are not all public endpoints. No safe-to-spend endpoint is provided because no verified balance/reserve/commitment source exists. Imported transaction histories may be incomplete and are not treated as complete financial reality.

Before adding correction/profile endpoints, add authenticated ownership and deletion/export. Before safe-to-spend, require explicit verified cash, reserve, commitments and horizon. Forecast evaluation must be chronological. Endpoints should return method, evidence/coverage and limitations where they affect decisions.
