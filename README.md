# FINORA — Financial Intelligence Platform

FINORA is a full-stack personal financial intelligence platform built to turn raw, noisy bank statements and multi-rail transactions (UPI, IMPS, NEFT, cards, cash) into clear, deterministic, explainable financial insight.

---

## 1. Problem Statement

Personal finance apps often fall into two traps: either they display raw transaction lists that require manual spreadsheet effort to interpret, or they rely on brittle heuristics and opaque AI guesses that misclassify refunds, internal transfers, and recurring commitments—corrupting net spending, cash flow, and budget calculations.

## 2. Solution & Product Overview

FINORA combines **deterministic financial accounting** (`Decimal(14, 2)` precision, transfer exclusion, refund netting, SHA-256 idempotent deduplication) with a **hybrid transaction intelligence pipeline** (canonical merchant rules, heuristics, scikit-learn shadow classifiers, and optional Gemini/Grok AI enrichment) and an editorial **Next.js + Recharts** analytics frontend.

### Key Features & Modules
- **Financial Command Centre (Overview):** Income, gross vs. refund-adjusted net expenses, net cash flow, savings rate, uncategorized/needs-review counts, decoupled multi-month Cash Flow trends (`3M` / `6M` / `12M` with daily fallback), synchronized Spending Breakdown donut + inline category/merchant/payment-rail drill-down, 8-week **Spending Rhythm** daily heatmap, visual **Recent Activity** feed, and **Needs Attention** alerts.
- **Transaction Intelligence & CSV Import:** Indian bank statement normalization, multi-rail parsing, merchant canonicalization, confidence-scored categorization, refund linking, transfer detection, and review-queue workflows.
- **Smart Budgets & Safe-to-Spend:** Refund-adjusted net category spending, daily/monthly spending velocity, period-end projections, historical comparison, and safe-to-spend runway calculations.
- **Goals, What-If Simulator & Insights:** Savings goal tracking, financial scenario modeling, and deterministic financial health scoring.
- **ARIA / ORION Financial Advisor:** Explainable copilot grounded in real user-scoped backend metrics, with deterministic fallback when external AI is disabled.

---

## 3. Technology Stack

- **Frontend:** Next.js `16.4.6` (App Router, Turbopack), React `19.3.0`, TypeScript, Tailwind CSS v4, Recharts, Framer Motion (`MotionConfig reducedMotion="user"`), Lucide Icons, self-hosted IBM Plex Sans & IBM Plex Mono (`@fontsource`).
- **Backend:** FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic v2, `pydantic-settings`, `httpx`.
- **Database:** SQLite (local development) and PostgreSQL (`psycopg[binary]`, production/integration).
- **ML & AI:** `scikit-learn` (`transaction_classifier_v1` & `transaction_classifier_v2` TF-IDF + Logistic Regression shadow models), optional Gemini / Grok providers with strict rate-limiting, timeouts, and deterministic fallback.

---

## 4. System Architecture

```mermaid
flowchart LR
    UI["Next.js 16 Frontend\n(React 19 + Recharts + Tailwind v4)"] -->|REST JSON + JWT Cookie/Bearer| API["FastAPI Backend\n(/api/* & /api/v1/*)"]
    API --> ORCH["Shared Intelligence Orchestrator\n(Deterministic Decimal(14,2) Services)"]
    ORCH --> PIPE["Transaction Pipeline\n(Normalize -> Rules -> ML Shadow -> Review)"]
    PIPE --> ML["scikit-learn Classifiers\n(v1 / v2 .joblib)"]
    ORCH -.->|Optional, timeout + fallback| AI["Gemini / Grok AI Provider"]
    API --> DB["SQLAlchemy 2 + Alembic\n(SQLite dev / PostgreSQL prod)"]
```

---

## 5. Transaction Intelligence & ML Pipeline

1. **Rail & Narrative Normalization:** Strips noisy UPI/IMPS/NEFT/POS boilerplate to extract clean merchant tokens.
2. **Multi-Tier Categorization:** User corrections $\rightarrow$ Canonical merchant rules $\rightarrow$ Deterministic heuristics $\rightarrow$ Review queue for low-confidence items.
3. **Shadow ML Classification:** `backend/app/services/shadow_classifier.py` evaluates `transaction_classifier_v1` and `transaction_classifier_v2` (`scikit-learn` `.joblib` artifacts in `backend/ml/models/`) without overriding deterministic financial invariants.
4. **Ledger Integrity:** Enforces `Decimal(14, 2)` (`ROUND_HALF_UP`), SHA-256 idempotency keys, automatic transfer exclusion from spending/income totals, and refund linking (`0002_add_refund_of_transaction_id.py`).

---

## 6. Database Design & Migrations

Alembic migrations live in `backend/migrations/versions/`:
- `0001_initial.py` — Core users, accounts, transactions, budgets, goals, and intelligence tables.
- `0002_add_refund_of_transaction_id.py` — Refund-to-original-transaction linkage.
- `0003_sync_full_models.py` — Full schema synchronization for Phase 1–4 models.

