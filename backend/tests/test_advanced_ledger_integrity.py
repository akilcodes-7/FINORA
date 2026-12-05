"""
Advanced Ledger Integrity Tests: Explicit Refund Linking, Partial Refund Validation,
Database Concurrency & Reconciliation Safety.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Account, Transaction, User
from app.services.pipeline import (
    ingest_transaction,
    reconcile_transaction_delete,
    reconcile_transaction_update,
)


@pytest.fixture
def adv_client_and_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    with Session(engine) as db:
        u1 = User(id=1, email="adv1@finora.test", hashed_password=get_password_hash("pass123456"), full_name="Adv User 1")
        u2 = User(id=2, email="adv2@finora.test", hashed_password=get_password_hash("pass123456"), full_name="Adv User 2")
        chk1 = Account(id="acc_adv_chk1", user_id=1, name="Checking 1", type="checking", balance=Decimal("10000.00"))
        sav1 = Account(id="acc_adv_sav1", user_id=1, name="Savings 1", type="savings", balance=Decimal("10000.00"))
        chk2 = Account(id="acc_adv_chk2", user_id=2, name="Checking 2", type="checking", balance=Decimal("5000.00"))
        db.add_all([u1, u2, chk1, sav1, chk2])
        db.commit()

    client = TestClient(app)
    yield client, engine
    app.dependency_overrides.clear()


def test_full_partial_multiple_excess_edit_delete_refunds(adv_client_and_db):
    """Covers full refund, partial refunds, multiple partial refunds, excess rejection, edit, and delete."""
    client, engine = adv_client_and_db
    h1 = {"Authorization": f"Bearer {create_access_token({'sub': '1'})}"}

    # Original purchase: 5000.00
    p_res = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Laptop Purchase",
        "merchant": "Apple",
        "amount": "5000.00",
        "transaction_type": "expense",
        "category": "Technology",
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert p_res.status_code == 201
    purchase_id = p_res.json()["id"]

    # Partial refund 1: 1000.00
    r1_res = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Partial Refund 1",
        "merchant": "Apple",
        "amount": "1000.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert r1_res.status_code == 201
    assert r1_res.json()["refund_of_transaction_id"] == purchase_id

    # Partial refund 2: 500.00 (remaining refundable = 3500.00)
    r2_res = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Partial Refund 2",
        "merchant": "Apple",
        "amount": "500.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert r2_res.status_code == 201
    r2_id = r2_res.json()["id"]

    # Duplicate refund submission -> 409, balance unchanged
    dup_r2 = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Partial Refund 2",
        "merchant": "Apple",
        "amount": "500.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert dup_r2.status_code == 409

    # Excess refund (3500.01 > 3500.00) -> 422 rejected, balance unchanged
    excess = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Excess Refund",
        "merchant": "Apple",
        "amount": "3500.01",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert excess.status_code == 422

    # Balance: 10000 - 5000 + 1000 + 500 = 6500.00
    with Session(engine) as db:
        assert db.get(Account, "acc_adv_chk1").balance == Decimal("6500.00")

    # Edit r2 from 500.00 -> 2000.00 (1000 + 2000 = 3000 <= 5000, valid)
    edit_r2 = client.put(f"/api/v1/transactions/{r2_id}", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Partial Refund 2 Edited",
        "merchant": "Apple",
        "amount": "2000.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert edit_r2.status_code == 200
    assert edit_r2.json()["refund_of_transaction_id"] == purchase_id
    with Session(engine) as db:
        assert db.get(Account, "acc_adv_chk1").balance == Decimal("8000.00")

    # Edit r2 to exceed remaining (4001 + 1000 > 5000) -> 422, rollback keeps 8000.00
    bad_edit = client.put(f"/api/v1/transactions/{r2_id}", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Partial Refund 2 Over",
        "merchant": "Apple",
        "amount": "4001.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert bad_edit.status_code == 422
    with Session(engine) as db:
        assert db.get(Account, "acc_adv_chk1").balance == Decimal("8000.00")

    # Delete r2 -> restores remaining refundable to 4000.00 and balance to 6000.00
    del_r2 = client.delete(f"/api/v1/transactions/{r2_id}", headers=h1)
    assert del_r2.status_code == 204
    with Session(engine) as db:
        assert db.get(Account, "acc_adv_chk1").balance == Decimal("6000.00")

    # Full remaining refund of 4000.00 now succeeds!
    r_full = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Apple Remaining Full Refund",
        "merchant": "Apple",
        "amount": "4000.00",
        "transaction_type": "income",
        "category": "Technology",
        "is_refund": True,
        "refund_of_transaction_id": purchase_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert r_full.status_code == 201
    with Session(engine) as db:
        assert db.get(Account, "acc_adv_chk1").balance == Decimal("10000.00")


def test_unlinked_cross_user_and_ineligible_refunds(adv_client_and_db):
    """Covers unlinked refunds, cross-user refund rejection, self-refund, refund-of-refund, and transfer refund."""
    client, engine = adv_client_and_db
    h1 = {"Authorization": f"Bearer {create_access_token({'sub': '1'})}"}
    h2 = {"Authorization": f"Bearer {create_access_token({'sub': '2'})}"}

    # Unlinked refund remains valid and identifiable (refund_of_transaction_id is None)
    unlinked = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Unlinked Store Refund",
        "merchant": "Store",
        "amount": "50.00",
        "transaction_type": "income",
        "category": "Shopping",
        "is_refund": True,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert unlinked.status_code == 201
    assert unlinked.json()["refund_of_transaction_id"] is None
    unlinked_id = unlinked.json()["id"]

    # User 2 purchase
    u2_p = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "User 2 Purchase",
        "merchant": "Shop",
        "amount": "200.00",
        "transaction_type": "expense",
        "category": "Shopping",
        "account_id": "acc_adv_chk2",
    }, headers=h2).json()["id"]

    # Cross-user refund link rejected (403)
    cross_ref = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Cross User Refund",
        "merchant": "Shop",
        "amount": "50.00",
        "transaction_type": "income",
        "category": "Shopping",
        "is_refund": True,
        "refund_of_transaction_id": u2_p,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert cross_ref.status_code == 403

    # Refund of another refund rejected (422)
    ref_of_ref = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Refund of Refund",
        "merchant": "Store",
        "amount": "10.00",
        "transaction_type": "income",
        "category": "Shopping",
        "is_refund": True,
        "refund_of_transaction_id": unlinked_id,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert ref_of_ref.status_code == 422

    # Self-refund rejected on update
    with Session(engine) as db:
        tx = db.get(Transaction, unlinked_id)
        with pytest.raises(ValueError, match="cannot refund itself"):
            reconcile_transaction_update(db, tx, {"refund_of_transaction_id": unlinked_id}, user_id=1)

    # Refund of an internal transfer rejected (422)
    xfer = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Transfer to Savings",
        "merchant": "Internal",
        "amount": "100.00",
        "transaction_type": "expense",
        "category": "Transfer",
        "is_transfer": True,
        "account_id": "acc_adv_chk1",
        "transfer_account_id": "acc_adv_sav1",
    }, headers=h1).json()["id"]

    ref_xfer = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Refund Transfer",
        "merchant": "Internal",
        "amount": "50.00",
        "transaction_type": "income",
        "category": "Transfer",
        "is_refund": True,
        "refund_of_transaction_id": xfer,
        "account_id": "acc_adv_chk1",
    }, headers=h1)
    assert ref_xfer.status_code == 422


def test_concurrent_account_updates_transfers_and_refunds():
    """Verify multi-threaded concurrent operations on file-backed SQLite preserve ledger invariants."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "concurrent_ledger.db"
        engine = create_engine(
            f"sqlite:///{db_path.as_posix()}",
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

        try:
            with SessionLocal() as db:
                db.add(User(id=1, email="conc@finora.test", hashed_password="pw", full_name="Conc"))
                db.add(Account(id="c_chk", user_id=1, name="Chk", type="checking", balance=Decimal("1000.00")))
                db.add(Account(id="c_sav", user_id=1, name="Sav", type="savings", balance=Decimal("1000.00")))
                db.commit()
                p = ingest_transaction(db, {
                    "transaction_date": date.today(),
                    "description": "Concurrent Purchase Target",
                    "amount": Decimal("100.00"),
                    "transaction_type": "expense",
                    "category": "Shopping",
                    "account_id": "c_chk",
                }, user_id=1)
                purchase_id = p.id

            def do_transfer(idx: int) -> bool:
                try:
                    with SessionLocal() as db:
                        ingest_transaction(db, {
                            "transaction_date": date.today(),
                            "description": f"Concurrent Transfer {idx}",
                            "amount": Decimal("10.00"),
                            "transaction_type": "expense",
                            "category": "Transfer",
                            "is_transfer": True,
                            "account_id": "c_chk" if idx % 2 == 0 else "c_sav",
                            "transfer_account_id": "c_sav" if idx % 2 == 0 else "c_chk",
                        }, user_id=1)
                    return True
                except Exception:
                    return False

            def do_refund(idx: int) -> bool:
                try:
                    with SessionLocal() as db:
                        ingest_transaction(db, {
                            "transaction_date": date.today(),
                            "description": f"Concurrent Refund {idx}",
                            "amount": Decimal("40.00"),
                            "transaction_type": "income",
                            "category": "Shopping",
                            "is_refund": True,
                            "refund_of_transaction_id": purchase_id,
                            "account_id": "c_chk",
                        }, user_id=1)
                    return True
                except Exception:
                    return False

            with ThreadPoolExecutor(max_workers=6) as pool:
                xfer_results = list(pool.map(do_transfer, range(6)))
                refund_results = list(pool.map(do_refund, range(5)))

            with SessionLocal() as db:
                chk_bal = db.get(Account, "c_chk").balance
                sav_bal = db.get(Account, "c_sav").balance
                linked_refunds = db.scalars(
                    select(Transaction).where(Transaction.refund_of_transaction_id == purchase_id)
                ).all()
                total_refunded = sum((r.amount for r in linked_refunds), Decimal("0.00"))

                assert total_refunded <= Decimal("100.00")
                assert chk_bal + sav_bal == Decimal("1900.00") + total_refunded
                assert any(xfer_results)
                assert any(refund_results)
        finally:
            engine.dispose()
