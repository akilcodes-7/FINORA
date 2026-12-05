# FINORA Financial Intelligence Platform — Backend Engine

FastAPI enterprise-grade financial API utilizing SQLAlchemy 2, SQLite / PostgreSQL persistence, Pydantic v2, and deterministic `Decimal(14, 2)` monetary arithmetic.

The backend unifies the core persistence layer, the transaction intelligence pipeline, multi-user authentication with strict data isolation, institutional-grade financial health analytics, and the ARIA deterministic intelligence copilot.

---

## 1. Quick Start

### Prerequisites
- Python 3.11+
- Working directory: `d:\Finnova\backend`

### Running the Server
```powershell
cd d:\Finnova\backend
$env:PYTHONPATH="."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI documentation is available at:
- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

---

## 2. Architecture & Design Principles

1. **Deterministic Calculations Only**: All financial arithmetic uses `Decimal(14, 2)` with `ROUND_HALF_UP` rounding. No floating-point rounding errors or hallucinated numbers.
2. **Dual-Contract Support**:
   - `/api/*`: Seamless, zero-downtime compatibility layer for the Next.js frontend (`frontend/src/lib/api.ts`).
   - `/api/v1/*`: Full RESTful API with strict JWT authentication, user scoping, CSV imports, and intelligence analytics.
3. **Transaction Intelligence Pipeline**:
   - Rail and narrative normalization (strips UPI, POS, ACH boilerplate).
   - Multi-tier categorization: User Corrections $\rightarrow$ Canonical Merchant Rules $\rightarrow$ Heuristics $\rightarrow$ Review Queue.
   - Idempotent deduplication via SHA-256 dedupe keys.
   - Automatic transfer and refund detection.
   - Atomic account balance synchronization.
4. **Institutional Financial Health**: Transparent, deterministic 4-part scoring (Savings Rate, Debt Leverage, Emergency Runway, Investment Accumulation) producing a letter grade (A+ through D).
5. **Deterministic ARIA Assistant**: Grounded local copilot with zero LLM hallucination, executing structured financial tools directly against persistent database ledgers.

---

## 3. Running the Test Suite

FINORA maintains 100% test pass rate across 35 comprehensive tests covering unit, pipeline, security, and integration workflows:

```powershell
cd d:\Finnova\backend
$env:PYTHONPATH="."
pytest -v
```

### Test Coverage Summary:
- `tests/test_auth_isolation.py`: User registration, PBKDF2 password hashing, JWT authentication, and strict multi-tenant boundary enforcement.
- `tests/test_transaction_pipeline.py`: Ingestion, normalization, deduplication, user correction overrides, and atomic account balance updates.
- `tests/test_financial_analytics.py`: Safe-to-Spend formula, Financial Health Score, Cash Flow summary, and Savings Simulation.
- `tests/test_aria_copilot.py`: Deterministic ARIA copilot tools, query parsing, and grounded metrics.
- `tests/test_unified_api.py`: End-to-end integration across all `/api/*` and `/api/v1/*` endpoints.
- `tests/test_intelligence.py`: Anomaly detection, merchant resolution, forecasting, and data quality checks.
- `tests/test_ml_pipeline.py`: ML categorizer inference and dataset preparation.
- `tests/test_services.py`: Decimal currency parsing, Indian number formats, and idempotent CSV imports.

---

## 4. Documentation Index

- [`docs/FINORA_BACKEND_COMPLETION_AUDIT.md`](docs/FINORA_BACKEND_COMPLETION_AUDIT.md): Architectural convergence audit and decision log.
- [`docs/FINORA_FRONTEND_API_INTEGRATION.md`](docs/FINORA_FRONTEND_API_INTEGRATION.md): Complete API contracts, request/response schemas, and integration guide.
- [`docs/FINANCIAL_INTELLIGENCE.md`](docs/FINANCIAL_INTELLIGENCE.md): Deterministic calculations and intelligence specifications.
- [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md): Detailed endpoint reference.
