# Installation, Configuration & Running Locally

## Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.11+ (verified on Python 3.13.7)
- **PostgreSQL** 15+ *(optional — SQLite `sqlite:///./finora.db` works out of the box for local development)*

---

## 1. Environment Configuration

Copy the example templates and fill in local values. Never commit `.env` or `.env.local`.

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

### Backend Variables (`backend/app/core/config.py`)

| Variable | Default | Purpose |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `development`, `local`, `test`, `staging`, or `production` |
| `DATABASE_URL` | `sqlite:///./finora.db` | SQLAlchemy connection string (SQLite or `postgresql+psycopg://...`) |
| `SECRET_KEY` | `""` | JWT signing key (must be $\ge 32$ non-placeholder chars in `staging`/`production`) |
| `DEV_AUTH_BYPASS_ENABLED` | `false` | Local-dev-only auth fallback; forbidden in `staging`/`production` |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000` | Allowed frontend origins |
| `AI_ENABLED` | `true` | Enables external AI provider calls; deterministic fallback runs when `false` |
| `FINORA_AI_PROVIDER` | `gemini` | `gemini` or `grok` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | `""` / `gemini-3.5-flash-lite` | Optional Gemini credentials & model |
| `GROK_API_KEY` / `GROK_MODEL` | `""` / `grok-3-mini` | Optional Grok credentials & model |
| `SHADOW_MODE_ENABLED` / `SHADOW_V2_ENABLED` | `true` | Runs ML shadow classifiers alongside deterministic rules |

### Frontend Variables (`frontend/.env.local`)

| Variable | Default | Purpose |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | Base URL for the FastAPI backend |

---

## 2. Backend Setup & Database Migrations

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
```

Start the FastAPI server from the repository root or `backend/`:

```bash
# From D:\Finnova (or repo root)
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI docs:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

---

## 3. Frontend Setup & Run

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.
