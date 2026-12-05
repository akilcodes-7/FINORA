from datetime import date, timedelta
from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.intelligence.anomalies import detect_category_spike, detect_large_transaction, detect_possible_duplicate
from app.intelligence.forecasting import backtest_monthly_median, forecast_month_end
from app.intelligence.merchants import normalize_merchant, resolve_merchant
from app.intelligence.recurring import detect_recurring
from app.intelligence.behavior import analyze_behavior
from app.intelligence.budgeting import recommend_budget
from app.intelligence.health import health_components
from app.intelligence.query import parse_financial_query
from app.intelligence.savings import reduction_scenarios
from app.intelligence.insights import rank_insights
from app.intelligence.aria_fallback import format_fallback
from app.intelligence.data_quality import assess_transaction_quality
from app.ai.orchestrator import FinancialToolRegistry, ToolDefinition
from app.ai.contracts import ToolArguments

def test_merchant_resolution_normalizes_rail_and_abstains_on_ambiguity():
    assert normalize_merchant("UPI/DR/SWIGGY/123456/pay")=="swiggy"
    exact=resolve_merchant("UPI/DR/SWIGGY/123456",{"Swiggy":"Swiggy"})
    assert exact.canonical=="Swiggy" and exact.method=="user_alias"
    uncertain=resolve_merchant("amazom marktplce",{"Amazon Marketplace":"Amazon","Amazon Music":"Amazon Music"})
    assert uncertain.canonical is None

def test_personalized_mad_anomaly_requires_history_and_reports_evidence():
    assert detect_large_transaction(Decimal("500"),[Decimal("50")]*5)["status"]=="insufficient_history"
    result=detect_large_transaction(Decimal("500"),[Decimal("50")]*9)
    assert result["flagged"] is True and result["baseline_median"]==Decimal("50")
    assert result["method"]=="category_median_mad" and result["confidence"]=="medium"
    assert detect_category_spike(Decimal("100"),Decimal("0"))["status"]=="zero_baseline"

def test_duplicate_candidate_requires_matching_merchant_amount_and_close_date():
    candidate={"date":date(2026,1,2),"amount":Decimal("10"),"merchant":"SHOP"}
    history=[{"date":date(2026,1,1),"amount":Decimal("10"),"merchant":"UPI/SHOP/983849"}]
    assert detect_possible_duplicate(candidate,history)["possible_duplicate"] is True

def test_forecast_discloses_insufficient_history_and_backtest_metrics():
    light=forecast_month_end(Decimal("3000"),elapsed_days=10,days_in_month=30,previous_month_totals=[])
    assert light["forecast_amount"]==Decimal("9000.00") and light["uncertainty"]=="high"
    assert light["confidence_interval"] is None
    result=forecast_month_end(Decimal("3000"),elapsed_days=10,days_in_month=30,previous_month_totals=[Decimal("8000"),Decimal("9000"),Decimal("10000")])
    assert result["forecast_amount"]==Decimal("9000.00")
    assert result["observed_reference_range"]["kind"]=="historical_min_max_not_confidence_interval"
    backtest=backtest_monthly_median([Decimal("100"),Decimal("110"),Decimal("90"),Decimal("120")])
    assert backtest["forecast_count"]==1 and backtest["mae"]==Decimal("20")

def test_recurring_candidate_detects_price_change_without_calling_it_subscription():
    tx=[]
    for d,amount in ((1,"99.00"),(31,"99.00"),(61,"99.00"),(91,"119.00")):
        tx.append({"date":date(2026,1,1)+timedelta(days=d-1),"amount":Decimal(amount),"merchant":"StreamCo","category":"Software"})
    detected=detect_recurring(tx)
    assert len(detected)==1
    assert detected[0]["frequency"]=="monthly"
    assert detected[0]["price_change_percentage"]>0
    assert "confirmation" in detected[0]["classification_note"]
    variable=[{**x,"merchant":"Grocery shop","category":"Groceries","amount":Decimal(i*100)} for i,x in enumerate(tx,1)]
    assert detect_recurring(variable)==[]

