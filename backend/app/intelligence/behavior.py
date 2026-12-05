from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

CENT=Decimal("0.01")
FIXED_CATEGORIES={"housing","rent","rent & mortgage","utilities","insurance","loan payment","emi"}

def analyze_behavior(transactions: list[dict]) -> dict:
    """Descriptive features only; no personality, diagnosis, or peer comparison."""
    expenses=[t for t in transactions if t["transaction_type"]=="expense"]
    if not expenses:return {"status":"insufficient_data","transaction_count":len(transactions),"features":{}}
    weekday=weekend=Decimal(0);monthly=defaultdict(lambda:Decimal(0));category=defaultdict(lambda:Decimal(0));merchant=defaultdict(lambda:Decimal(0));fixed=variable=Decimal(0)
    for t in expenses:
        amount=Decimal(t["amount"]);d=t["transaction_date"];weekday_flag=d.weekday()<5
        if weekday_flag:weekday+=amount
        else:weekend+=amount
        monthly[d.strftime("%Y-%m")]+=amount;category[t.get("category") or "Uncategorized"]+=amount
        key=t.get("merchant") or "Unresolved merchant";merchant[key]+=amount
        if (t.get("category") or "").casefold() in FIXED_CATEGORIES:fixed+=amount
        else:variable+=amount
    total=weekday+weekend;top_merchant=max(merchant.items(),key=lambda x:x[1])
    income_dates=[t["transaction_date"] for t in transactions if t["transaction_type"]=="income"]
    near_income=Decimal(0)
    if income_dates:
        for t in expenses:
            if any(0<=(t["transaction_date"]-d).days<=3 for d in income_dates):near_income+=Decimal(t["amount"])
    features={"expense_total":total.quantize(CENT),"weekday_expenses":weekday.quantize(CENT),"weekend_expenses":weekend.quantize(CENT),"weekend_share_percentage":(weekend*100/total).quantize(CENT,rounding=ROUND_HALF_UP) if total else Decimal(0),"fixed_expenses":fixed.quantize(CENT),"variable_expenses":variable.quantize(CENT),"fixed_expense_share_percentage":(fixed*100/total).quantize(CENT,rounding=ROUND_HALF_UP) if total else Decimal(0),"top_merchant":top_merchant[0],"top_merchant_spend":top_merchant[1].quantize(CENT),"top_merchant_share_percentage":(top_merchant[1]*100/total).quantize(CENT,rounding=ROUND_HALF_UP) if total else Decimal(0),"spending_within_3_days_after_income":near_income.quantize(CENT),"monthly_expense_totals":{k:v.quantize(CENT) for k,v in sorted(monthly.items())},"months_observed":len(monthly)}
    return {"status":"evaluated" if len(monthly)>=3 else "limited_history","transaction_count":len(transactions),"features":features,"interpretation":"Descriptive transaction-history patterns; not a psychological or predictive assessment."}
