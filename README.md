# FINORA — Personal Financial Intelligence Platform

FINORA turns raw, noisy bank statements and everyday UPI, card, and cash transactions into clear, trustworthy, explainable financial insight—combining deterministic accounting with hybrid transaction intelligence and an interactive Next.js analytics workspace.

---

## 1. The Problem FINORA Solves

Most people track money across multiple bank accounts, UPI apps, cards, and CSV statements. Raw transaction descriptions look like `UPI/DR/432109/SWIGGY/HDFC`, refunds appear as separate credits that skew spending totals, and internal self-transfers look like income or expenses.

## 2. Why Typical Expense Trackers Fall Short—and What FINORA Adds

| Typical Expense Trackers | What FINORA Adds |
| --- | --- |
| Floating-point rounding errors or unverified balances | Deterministic `Decimal(14, 2)` (`ROUND_HALF_UP`) ledger math; never fabricates unknown balances |
| Refunds & self-transfers distort spending totals | Automatic transfer exclusion and refund-to-expense linkage (`refund_of_transaction_id`) |
| Opaque "AI-only" guesses | Deterministic-first pipeline (User Corrections $\rightarrow$ Canonical Merchant Rules $\rightarrow$ Heuristics $\rightarrow$ Review Queue) with non-authoritative ML shadow logging |
| Static charts with no drill-down | Decoupled `3M`/`6M`/`12M` Cash Flow, synchronized Spending Breakdown drill-down, 8-week Spending Rhythm heatmap, and Needs Attention alerts |

---

## 3. Key Features (In Simple Terms)

- **Financial Command Centre (Overview):** See income, gross vs. refund-adjusted net expenses, net cash flow, savings rate, Cash Flow trends (`3M`/`6M`/`12M`), Spending Breakdown by category/merchant/payment rail, an 8-week daily **Spending Rhythm** heatmap, and a **Needs Attention** panel.
- **Smart CSV Import & Review Center:** Upload Indian bank CSV statements, automatically deduplicate rows (`SHA-256`), flag uncertain items (`needs_review`), and teach the system with one-click or bulk corrections.
- **Smart Budgets & Safe-to-Spend:** Track budget utilization, daily/monthly spending velocity, projected period-end overspending, and remaining safe-to-spend runway.
- **Recurring Payments, Savings Goals & Simulator:** Detect recurring commitments, track goal contributions, and run deterministic "what-if" savings simulations.
- **ORION / ARIA Financial Assistant:** Ask plain-English questions backed by real user-scoped database metrics—with a deterministic fallback when external AI (`Gemini` / `Grok`) is disabled.

---

## 4. How FINORA Works (System Workflow)

1. **Ingest:** Transactions enter via manual entry or CSV statement import (`/api/v1/transactions/import`).
2. **Normalize & Deduplicate:** Narratives are cleaned across payment rails (UPI, IMPS, NEFT, card), deduplicated via SHA-256 keys, and checked for transfers/refunds.
3. **Categorize & Explain:** User correction rules and canonical merchant registries assign categories; scikit-learn models (`v1`/`v2`) log shadow predictions for evaluation without overriding deterministic totals.
4. **Orchestrate & Visualize:** FastAPI intelligence services aggregate user-scoped metrics for the Next.js 16 Dashboard, Analytics, Budgets, Goals, Simulator, and ARIA views.

---

## 5. System Architecture

```mermaid
flowchart LR
    UI["Next.js 16 Frontend\n(React 19, TypeScript, Recharts, Tailwind v4)"] -->|REST JSON + JWT Cookie/Bearer| API["FastAPI Backend\n(/api/* & /api/v1/*)"]
    API --> AUTH["JWT & Session Cookie Auth\n(Strict User Isolation)"]
    API --> ORCH["Shared Intelligence Orchestrator\n(Decimal(14,2) Deterministic Core)"]
    ORCH --> PIPE["Transaction Pipeline\n(Normalize -> Rules -> Dedupe -> Review)"]
    PIPE -.->|Shadow-only logging| ML["scikit-learn Classifiers\n(transaction_classifier_v1 / v2)"]
    ORCH -.->|Optional, timeout + fallback| AI["Gemini / Grok AI Provider"]
    API --> DB["SQLAlchemy 2 + Alembic\n(SQLite dev / PostgreSQL prod)"]
```

---

## 6. Technology Stack

- **Frontend:** Next.js `16.4.6` (App Router, Turbopack), React `19.3.0`, TypeScript `^5`, Tailwind CSS `4.3.3`, Recharts `^3.11.0`, Framer Motion `^14.14.0` (`MotionConfig reducedMotion="user"`), Lucide Icons (`lucide-react`), self-hosted IBM Plex Sans & IBM Plex Mono (`@fontsource`).
- **Backend:** FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic v2, `pydantic-settings`, `httpx`.
- **Database:** SQLite (local development) and PostgreSQL (`psycopg[binary]`).
- **ML & AI:** `scikit-learn` TF-IDF + Logistic Regression shadow models (`model.joblib`), optional Gemini (`gemini-3.5-flash-lite`) or Grok (`grok-3-mini`) with deterministic fallback.

