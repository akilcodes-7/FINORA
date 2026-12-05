"""
FINORA Financial Intelligence Platform - Unified Entry Point
This module exports the unified FastAPI application backed by persistent SQLite storage,
deterministic calculation engines, multi-user authentication, and ARIA copilot.
"""

from typing import List, Optional
import os

try:
    from app.main import app
except ImportError:
    from backend.app.main import app

# Re-export legacy models and services for backwards compatibility
from backend.models.schemas import (
    Transaction,
    Account,
    Goal,
    Subscription,
    CategorySpend,
    FinancialHealthScore,
    SimulationRequest,
    SimulationResponse,
    CashFlowSummary,
    AIChatRequest,
    AIChatResponse,
)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
