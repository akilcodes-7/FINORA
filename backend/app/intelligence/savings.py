from decimal import Decimal, ROUND_HALF_UP

CENT=Decimal("0.01")
def reduction_scenarios(category_totals: dict[str,Decimal], reduction_percentages: tuple[Decimal,...]=(Decimal("5"),Decimal("10"),Decimal("15"))) -> list[dict]:
    """Scenarios are arithmetic illustrations, never asserted as avoidable spend."""
    output=[]
    for category,total in category_totals.items():
        for pct in reduction_percentages:
            if pct<0 or pct>100:raise ValueError("reduction percentage must be in [0,100]")
            monthly=(total*pct/100).quantize(CENT,rounding=ROUND_HALF_UP)
            output.append({"category":category,"assumed_reduction_percentage":pct,"baseline_monthly_spend":total,"scenario_monthly_savings":monthly,"scenario_annual_savings":(monthly*12).quantize(CENT),"is_guaranteed":False})
    return output
