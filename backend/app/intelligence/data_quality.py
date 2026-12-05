"""Transparent completeness checks over imported transaction rows; no opaque score."""
from calendar import monthrange
from datetime import date
from typing import Any


def assess_transaction_quality(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"status":"insufficient_data","transaction_count":0,"coverage":None,"checks":[]}
    dates=[row["transaction_date"] for row in rows if isinstance(row.get("transaction_date"),date)]
    first=min(dates) if dates else None
    last=max(dates) if dates else None
    months=set((d.year,d.month) for d in dates)
    missing_months=[]
    if first and last:
        year,month=first.year,first.month
        while (year,month)<=(last.year,last.month):
            if (year,month) not in months:missing_months.append(f"{year:04d}-{month:02d}")
            month+=1
            if month==13:year+=1;month=1
    missing_dates=sum(1 for row in rows if row.get("transaction_date") is None)
    invalid_amounts=sum(1 for row in rows if row.get("amount") is None or row["amount"]<=0)
    missing_descriptions=sum(1 for row in rows if not str(row.get("description") or "").strip())
    missing_merchants=sum(1 for row in rows if not str(row.get("merchant") or "").strip())
    uncategorized=sum(1 for row in rows if str(row.get("category") or "").casefold() in {"uncategorized","unknown",""})
    return {"status":"evaluated" if len(months)>=3 else "limited_history","transaction_count":len(rows),"coverage":{"first_transaction_date":first,"last_transaction_date":last,"months_with_transactions":len(months),"missing_calendar_months":missing_months},"checks":[
        {"name":"missing_dates","count":missing_dates,"status":"pass" if not missing_dates else "warning"},
        {"name":"non_positive_or_missing_amounts","count":invalid_amounts,"status":"pass" if not invalid_amounts else "warning"},
        {"name":"missing_descriptions","count":missing_descriptions,"status":"pass" if not missing_descriptions else "warning"},
        {"name":"missing_merchant","count":missing_merchants,"status":"pass" if not missing_merchants else "warning"},
        {"name":"uncategorized","count":uncategorized,"status":"pass" if not uncategorized else "warning"},
        {"name":"missing_calendar_months","count":len(missing_months),"values":missing_months,"status":"pass" if not missing_months else "review"},
        {"name":"currency","status":"unknown","note":"Currency is not stored in the current transaction schema."},
        {"name":"duplicate_rows","status":"protected_by_unique_dedupe_key","note":"Exact dedupe-key conflicts are rejected during create/import; near-duplicate review is not comprehensive."}
    ],"limitations":["Transaction history may be partial; absence of rows is not proof of no activity.","Currency is not captured, so mixed-currency totals cannot be identified."]}
