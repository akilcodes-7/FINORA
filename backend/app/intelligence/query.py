"""Constrained intent parsing; returns a plan and never emits SQL."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import re

CATEGORY_TERMS={"dining":"Dining","restaurants":"Dining","food":"Dining","groceries":"Groceries","grocery":"Groceries","travel":"Travel","transport":"Transport","shopping":"Shopping","utilities":"Utilities"}

@dataclass(frozen=True)
class FinancialQueryPlan:
    intent: str
    start_date: date|None=None
    end_date: date|None=None
    category: str|None=None
    minimum_amount: Decimal|None=None
    current_start: date|None=None
    current_end: date|None=None
    previous_start: date|None=None
    previous_end: date|None=None

def parse_financial_query(text: str, *, today: date) -> FinancialQueryPlan:
    q=text.casefold().strip()
    if not q:raise ValueError("query is empty")
    if "recurring" in q or "subscription" in q:return FinancialQueryPlan("list_recurring")
    if "compare" in q and ("month" in q or "period" in q):
        current_start=today.replace(day=1);previous_end=current_start-timedelta(days=1);previous_start=previous_end.replace(day=1)
        return FinancialQueryPlan("compare_periods",current_start=current_start,current_end=today,previous_start=previous_start,previous_end=previous_end)
    if "this year" in q:return FinancialQueryPlan("spending_summary",date(today.year,1,1),today)
    if "this month" in q or "month to date" in q:return FinancialQueryPlan("spending_summary",today.replace(day=1),today)
    if "last month" in q:
        end=today.replace(day=1)-timedelta(days=1);return FinancialQueryPlan("spending_summary",end.replace(day=1),end)
    m=re.search(r"(?:above|over|greater than)\s+(?:₹|inr\s*)?([\d,]+(?:\.\d{1,2})?)",q)
    if m:return FinancialQueryPlan("transactions_over_amount",minimum_amount=Decimal(m.group(1).replace(",","")))
    category=next((canonical for alias,canonical in CATEGORY_TERMS.items() if re.search(rf"\b{re.escape(alias)}\b",q)),None)
    if category and any(word in q for word in ("spend","spent","expenses","expense")):
        return FinancialQueryPlan("category_spending",category=category)
    raise ValueError("query is outside the supported deterministic intent set")
