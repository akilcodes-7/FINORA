import pytest
from datetime import date
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import User, Account, Transaction, Goal, Budget
from app.services.financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_safe_to_spend,
    calculate_deterministic_health_score,
    run_deterministic_savings_simulation,
)

@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = Session(engine)
    
    user = User(id=1, email="fin@finora.test", hashed_password="fake", full_name="Fin User")
    
    # Accounts: Checking $10k, Savings $30k, Credit Debt $2k
    acc1 = Account(id="acc_chk", user_id=1, name="Checking", type="checking", balance=Decimal("10000.00"))
    acc2 = Account(id="acc_sav", user_id=1, name="Vault Savings", type="high_yield_savings", balance=Decimal("30000.00"))
    acc3 = Account(id="acc_crd", user_id=1, name="Credit Card", type="credit", balance=Decimal("-2000.00"))
    
    # Active Goal: $500/mo
    goal = Goal(user_id=1, name="Emergency Reserve", category="emergency", target_amount=Decimal("40000.00"), current_amount=Decimal("30000.00"), monthly_contribution=Decimal("500.00"), status="active")
    
    # Transactions: Income $6,000, Expenses $3,000
    t1 = Transaction(user_id=1, transaction_date=date.today(), description="Salary", amount=Decimal("6000.00"), transaction_type="income", category="Income", dedupe_key="k1")
    t2 = Transaction(user_id=1, transaction_date=date.today(), description="Rent", amount=Decimal("2000.00"), transaction_type="expense", category="Housing", dedupe_key="k2")
    t3 = Transaction(user_id=1, transaction_date=date.today(), description="Food", amount=Decimal("1000.00"), transaction_type="expense", category="Food & Dining", dedupe_key="k3")
    
    db.add_all([user, acc1, acc2, acc3, goal, t1, t2, t3])
    db.commit()
    
    yield db
    db.close()

def test_deterministic_safe_to_spend(db_session):
    result = calculate_deterministic_safe_to_spend(db_session, user_id=1)
    
    assert "safe_to_spend_daily" in result
    assert "safe_to_spend_monthly" in result
    assert result["safe_to_spend_daily"] >= 0.0
    assert result["days_remaining_in_month"] >= 1
    assert result["liquid_cash_available"] == 40000.0  # 10k checking + 30k savings

def test_deterministic_health_score(db_session):
    health = calculate_deterministic_health_score(db_session, user_id=1)
    
    assert 0 <= health["score"] <= 100
    assert health["grade"] in {"A+", "A", "B", "C", "D"}
    assert len(health["breakdowns"]) == 4
    for b in health["breakdowns"]:
        assert 0 <= b["score"] <= 100
        assert b["weight"] > 0
    assert len(health["strengths"]) > 0

def test_deterministic_cash_flow_summary(db_session):
    cf = calculate_cash_flow_summary(db_session, user_id=1)
    
    assert cf["total_income_30d"] == 6000.0
    assert cf["total_expenses_30d"] == 3000.0
    assert cf["net_cash_flow_30d"] == 3000.0
    assert cf["savings_rate_pct"] == 50.0
    assert cf["burn_rate_daily"] == 100.0  # 3000 / 30
    assert cf["runway_months"] > 10.0      # 40000 / 3000 = 13.3

def test_deterministic_savings_simulation():
    params = {
        "current_savings": 50000.0,
        "monthly_income": 9000.0,
        "monthly_expenses": 5000.0,
        "extra_monthly_savings": 1000.0,
        "annual_return_rate": 8.0,
        "inflation_rate": 2.5,
        "projection_months": 36,
        "expense_reduction_pct": 10.0
    }
    sim = run_deterministic_savings_simulation(params)
    
    assert len(sim["projections"]) == 36
    assert sim["projected_net_worth_diff"] > 0.0
    assert sim["months_to_financial_independence"] > 0
    assert sim["simulated_runway_months"] > sim["baseline_runway_months"]
    
    # Verify month 36 compounding
    p36 = sim["projections"][-1]
    assert p36["simulated_balance"] > p36["baseline_balance"]
    assert p36["simulated_invested_returns"] > 0
