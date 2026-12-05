from decimal import Decimal, ROUND_HALF_UP

def health_components(*, monthly_income: Decimal, monthly_expenses: Decimal, monthly_savings_history: list[Decimal], observed_months: int, verified_liquid_balance: Decimal|None=None) -> dict:
    """Expose measurable components, not an unvalidated aggregate score."""
    savings_rate=((monthly_income-monthly_expenses)*100/monthly_income).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP) if monthly_income>0 else None
    expense_burden=(monthly_expenses*100/monthly_income).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP) if monthly_income>0 else None
    consistency=None
    if len(monthly_savings_history)>=3:
        positive=sum(1 for x in monthly_savings_history if x>0)
        consistency=(Decimal(positive)*100/len(monthly_savings_history)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    runway=(verified_liquid_balance/monthly_expenses).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP) if verified_liquid_balance is not None and monthly_expenses>0 else None
    return {"status":"evaluated" if observed_months>=3 else "limited_history","score":None,"components":{"savings_rate_percentage":{"value":savings_rate,"status":"available" if savings_rate is not None else "income_unavailable"},"expense_burden_percentage":{"value":expense_burden,"status":"available" if expense_burden is not None else "income_unavailable"},"positive_savings_month_share_percentage":{"value":consistency,"status":"available" if consistency is not None else "requires_three_months"},"liquid_runway_months":{"value":runway,"status":"available_from_verified_balance" if runway is not None else "verified_balance_unavailable"}},"note":"Components are descriptive and are not a credit score or validated overall financial-health score."}
