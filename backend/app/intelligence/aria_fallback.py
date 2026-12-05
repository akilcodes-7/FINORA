"""Grounded deterministic response formatter used when no LLM provider is enabled."""
from decimal import Decimal
from typing import Any


def format_fallback(intent: str, result: dict[str, Any]) -> dict[str, Any]:
    """Return a short answer derived only from the supplied verified service result."""
    if intent in {"spending_summary", "category_spending"}:
        total = Decimal(str(result.get("total_expenses", result.get("total", 0))))
        label = result.get("category")
        period = result.get("period", "the selected period")
        subject = f"{label} spending" if label else "Expenses"
        response = f"{subject} for {period}: {total:.2f}."
    elif intent == "compare_periods":
        change = result.get("expense_change_percentage")
        response = "Expense comparison is unavailable because the previous period has no recorded spending." if change is None else f"Expenses changed by {Decimal(str(change)):.2f}% versus the previous period."
    elif intent == "list_recurring":
        count = len(result.get("items", []))
        response = f"I found {count} recurring-payment candidate(s). These are candidates based on transaction history, not confirmed subscriptions."
    elif intent == "transactions_over_amount":
        count = len(result.get("items", []))
        response = f"I found {count} transaction(s) above {result.get('minimum_amount')}."
    else:
        response = "I can answer questions about spending summaries, category spending, period comparisons, recurring payments, and transactions above an amount."
    return {"response": response, "provider": "deterministic_fallback", "grounded_results": [result], "input_tokens": 0, "output_tokens": 0}
