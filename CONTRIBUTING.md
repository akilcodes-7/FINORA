# Contributing to FINORA

Thank you for contributing to FINORA! Please follow these guidelines to keep financial calculations deterministic, code clean, and user data secure.

---

## 1. Development Workflow

1. Fork or branch from `main` using a descriptive branch name (e.g., `feat/budget-velocity`, `fix/cashflow-fallback`).
2. Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.local`. Never commit `.env` files, `.db` files, API keys, or real bank statements.
3. Preserve `Decimal(14, 2)` precision (`ROUND_HALF_UP`) for all monetary backend calculations—never introduce floating-point currency math.

## 2. Code Standards

- **Frontend:** TypeScript strictness, ESLint (`npm run lint`), `npm run build` passing, and `<MotionConfig reducedMotion="user">` respected for animations.
- **Backend:** FastAPI + Pydantic v2 schemas, SQLAlchemy 2, Alembic migrations for any schema change, and deterministic fallback when `AI_ENABLED=false`.

## 3. Testing Before Opening a PR

Run both suites locally before submitting:

```bash
# Frontend
cd frontend
npm run lint
npm run build

# Backend
cd backend
AI_ENABLED=false pytest tests --ignore=tests/test_postgresql_live.py -v
```

## 4. Commit & Pull Request Guidelines

- Keep commits focused and descriptive (e.g., `fix(dashboard): decouple cashflow range from header preset`).
- Include a clear summary of changes, verification commands run, and any migration steps in your Pull Request description.
- Do not include proprietary datasets, personal transaction exports, or generated build artifacts in pull requests.