def test_budget_savings_health_and_behavior_are_explicitly_limited():
    advice=recommend_budget("Dining",[Decimal("100"),Decimal("120"),Decimal("80")],Decimal("60"),elapsed_days=10,days_in_month=30)
    assert advice["suggested_limit"]==Decimal("100.00") and advice["overrun_probability"] is None
    assert recommend_budget("Dining",[],Decimal(0),elapsed_days=1,days_in_month=30)["status"]=="insufficient_history"
    scenario=reduction_scenarios({"Dining":Decimal("1000")},(Decimal("10"),))[0]
    assert scenario["scenario_annual_savings"]==Decimal("1200.00") and scenario["is_guaranteed"] is False
    health=health_components(monthly_income=Decimal("1000"),monthly_expenses=Decimal("800"),monthly_savings_history=[Decimal(200),Decimal(0),Decimal(100)],observed_months=3)
    assert health["score"] is None and health["components"]["liquid_runway_months"]["status"]=="verified_balance_unavailable"
    d=date(2026,11,22)
    tx=[{"transaction_date":date(2026,11,21),"amount":Decimal("20"),"transaction_type":"expense","category":"Dining","merchant":"Cafe"}]
    profile=analyze_behavior(tx)
    assert profile["status"]=="limited_history" and "psychological" in profile["interpretation"]

def test_query_parser_builds_only_validated_plans():
    today=date(2026,11,22)
    amount=parse_financial_query("show transactions above ₹5,000",today=today)
    assert amount.intent=="transactions_over_amount" and amount.minimum_amount==Decimal("5000")
    period=parse_financial_query("compare this month with last month",today=today)
    assert period.intent=="compare_periods" and period.current_start==date(2026,11,1) and period.previous_start==date(2026,10,1)
    assert parse_financial_query("how much did I spend on groceries?",today=today).category=="Groceries"

def test_insights_are_deduplicated_and_rank_score_is_not_probability():
    entries=[{"type":"budget_overrun","related_category":"Dining","period":"2026-11","severity":"warning","confidence":"high","impact_amount":"900","recommendation":"Review pace"},{"type":"budget_overrun","related_category":"Dining","period":"2026-11","severity":"info","confidence":"low","impact_amount":"0"}]
    result=rank_insights(entries,today=date(2026,11,22))
    assert len(result)==1 and result[0]["rank_score"]>0
    assert result[0]["rank_method"]=="heuristic_v1_not_probability"

def test_deterministic_aria_answer_is_grounded_and_discloses_fallback():
    answer=format_fallback("spending_summary",{"total_expenses":Decimal("125.50"),"period":"2026-11"})
    assert answer["response"]=="Expenses for 2026-11: 125.50."
    assert answer["provider"]=="deterministic_fallback" and answer["input_tokens"]==0

def test_data_quality_reports_gaps_and_unknown_currency_without_score():
    rows=[{"transaction_date":date(2026,1,1),"amount":Decimal("10"),"description":"Market","merchant":"","category":"Uncategorized"},{"transaction_date":date(2026,3,1),"amount":Decimal("0"),"description":"","merchant":"Shop","category":"Food"}]
    result=assess_transaction_quality(rows)
    assert result["status"]=="limited_history"
    assert result["coverage"]["missing_calendar_months"]==["2026-02"]
    assert next(c for c in result["checks"] if c["name"]=="currency")["status"]=="unknown"
    assert "score" not in result

class CategoryArgs(ToolArguments):
    category: str

def test_aria_tool_registry_requires_scope_and_allowlists_calls():
    called=[];registry=FinancialToolRegistry()
    registry.register(ToolDefinition("category_spend","Get category totals",CategoryArgs,lambda principal,args:(called.append(principal) or {"category":args.category,"total":"120.00"})))
    result=registry.execute("category_spend",{"category":"Dining"},principal_id="user-7")
    assert called==["user-7"]
    assert result=={"category":"Dining","total":"120.00"}
    assert registry.schemas()[0]["name"]=="category_spend"
    with pytest.raises(PermissionError):registry.execute("category_spend",{"category":"Dining"},principal_id="")
    with pytest.raises(PermissionError):registry.execute("raw_sql",{},principal_id="user-7")
    with pytest.raises(ValidationError):registry.execute("category_spend",{"category":"Dining","sql":"DROP TABLE"},principal_id="user-7")
