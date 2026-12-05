from decimal import Decimal, ROUND_HALF_UP
from statistics import median

CENT=Decimal("0.01")
def recommend_budget(category: str, completed_month_totals: list[Decimal], current_month_spend: Decimal, *, elapsed_days: int, days_in_month: int) -> dict:
    if elapsed_days<1 or days_in_month<elapsed_days:raise ValueError("invalid month day counts")
    if len(completed_month_totals)<3:return {"category":category,"status":"insufficient_history","required_completed_months":3,"suggested_limit":None,"projected_month_end":None,"overrun_probability":None}
    center=Decimal(str(median(completed_month_totals)))
    pace=current_month_spend*Decimal(days_in_month)/Decimal(elapsed_days)
    suggestion=center.quantize(CENT,rounding=ROUND_HALF_UP)
    return {"category":category,"status":"historical_guidance","completed_months":len(completed_month_totals),"suggested_limit":suggestion,"basis":"median of completed calendar months","current_spend":current_month_spend,"projected_month_end":pace.quantize(CENT,rounding=ROUND_HALF_UP),"pace_vs_suggestion_percentage":((pace-suggestion)*100/suggestion).quantize(CENT,rounding=ROUND_HALF_UP) if suggestion else None,"overrun_probability":None,"recommendation":"Review this historical reference against upcoming known expenses before changing the budget."}
