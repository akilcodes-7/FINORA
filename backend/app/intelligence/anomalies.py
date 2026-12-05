from decimal import Decimal
from typing import Iterable

def median(values: Iterable[Decimal]) -> Decimal:
    ordered=sorted(values);n=len(ordered)
    if not n:raise ValueError("median requires observations")
    mid=n//2
    return ordered[mid] if n%2 else (ordered[mid-1]+ordered[mid])/Decimal(2)

def detect_large_transaction(amount: Decimal, category_history: Iterable[Decimal], *, minimum_history: int=8, robust_z_threshold: Decimal=Decimal("3.5")) -> dict:
    history=[x for x in category_history if x>=0]
    if len(history)<minimum_history:
        return {"flagged":False,"status":"insufficient_history","required_observations":minimum_history,"observations":len(history)}
    center=median(history);deviations=[abs(x-center) for x in history];mad=median(deviations)
    scale=mad*Decimal("1.4826")
    if scale==0:
        # A zero-MAD category is common for repeated fixed bills. A 50% increase
        # is an explicit configurable guard, not a learned probability.
        flagged=amount>center*Decimal("1.50") if center>0 else amount>0
        robust_z=None
    else:
        robust_z=(amount-center)/scale
        flagged=amount>center and robust_z>=robust_z_threshold
    change_pct=(amount-center)*100/center if center else None
    severity="high" if (change_pct is not None and change_pct>=200) else "warning"
    evidence="high" if len(history)>=24 else "medium"
    return {"flagged":bool(flagged),"status":"evaluated","type":"large_transaction","actual_amount":amount,"baseline_median":center,"median_absolute_deviation":mad,"robust_z_score":robust_z,"change_percentage":change_pct,"observations":len(history),"severity":severity if flagged else None,"confidence":evidence,"method":"category_median_mad","message":f"Amount is {change_pct:.1f}% above the user's category median." if flagged and change_pct is not None else None}

def detect_category_spike(current: Decimal, previous: Decimal, *, threshold_pct: Decimal=Decimal("25")) -> dict:
    if previous<=0:return {"flagged":False,"status":"zero_baseline","current_amount":current,"baseline_amount":previous,"change_percentage":None}
    change=(current-previous)*100/previous
    return {"flagged":change>=threshold_pct,"status":"evaluated","type":"category_spike","current_amount":current,"baseline_amount":previous,"change_percentage":change,"threshold_percentage":threshold_pct,"message":f"Spending is {change:.1f}% higher than the comparison period." if change>=threshold_pct else None}

def detect_possible_duplicate(candidate: dict, history: Iterable[dict], *, day_tolerance: int=1) -> dict:
    from datetime import timedelta
    from .merchants import normalize_merchant
    for existing in history:
        if candidate["amount"]!=existing["amount"]:continue
        if normalize_merchant(candidate.get("merchant") or candidate.get("description",""))!=normalize_merchant(existing.get("merchant") or existing.get("description","")):continue
        if abs((candidate["date"]-existing["date"]).days)<=day_tolerance:
            return {"possible_duplicate":True,"matched_date":existing["date"],"matched_amount":existing["amount"],"method":"same_normalized_merchant_amount_date_window"}
    return {"possible_duplicate":False,"method":"same_normalized_merchant_amount_date_window"}