---

## 7. API Overview

- **Health Check:** `GET /api/health`
- **Frontend Compatibility Layer:** `/api/*`
- **Versioned REST API:** `/api/v1/*` (JWT cookie/bearer authentication, strict user-scoped isolation)
- **Interactive OpenAPI Docs (when backend is running):**
  - Swagger UI: `http://127.0.0.1:8000/docs`
  - ReDoc: `http://127.0.0.1:8000/redoc`

---

## 8. Project Directory Structure

```text
FINORA/
├── backend/
│   ├── app/                  # FastAPI routers, models, schemas, services, core config
│   ├── data/                 # Seed utilities
│   ├── docs/                 # Backend & AI architecture docs
│   ├── migrations/           # Alembic migrations (0001..0003)
│   ├── ml/                   # Taxonomy, feature extractors, training, evaluation, v1/v2 models
│   ├── tests/                # Pytest suite (unit, pipeline, auth, phases 1-4)
│   ├── alembic.ini
│   ├── docker-compose.yml
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   ├── public/               # App static assets (aria_hologram.png, SVGs)
│   ├── src/
│   │   ├── app/              # Next.js App Router pages (/, /login, /register)
│   │   ├── components/       # Dashboard, Transactions, Budgets, Goals, Simulator, Insights, ORION
│   │   ├── lib/              # API client, formatting, helpers
│   │   └── types/            # TypeScript contracts
│   ├── eslint.config.mjs
│   ├── next.config.ts
│   └── package.json
├── docs/
│   ├── README.md             # Index of architecture, ML, and phase reports
│   └── reports/              # Phase 1-4, evaluation, and UI redesign reports
├── .github/workflows/ci.yml  # GitHub Actions CI (frontend lint/build + backend pytest)
├── .env.example
├── CONTRIBUTING.md
├── LICENSE
├── NOTICE
├── SECURITY.md
└── THIRD_PARTY_NOTICES.md
```

---

## 9. Prerequisites & Setup

- **Node.js** 20+ and **npm**
- **Python** 3.11+ (tested with 3.13)
- **PostgreSQL** 15+ (optional; SQLite works out of the box for local development)

### 1. Environment Setup
Copy the example environment files and populate local values (never commit real `.env` files):

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

Key environment variables (`backend/app/core/config.py`):
- `ENVIRONMENT` (`development` | `staging` | `production`)
- `DATABASE_URL` (defaults to `sqlite:///./finora.db`; set `postgresql+psycopg://...` for PostgreSQL)
- `SECRET_KEY` (required 32+ char random secret in staging/production)
- `CORS_ORIGINS` (comma-separated allowed origins)
- `AI_ENABLED`, `FINORA_AI_PROVIDER` (`gemini` | `grok`), `GEMINI_API_KEY`, `GROK_API_KEY`
- `NEXT_PUBLIC_API_URL` (frontend API base URL, e.g. `http://127.0.0.1:8000`)

### 2. Backend Installation, Migrations & Run
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Installation & Run
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

---

## 10. Testing & Verification

### Frontend
```bash
cd frontend
npm run lint
npm run build
```

### Backend
```bash
cd backend
# Run SQLite test suite deterministically without external AI calls
AI_ENABLED=false pytest tests --ignore=tests/test_postgresql_live.py -v
```

---

## 11. Dataset Provenance & Limitations

- Raw/processed third-party datasets and the internal 100,000-record synthetic corpus (`finora_synthetic_corpus_100k`) are **excluded** from this public repository. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and `backend/ml/data/registry.yaml`.
- Synthetic evaluation benchmarks (e.g., `backend/ml/evaluation/datasets/finora_independent_eval_v1.json`) validate pipeline behavior and model separation, and are **not** substitutes for production bank-statement accuracy claims.
- Live browser screenshots are omitted until captured from a clean local preview session.

---

## 12. Security & Privacy

- Production/staging startup enforces `SECRET_KEY` length ($\ge 32$ chars) and rejects `DEV_AUTH_BYPASS_ENABLED=true`.
- Local `.env` files, SQLite `.db` files, and private transaction datasets are excluded via `.gitignore`.
- See [SECURITY.md](SECURITY.md) for vulnerability reporting and secret handling guidelines.

---

## 13. Roadmap

- PostgreSQL production deployment templates & automated backup verification
- Expanded multi-bank PDF/CSV statement parser adapters
- End-to-end Playwright browser regression suite in CI

---

## 14. Documentation & Technical Reports

See [docs/README.md](docs/README.md) for the complete index of architecture audits, Phase 1–4 implementation reports, ML evaluation reports, and UI redesign documentation under `docs/reports/`.

---

## 15. License & Acknowledgements

Original FINORA source code is licensed under the [MIT License](LICENSE). See [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party library, font, icon, and dataset attributions.
