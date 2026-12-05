from calendar import monthrange
from decimal import Decimal, ROUND_HALF_UP
from statistics import median

def forecast_month_end(current_spend: Decimal, *, elapsed_days: int, days_in_month: int, previous_month_totals: list[Decimal]) -> dict:
    if elapsed_days<1 or days_in_month<elapsed_days:raise ValueError("elapsed_days must be within the month")
    pace=current_spend*Decimal(days_in_month)/Decimal(elapsed_days)
    history=sorted(previous_month_totals)
    if len(history)<3:
        return {"forecast_amount":pace.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP),"method":"month_to_date_linear_pace","historical_months":len(history),"uncertainty":"high","observed_reference_range":None,"confidence_interval":None,"warning":"Limited history; pace extrapolation is not a guaranteed outcome."}
    middle=Decimal(str(median(history)))
    estimate=(pace+middle)/Decimal(2)
    # This is an observed historical scenario range, not a statistical interval.
    low=min(history);high=max(history)
    return {"forecast_amount":estimate.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP),"method":"blend_current_pace_and_historical_median","historical_months":len(history),"uncertainty":"moderate","observed_reference_range":{"low":low,"high":high,"kind":"historical_min_max_not_confidence_interval"},"confidence_interval":None,"warning":"Forecast is uncertain and may not reflect upcoming changes."}

def backtest_monthly_median(month_totals: list[Decimal], *, minimum_training_months: int=3) -> dict:
    errors=[];predictions=[]
    for i in range(minimum_training_months,len(month_totals)):
        prior=month_totals[i-minimum_training_months:i]
        expected=Decimal(str(median(prior)));actual=month_totals[i];errors.append(actual-expected);predictions.append({"actual":actual,"predicted":expected})
    if not errors:return {"status":"insufficient_history","forecast_count":0,"mae":None,"rmse":None,"bias":None,"predictions":[]}
    mae=sum((abs(e) for e in errors),Decimal(0))/len(errors)
    rmse=(sum((e*e for e in errors),Decimal(0))/len(errors)).sqrt()
    bias=sum(errors,Decimal(0))/len(errors)
    return {"status":"evaluated","forecast_count":len(errors),"mae":mae,"rmse":rmse,"bias":bias,"predictions":predictions}
