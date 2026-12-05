# API reference (current backend)

Base URL: `http://localhost:8000/api/v1`; OpenAPI at `/docs`. Dates use ISO `YYYY-MM-DD`. Clients should parse monetary values with decimal-safe arithmetic. Errors use `detail.code` and `detail.message`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Health status |
| GET, POST | `/transactions` | List/filter/page and create |
| GET, PUT, DELETE | `/transactions/{transaction_id}` | Retrieve, replace, delete |
| POST | `/transactions/import` | Multipart CSV import, field `file` |
| GET | `/analytics/overview` | Totals/net; balance is null |
| GET | `/analytics/spending-by-category` | Expense totals by category |
| GET | `/analytics/cash-flow` | Day/week/month income, expense, net |
| GET | `/analytics/period-comparison` | Compare explicit windows |
| GET | `/analytics/trends` | Monthly overview series |
| GET, POST | `/budgets` | List/create budgets |
| PUT, DELETE | `/budgets/{budget_id}` | Update/delete |
| GET, POST | `/goals` | List/create goals |
| PUT, DELETE | `/goals/{goal_id}` | Update/delete |
| POST | `/goals/{goal_id}/contributions` | Add contribution |
| POST | `/simulator/savings` | Deterministic reduction scenarios |
| GET | `/insights/anomalies` | Anomaly candidates |
| GET | `/insights/subscriptions` | Recurring-payment candidates |
| GET | `/insights` | Ranked insights |
| POST | `/aria/ask` | Deterministic fallback for supported questions |
| GET | `/intelligence/behavior` | Descriptive behavior features; optional date filters |
| GET | `/intelligence/data-quality` | Completeness checks and known schema limitations |
| GET | `/intelligence/forecast` | Current month-end expense forecast; optional `category` |

`/aria/ask` body: `{"question":"Compare this month with last month"}`. It returns `provider: deterministic_fallback`, grounded results and token counts zero. Supported classes: spending summary, known category spending, current-vs-previous month, recurring candidates and transactions above a numeric amount. It neither calls a model nor produces SQL.

No authentication or tenant IDs exist. These contracts are suitable only for local single-user development. Do not expose as a shared multi-user API until authorization and ownership isolation are implemented and tested.
