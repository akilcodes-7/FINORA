from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import Transaction, User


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

    db = Session(engine)
    db.add_all(
        [
            User(
                id=1,
                email="aarav@finora.test",
                hashed_password=get_password_hash("password123"),
                full_name="Aarav Sharma",
                is_active=True,
            ),
            User(
                id=2,
                email="priya@finora.test",
                hashed_password=get_password_hash("password123"),
                full_name="Priya Nair",
                is_active=True,
            ),
        ]
    )
    db.commit()
    db.close()

    yield client, engine
    app.dependency_overrides.clear()


INDIAN_BANK_CSV = "\n".join(
    [
        "Date,Description,Debit,Credit",
        '01/11/2026,"NEFT/ACME TECH INDIA/SALARY NOV",,"INR 125,000.00"',
        '03/11/2026,"UPI/SWIGGY/9876543210",₹ 649.50,',
        '05/11/2026,"IMPS/RENT TRANSFER/LANDLORD","INR 28,000.00",',
        '06/11/2026,"UPI/BIGBASKET/GROCERIES","₹ 2,150.00",',
        '07/11/2026,"NEFT/TRANSFER TO SAVINGS","₹ 15,000.00",',
        '08/11/2026,"UPI/SWIGGY/REFUND ORDER 987654",,₹ 649.50',
        '03/11/2026,"UPI/SWIGGY/9876543210",₹ 649.50,',  # exact duplicate in file
        'bad-date,"INVALID DATE ROW",₹ 100.00,',          # invalid date row
    ]
)


def test_import_indian_bank_statement_csv(client_and_engine):
    client, engine = client_and_engine
    token_a = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@finora.test", "password": "password123"},
    ).json()["access_token"]
    token_b = client.post(
        "/api/v1/auth/login",
        json={"email": "priya@finora.test", "password": "password123"},
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    res = client.post(
        "/api/v1/transactions/import",
        headers=headers_a,
        files={"file": ("hdfc_nov_2026.csv", INDIAN_BANK_CSV.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    body = res.json()

    assert body["total_rows"] == 8
    assert body["imported"] == 6
    assert body["duplicates"] == 1
    assert body["failed"] == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["row"] == 9  # header=1, 8th data row=9
    assert body["batch_id"] is not None

    with Session(engine) as db:
        user_a_txs = db.execute(
            select(Transaction).where(Transaction.user_id == 1)
        ).scalars().all()
        assert len(user_a_txs) == 6

        by_desc = {tx.description: tx for tx in user_a_txs}
        assert by_desc["NEFT/ACME TECH INDIA/SALARY NOV"].transaction_type == "income"
        assert by_desc["NEFT/ACME TECH INDIA/SALARY NOV"].amount == Decimal("125000.00")
        assert by_desc["UPI/SWIGGY/9876543210"].transaction_type == "expense"
        assert by_desc["UPI/SWIGGY/9876543210"].amount == Decimal("649.50")
        assert by_desc["NEFT/TRANSFER TO SAVINGS"].is_transfer is True
        assert by_desc["UPI/SWIGGY/REFUND ORDER 987654"].is_refund is True

    # Re-importing the exact same file for the same user deduplicates all 6 previously imported rows
    res_reimport = client.post(
        "/api/v1/transactions/import",
        headers=headers_a,
        files={"file": ("hdfc_nov_2026.csv", INDIAN_BANK_CSV.encode("utf-8"), "text/csv")},
    )
    assert res_reimport.status_code == 200, res_reimport.text
    reimport_body = res_reimport.json()
    assert reimport_body["imported"] == 0
    assert reimport_body["duplicates"] == 7
    assert reimport_body["failed"] == 1

    # Different user importing the same CSV is isolated and succeeds independently
    res_b = client.post(
        "/api/v1/transactions/import",
        headers=headers_b,
        files={"file": ("hdfc_nov_2026.csv", INDIAN_BANK_CSV.encode("utf-8"), "text/csv")},
    )
    assert res_b.status_code == 200, res_b.text
    assert res_b.json()["imported"] == 6
