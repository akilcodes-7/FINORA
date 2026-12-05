# FINORA — Backend Cleanup Report & Manifest

**Date:** 2026-11-27  
**Baseline Tests Before Cleanup:** 104 passed, 0 failed (`pytest backend/tests`)  
**Post-Cleanup + Hardening Tests:** 107 passed, 0 failed (`pytest backend/tests`)

---

## 1. Safely Removed Files

| File / Directory Path | Reason for Removal | Reference Checks Performed | Risk Assessment |
| :--- | :--- | :--- | :--- |
| `backend/services/ai_copilot.py` | Obsolete legacy ARIA implementation superseded by `backend/app/services/aria_copilot.py` | `Select-String` across `backend/**/*.py` confirmed zero imports outside `backend/services/` | **Low / None** — dead code |
| `backend/services/calculations.py` | Obsolete legacy financial calculation module superseded by `backend/app/services/financial_core.py` | `Select-String` across `backend/**/*.py` confirmed only imported by dead `backend/services/ai_copilot.py` | **Low / None** — dead code |
| `backend/services/__pycache__/` | Compiled bytecode for removed legacy `backend/services/` modules | Generated cache | **None** |
| `v/` (repository root) | Stray pytest cache directory created outside `.pytest_cache/` | Checked contents (`22-11-2026` cache dir) | **None** |
| `CACHEDIR.TAG` (repository root) | Stray pytest cache tag file at repository root | Standard cache marker | **None** |
| Dead `compat = FastAPI()` & `v1 = FastAPI()` in `backend/app/main.py` | Unused local FastAPI instances never mounted or referenced | Inspected `backend/app/main.py` lines 96, 374 | **None** |

---

## 2. Intentionally Retained Files (Verified Active or Required)

| File / Directory Path | Reason Retained |
| :--- | :--- |
| `backend/models/schemas.py` | Actively imported and re-exported by `backend/main.py` (lines 16-28) for backward compatibility. |
| `backend/data/seed_data.py` | Actively imported by `backend/app/core/init_db.py` (lines 10-13) to seed initial accounts, goals, and transactions. |
| `backend/migrations/*` | Alembic migration configuration and `0001_initial.py` baseline schema. |
| `backend/ml/models/transaction_classifier_v1/` & `v2/` | Active V1 and V2 shadow-mode model artifacts and registry. |
| `backend/ml/datasets/`, `evaluation/`, `reports/`, `training/` | Reproducibility scripts, evaluation benchmarks, and experimental reports. |
| `D:\FINORA_DATA\` | Canonical datasets, V2 engineered splits, independent evaluation benchmark, and mirrored reports. |
| `backend/app/ai/*` | Tool-calling orchestrator, contracts, and provider router (verified by `test_aria_copilot.py` and ready for LLM provider wiring). |
| `backend/finora.db` & `finora.db` | Existing SQLite database files preserved untouched per non-destructive constraint. |
