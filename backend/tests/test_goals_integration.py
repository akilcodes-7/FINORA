from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import GoalContribution


@pytest.fixture
def goals_client_and_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, engine
    app.dependency_overrides.clear()


def _reg_and_login(client: TestClient, email: str, name: str):
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "GoalPass123!", "full_name": name},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            headers={"X-Session-Mode": "cookie"},
            json={"email": email, "password": "GoalPass123!"},
        ).status_code
        == 200
    )


def test_goals_crud_contributions_completion_and_isolation(goals_client_and_db):
    client, engine = goals_client_and_db
    _reg_and_login(client, "alice.goal@finora.test", "Alice Goal")

    # 1. Empty goals for new user
    assert client.get("/api/v1/goals").json() == []

    # 2. Create goal
    g_res = client.post(
        "/api/v1/goals",
        json={
            "name": "Emergency Reserve",
            "title": "Emergency Reserve",
            "category": "emergency",
            "target_amount": "1000.00",
            "current_amount": "0.00",
            "target_date": "2027-12-31",
            "monthly_contribution": "200.00",
            "priority": "high",
            "status": "active",
        },
    )
    assert g_res.status_code == 201
    gid = g_res.json()["id"]

    # 3. Edit goal
    upd = client.put(
        f"/api/v1/goals/{gid}",
        json={
            "name": "Emergency Reserve",
            "title": "Emergency Reserve",
            "category": "emergency",
            "target_amount": "1200.00",
            "current_amount": "0.00",
            "target_date": "2027-12-31",
            "monthly_contribution": "300.00",
            "priority": "high",
            "status": "active",
        },
    )
    assert upd.status_code == 200
    assert Decimal(str(upd.json()["target_amount"])) == Decimal("1200.00")

    # 4. Invalid contribution (<= 0) rejected with 422
    bad_c = client.post(
        f"/api/v1/goals/{gid}/contributions",
        json={"amount": "0.00"},
    )
    assert bad_c.status_code == 422

    # 5. Multiple contributions up to completion
    c1 = client.post(
        f"/api/v1/goals/{gid}/contributions",
        json={"amount": "450.25", "notes": "First transfer"},
    )
    assert c1.status_code == 200
    assert Decimal(str(c1.json()["current_amount"])) == Decimal("450.25")
    assert Decimal(str(c1.json()["remaining_amount"])) == Decimal("749.75")

    c2 = client.post(
        f"/api/v1/goals/{gid}/contributions",
        json={"amount": "749.75", "notes": "Final transfer"},
    )
    assert c2.status_code == 200
    assert Decimal(str(c2.json()["current_amount"])) == Decimal("1200.00")
    assert Decimal(str(c2.json()["remaining_amount"])) == Decimal("0.00")
    assert Decimal(str(c2.json()["progress_percentage"])) == Decimal("100.00")

    with Session(engine) as db:
        contribs = db.scalars(
            select(GoalContribution).where(GoalContribution.goal_id == gid)
        ).all()
        assert len(contribs) == 2

    # 6. Cross-user isolation
    client.post("/api/v1/auth/logout")
    _reg_and_login(client, "bob.goal@finora.test", "Bob Goal")
    assert client.get("/api/v1/goals").json() == []
    assert (
        client.post(
            f"/api/v1/goals/{gid}/contributions",
            json={"amount": "10.00"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/goals/{gid}").status_code == 403
