from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib

SEVERITY={"info":25,"warning":60,"high":90,"critical":100}
CONFIDENCE={"low":30,"medium":65,"high":90}

def insight_id(kind: str, entity: str, period: str, rule_version: str="v1") -> str:
    return hashlib.sha256(f"{kind}|{entity.casefold()}|{period}|{rule_version}".encode()).hexdigest()[:24]

def rank_insights(insights: list[dict], *, today: date|None=None) -> list[dict]:
    """Dedupe and rank with documented heuristic weights; score is not probability."""
    today=today or date.today();unique={}
    for item in insights:
        item=dict(item);kind=item["type"];entity=item.get("related_category") or item.get("merchant") or "general";period=item.get("period","unspecified")
        item["id"]=item.get("id") or insight_id(kind,entity,period,item.get("rule_version","v1"))
        date_value=item.get("date",today)
        if isinstance(date_value,datetime):date_value=date_value.date()
        age=max(0,(today-date_value).days);recent= max(0,100-min(age,100))
        impact=Decimal(str(item.get("impact_amount",0)))
        impact_score=20 if impact<100 else 40 if impact<500 else 60 if impact<2000 else 80
        severity=SEVERITY.get(item.get("severity","info"),25);confidence=CONFIDENCE.get(item.get("confidence","low"),30);action=100 if item.get("recommendation") or item.get("action") else 0
        item["rank_score"]=round(impact_score*.30+severity*.25+confidence*.20+recent*.15+action*.10,2)
        item["rank_method"]="heuristic_v1_not_probability"
        item["created_at"]=item.get("created_at") or datetime.now(timezone.utc).isoformat()
        prior=unique.get(item["id"])
        if prior is None or item["rank_score"]>prior["rank_score"]:unique[item["id"]]=item
    return sorted(unique.values(),key=lambda x:(-x["rank_score"],x["id"]))
