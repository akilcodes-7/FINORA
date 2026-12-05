import pytest
from datetime import date
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import User, Account, Transaction
from app.services.aria_copilot import aria_service

@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = Session(engine)
    
    user = User(id=1, email="aria_test@finora.internal", hashed_password="fake", full_name="Aria User")
    acc = Account(id="acc_chk", user_id=1, name="Checking", type="checking", balance=Decimal("15000.00"))
    
    # Transactions
    t1 = Transaction(user_id=1, transaction_date=date.today(), description="Consulting Income", amount=Decimal("7000.00"), transaction_type="income", category="Income", dedupe_key="a1")
    t2 = Transaction(user_id=1, transaction_date=date.today(), description="Whole Foods Organic", merchant="Whole Foods", amount=Decimal("350.00"), transaction_type="expense", category="Groceries", dedupe_key="a2")
    t3 = Transaction(user_id=1, transaction_date=date.today(), description="Uber ride downtown", merchant="Uber", amount=Decimal("45.00"), transaction_type="expense", category="Transport", dedupe_key="a3")
    
    db.add_all([user, acc, t1, t2, t3])
    db.commit()
    
    yield db
    db.close()

def test_aria_safe_to_spend_response(db_session):
    answer = aria_service.answer_query("What is my safe to spend today?", db=db_session, user_id=1)
    
    assert "Safe-to-Spend" in answer["response"]
    assert "safe_to_spend_daily" in answer["grounded_metrics"]
    assert answer["grounded_metrics"]["safe_to_spend_daily"] > 0
    assert len(answer["suggested_followups"]) > 0
    assert answer["provider"].startswith("finora-")

def test_aria_financial_health_response(db_session):
    answer = aria_service.answer_query("How is my financial health score?", db=db_session, user_id=1)
    
    assert "Financial Health Score" in answer["response"]
    assert "health_score" in answer["grounded_metrics"]
    assert "grade" in answer["grounded_metrics"]
    assert answer["grounded_metrics"]["health_score"] >= 0

def test_aria_cash_flow_response(db_session):
    answer = aria_service.answer_query("What is my net cash flow and burn rate?", db=db_session, user_id=1)
    
    assert "income" in answer["response"].lower()
    assert "burn_rate_daily" in answer["grounded_metrics"]
    assert "net_cash_flow_30d" in answer["grounded_metrics"]

def test_aria_category_spending_intent(db_session):
    answer = aria_service.answer_query("how much did I spend on groceries?", db=db_session, user_id=1)
    
    assert "Groceries" in answer["response"]
    assert answer["grounded_metrics"]["category"] == "Groceries"
    assert answer["grounded_metrics"]["total_amount"] == 350.0

def test_aria_fallback_integrity(db_session):
    answer = aria_service.answer_query("tell me something random", db=db_session, user_id=1)
    
    assert "FINORA" in answer["response"]
    assert "grounded_metrics" in answer
    assert len(answer["suggested_followups"]) > 0
