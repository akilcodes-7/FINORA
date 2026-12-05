import pytest
from datetime import date
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.core.init_db import init_database
from app.models import User, Account, Transaction, Goal, Budget

@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    
    def override_get_db():
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()
            
    app.dependency_overrides[get_db] = override_get_db
    
    # Initialize baseline seed data in test database
    db = Session(engine)
    init_database(db=db)
    db.close()
    
    c = TestClient(app)
    from app.core.security import create_access_token
    token = create_access_token({"sub": "1", "email": "user@finora.internal"})
    c.headers.update({"Authorization": f"Bearer {token}"})
    yield c
    app.dependency_overrides.clear()

def test_api_compatibility_routes_for_frontend(client):
    # 1. /api/health
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"
    
    # 2. /api/accounts
    res = client.get("/api/accounts")
    assert res.status_code == 200
    accounts = res.json()
    assert len(accounts) >= 4
    assert any(a["id"] == "acc_chk_01" for a in accounts)
    assert isinstance(accounts[0]["balance"], (int, float))
    
    # 3. /api/transactions
    res = client.get("/api/transactions")
    assert res.status_code == 200
    txs = res.json()
    assert len(txs) > 0
    assert isinstance(txs[0]["amount"], (int, float))
    
    # 4. /api/transactions (POST)
    new_tx = {
        "date": "2026-11-21",
        "description": "Starbucks Reserve Roastery",
        "amount": -8.75,
        "category": "Food & Dining",
        "merchant": "Starbucks",
        "account_id": "acc_chk_01",
        "account_name": "Operating Treasury",
    }
    post_res = client.post("/api/transactions", json=new_tx)
    assert post_res.status_code == 200
    created = post_res.json()
    assert created["merchant"] == "Starbucks"
    assert created["amount"] == -8.75
    
    # 5. /api/categories
    cat_res = client.get("/api/categories")
    assert cat_res.status_code == 200
    assert len(cat_res.json()) > 0
    
    # 6. /api/goals (GET and POST)
    goals_res = client.get("/api/goals")
    assert goals_res.status_code == 200
    assert len(goals_res.json()) >= 4
    
    post_goal = client.post("/api/goals", json={
        "title": "Kyoto Trip",
        "category": "lifestyle",
        "target_amount": 5000.0,
        "current_amount": 1000.0,
        "monthly_contribution": 300.0,
    })
    assert post_goal.status_code == 200
    assert post_goal.json()["title"] == "Kyoto Trip"
    
    # 7. /api/subscriptions
    sub_res = client.get("/api/subscriptions")
    assert sub_res.status_code == 200
    assert len(sub_res.json()) > 0
    
    # 8. /api/financial-health
    health_res = client.get("/api/financial-health")
    assert health_res.status_code == 200
    h_data = health_res.json()
    assert "score" in h_data
    assert "grade" in h_data
    assert "breakdowns" in h_data
    
    # 9. /api/cash-flow
    cf_res = client.get("/api/cash-flow")
    assert cf_res.status_code == 200
    cf_data = cf_res.json()
    assert "net_cash_flow_30d" in cf_data
    assert "safe_to_spend_today" in cf_data
    
    # 10. /api/simulate
    sim_res = client.post("/api/simulate", json={"projection_months": 24, "annual_return_rate": 7.0})
    assert sim_res.status_code == 200
    assert len(sim_res.json()["projections"]) == 24
    
    # 11. /api/chat
    chat_res = client.post("/api/chat", json={"message": "What is my safe to spend today?"})
    assert chat_res.status_code == 200
    c_data = chat_res.json()
    assert "safe-to-spend" in c_data["response"].lower()
    assert "grounded_metrics" in c_data

def test_api_v1_versioned_routes(client):
    # 1. Accounts V1
    accs = client.get("/api/v1/accounts").json()
    assert len(accs) >= 4
    
    # 2. Transactions V1
    txs = client.get("/api/v1/transactions").json()
    assert "items" in txs
    assert "total" in txs
    
    # 3. Budgets V1
    budgets = client.get("/api/v1/budgets").json()
    assert len(budgets) > 0
    
    # 4. Goals V1
    goals = client.get("/api/v1/goals").json()
    assert len(goals) > 0
    
    # 5. Analytics V1
    overview = client.get("/api/v1/analytics/overview").json()
    assert "total_income" in overview
    assert "total_expenses" in overview
    
    safe_spend = client.get("/api/v1/analytics/safe-to-spend").json()
    assert "safe_to_spend_daily" in safe_spend
    
    # 6. Insights & Intelligence V1
    insights = client.get("/api/v1/insights").json()
    assert isinstance(insights, list)
    
    behavior = client.get("/api/v1/intelligence/behavior").json()
    assert "features" in behavior
    assert "interpretation" in behavior
    
    data_quality = client.get("/api/v1/intelligence/data-quality").json()
    assert "coverage" in data_quality
    
    forecast = client.get("/api/v1/intelligence/forecast").json()
    assert "forecast" in forecast
