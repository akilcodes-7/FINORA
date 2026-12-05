# FINORA — Shared Financial Intelligence Orchestrator Architecture

**Phase**: 1 (Backend Orchestration Layer)  
**Module**: `backend/app/services/intelligence_orchestrator.py`  
**Health Endpoint**: `GET /api/v1/intelligence/health` (Authenticated)

---

## 1. Architectural Separation of Concerns

FINORA separates financial intelligence into three non-overlapping layers orchestrated by `IntelligenceOrchestrator`:

```mermaid
flowchart TD
    Req["Authenticated Request (user_id)"] --> Auth["1. User Isolation & Ownership Guard"]
    Auth --> Det["2. Authoritative Deterministic Engine\n(financial_core, transaction_intelligence, pipeline, recurring)"]
    Auth --> ML["3. FINORA ML Layer (Shadow Mode)\n(shadow_classifier V2 + behavioral/anomaly signals)"]
    Det --> Gate{"4. Is Gemini Needed?\n(Ambiguous narration / Explanation / Scenario)"}
    ML --> Gate
    Gate -->|No| Combine["6. Conflict & Uncertainty Preservation"]
    Gate -->|Yes (minimal context)| AI["5. AIProvider (Gemini / Grok)\nStructured JSON + Pydantic + Cache + Rate Limit"]
    AI --> Combine
    Combine --> Out["7. OrchestratedIntelligenceResponse\n(authoritative_facts, ml_prediction, ai_interpretation,\nevidence, confidence, uncertainty, conflicts, provenance)"]
```

### Authority Rules
1. **Authoritative Ledger (`authoritative_facts`)**: `financial_core.py`, `transaction_intelligence.py`, and `pipeline.py` own amounts, dates, currencies, directions (`INCOME`, `EXPENSE`, `TRANSFER`, `REFUND`, `NEEDS_REVIEW`), balances (`None` when unknown), budgets, and goals. Neither ML nor Gemini can modify these facts.
2. **FINORA ML (`ml_prediction`)**: `shadow_classifier.py` (`transaction_classifier_v2`) runs strictly in `shadow_only=True` mode, providing category predictions, calibrated probabilities, and abstention without altering authoritative categories.
3. **Gemini AI (`ai_interpretation`)**: `ai_provider.py` (`GeminiProvider` / `GrokProvider`) is invoked **only** when contextual reasoning is useful (e.g., `Uncategorized` transaction descriptions or narrative explanations), receiving only the minimal user-scoped summary context (never raw full-database dumps or credentials).
4. **Conflict & Uncertainty Preservation**: When deterministic rules, ML V2, and Gemini disagree, `conflicts` records every discrepancy explicitly (`ConflictRecord`), `requires_review` is raised on low-confidence or conflicting interpretations, and `confidence` is `None` when not measurable.

---

## 2. Reusable Orchestration Contracts

- `OrchestratedIntelligenceResponse`:
  - `request_id`: UUID string per call
  - `intelligence_type`: `"transaction_interpretation" | "financial_overview" | "budget_assessment" | "insights_summary" | "goal_scenario" | "orion_query"`
  - `result`: Structured summary payload (hypothetical scenarios explicitly marked `is_hypothetical: true`)
  - `authoritative_facts`: Verified deterministic DB figures (nullable where unavailable)
  - `ml_prediction`: `MLSignal | None`
  - `ai_interpretation`: `AIInterpretationSignal | None`
  - `evidence`: `list[str]`
  - `confidence`: `float | None`
  - `uncertainty`: `list[str]`
  - `conflicts`: `list[ConflictRecord]`
  - `warnings`: `list[str]`
  - `requires_review`: `bool`
  - `source_provenance`: `SourceProvenance`

---

## 3. Module-Ready Entry Points

- `orchestrate_transaction_interpretation(...)` — Transactions & CSV Import
- `orchestrate_financial_overview(...)` — Overview, Cash Flow & Safe-to-Spend
- `orchestrate_budget_assessment(...)` — Budgets
- `orchestrate_insights_summary(...)` — Insights & Recurring Intelligence
- `orchestrate_goal_and_scenario(...)` — Savings Goals & Simulator
- `orchestrate_orion_query(...)` — ORION Assistant
- `get_health_status()` — Safe observability without secrets