---

## 7. Screenshots

> *These screenshots were captured from a live local FINORA demonstration account populated with synthetic financial transactions. They demonstrate application functionality and do not contain real customer financial information.*

### Financial Command Centre
- **Light Theme:**
  ![Financial Command Centre — Light](docs/screenshots/financial-command-centre-light.png)
- **Dark Theme:**
  ![Financial Command Centre — Dark](docs/screenshots/financial-command-centre-dark.png)

### Transaction Intelligence
- **Transactions & Review Center:**
  ![Transactions & Review Center](docs/screenshots/transactions-review-center.png)

### Financial Planning
- **Smart Budgets & Safe-to-Spend:**
  ![Smart Budgets & Safe-to-Spend](docs/screenshots/smart-budgets-safe-to-spend.png)

### AI Financial Assistant
- **ORION Financial Assistant:**
  ![ORION Financial Assistant](docs/screenshots/orion-financial-assistant.png)

---

## 8. Installation & Local Setup

### Prerequisites
- **Node.js** 20+ and **npm**
- **Python** 3.11+ (verified on 3.13.7)
- **PostgreSQL** 15+ *(optional; SQLite works out of the box)*

### Step 1: Clone & Configure Environment
```bash
git clone https://github.com/akilcodes-7/FINORA.git
cd FINORA
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```
Never commit `.env`, `.env.local`, or `.db` files. See [docs/getting-started/installation.md](docs/getting-started/installation.md) for full variable descriptions.

### Step 2: Backend Setup, Migrations & Execution
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
cd ..
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### Step 3: Frontend Setup & Execution
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:3000**.

---

## 9. Testing & API Documentation

- **Interactive API Docs (when backend is running):** `http://127.0.0.1:8000/docs` (Swagger UI) and `http://127.0.0.1:8000/redoc`.
- **Route Inventory:** [docs/api/api-reference.md](docs/api/api-reference.md).
- **Run Frontend Checks:**
  ```bash
  cd frontend
  npm run lint
  npm run build
  ```
- **Run Backend Pytest (from repository root):**
  ```powershell
  $env:AI_ENABLED="false"
  $env:ENVIRONMENT="test"
  $env:PYTHONPATH="backend;."
  pytest backend/tests --ignore=backend/tests/test_postgresql_live.py -v
  ```
See [docs/development/testing-and-migrations.md](docs/development/testing-and-migrations.md) for current verified test results and known pre-existing failures.

---

## 10. Dataset & ML Evaluation Limitations

- Raw/processed third-party datasets and the internal 100,000-record synthetic corpus (`finora_synthetic_corpus_100k`) are **excluded** from this public repository.
- On synthetic validation/test splits, `transaction_classifier_v2` reaches `0.9945` Macro F1; on the independent synthetic evaluation benchmark (`finora_independent_eval_v1`), it scores `0.4724` Macro F1 (`0.4836` accuracy). Synthetic metrics do **not** represent real-world bank-statement accuracy, and shadow ML predictions never overwrite authoritative rules.
- Full details: [docs/machine-learning/intelligence-pipeline.md](docs/machine-learning/intelligence-pipeline.md).

---

## 11. Security & Privacy

- Production/staging startup enforces `DEV_AUTH_BYPASS_ENABLED=false` and a `SECRET_KEY` of at least 32 characters (`backend/app/core/config.py`).
- `.env*`, local `.db` files, raw datasets, and personal financial exports are excluded via [.gitignore](.gitignore).
- Vulnerability reporting policy: [SECURITY.md](SECURITY.md).

---

## 12. Project Structure & Documentation Navigation

```text
FINORA/
├── README.md
├── LICENSE / NOTICE / THIRD_PARTY_NOTICES.md
├── CONTRIBUTING.md / SECURITY.md
├── .env.example / .gitignore
├── .github/workflows/ci.yml
├── docs/
│   ├── README.md                  # Full documentation index
│   ├── getting-started/           # Installation & configuration
│   ├── architecture/              # System overview & database design
│   ├── features/                  # Module-by-module guide
│   ├── api/                       # Verified API reference
│   ├── machine-learning/          # Intelligence pipeline & ML limitations
│   ├── development/               # Testing, migrations & troubleshooting
│   └── reports/                   # Phase 1-4, audit & UI reports
├── backend/                       # FastAPI, SQLAlchemy, Alembic, ML & pytest
└── frontend/                      # Next.js 16, React 19, Recharts & Tailwind v4
```

Browse all guides starting at **[docs/README.md](docs/README.md)**.

---

## 13. Contributing, License & Attribution

- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md).
- **License:** Original FINORA source code is licensed under the [MIT License](LICENSE).
- **Third-Party Notices:** See [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party library, font, icon, and dataset attributions.
