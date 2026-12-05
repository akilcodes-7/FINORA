from datetime import date
from decimal import Decimal
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import Transaction, User

CSV_PATH = Path(__file__).resolve().parent / "test_data" / "FINORA_Chennai_Bank_Statement_250.csv"


@pytest.fixture
def client_and_engine():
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

    with Session(engine) as db:
        db.add_all(
            [
                User(
                    id=1,
                    email="chennai_user1@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="Karthik Subramanian",
                    is_active=True,
                ),
                User(
                    id=2,
                    email="chennai_user2@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="Meera Krishnan",
                    is_active=True,
                ),
            ]
        )
        db.commit()

    yield client, engine
    app.dependency_overrides.clear()


def test_chennai_250_statement_accuracy_and_isolation(client_and_engine):
    client, engine = client_and_engine
    token_1 = client.post(
        "/api/v1/auth/login",
        json={"email": "chennai_user1@finora.test", "password": "password123"},
    ).json()["access_token"]
    token_2 = client.post(
        "/api/v1/auth/login",
        json={"email": "chennai_user2@finora.test", "password": "password123"},
    ).json()["access_token"]
    headers_1 = {"Authorization": f"Bearer {token_1}"}
    headers_2 = {"Authorization": f"Bearer {token_2}"}

    csv_bytes = CSV_PATH.read_bytes()

    res = client.post(
        "/api/v1/transactions/import",
        headers=headers_1,
        files={"file": ("FINORA_Chennai_Bank_Statement_250.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 200, res.text
    summary = res.json()

    # Exact 250-row reconciliation
    assert summary["total_rows"] == 250
    assert summary["imported"] == 250
    assert summary["duplicates"] == 0
    assert summary["failed"] == 0
    assert summary["type_counts"] == {"INCOME": 19, "EXPENSE": 201, "TRANSFER": 22, "REFUND": 8, "NEEDS_REVIEW": 0}
    assert summary["currencies"] == {"INR": 250}
    assert summary["linked_refunds"] == 8
    assert summary["unlinked_refunds"] == 0

    # Verify DB invariants
    with Session(engine) as db:
        txs = db.scalars(select(Transaction).where(Transaction.user_id == 1)).all()
        assert len(txs) == 250
        assert all(t.currency == "INR" for t in txs)
        assert all(t.amount > 0 for t in txs)
        assert all(t.reference_id for t in txs)
        assert all(t.payment_method for t in txs)

    # Full-year analytics verification
    ov = client.get(
        "/api/v1/analytics/overview?start_date=2026-01-01&end_date=2026-12-31",
        headers=headers_1,
    )
    assert ov.status_code == 200, ov.text
    ov_data = ov.json()
    assert Decimal(str(ov_data["total_income"])) == Decimal("861287.25")
    # 435945.22 gross expenses - 12896.49 refunds = 423048.73 net expenses
    assert Decimal(str(ov_data["total_expenses"])) == Decimal("423048.73")
    assert Decimal(str(ov_data["net_savings"])) == Decimal("438238.52")
    assert ov_data["transaction_count"] == 228  # 250 - 22 transfers
    assert ov_data["total_ledger_entries"] == 250
    assert ov_data["balance"] is None  # no opening balance in CSV
    assert ov_data["currency"] == "INR"
    assert ov_data["mixed_currency"] is False

    # Safe-to-Spend must not fabricate balance or ignore expenses
    sts = client.get("/api/v1/analytics/safe-to-spend", headers=headers_1)
    assert sts.status_code == 200, sts.text
    sts_data = sts.json()
    assert sts_data["currency"] == "INR"
    assert sts_data["account_balance_known"] is False
    assert sts_data["liquid_cash_available"] is None
    assert sts_data["spent_this_month"] > 0
    assert sts_data["safe_to_spend_daily"] < 20000  # not bogus 40,564.57

    # Re-importing the exact same CSV deduplicates all 250 rows
    re_res = client.post(
        "/api/v1/transactions/import",
        headers=headers_1,
        files={"file": ("FINORA_Chennai_Bank_Statement_250.csv", csv_bytes, "text/csv")},
    )
    assert re_res.status_code == 200
    re_sum = re_res.json()
    assert re_sum["imported"] == 0
    assert re_sum["duplicates"] == 250
    assert re_sum["failed"] == 0

    # Cross-user isolation: User 2 sees 0 transactions until they import
    ov_2 = client.get(
        "/api/v1/analytics/overview?start_date=2026-01-01&end_date=2026-12-31",
        headers=headers_2,
    ).json()
    assert ov_2["transaction_count"] == 0
    assert Decimal(str(ov_2["total_income"])) == Decimal("0.00")


def test_reject_unknown_transaction_type(client_and_engine):
    client, _ = client_and_engine
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "chennai_user1@finora.test", "password": "password123"},
    ).json()["access_token"]
    bad_csv = (
        "transaction_date,description,merchant_name,transaction_type,amount,currency\n"
        "2026-11-01,Mystery Entry,Unknown,BONUS_ADJUSTMENT,500.00,INR\n"
    ).encode("utf-8")
    res = client.post(
        "/api/v1/transactions/import",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("bad_type.csv", bad_csv, "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["imported"] == 0
    assert body["failed"] == 1
    assert "unsupported transaction_type" in body["errors"][0]["error"]
