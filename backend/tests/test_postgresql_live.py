"""
Live PostgreSQL Integration & Concurrency Verification Tests.

Executed only when DATABASE_URL points to a live PostgreSQL database
(verified: current_database() == 'finora_postgres_test', current_user == 'finora_test').
Never prints credentials.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import os
import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models import Account, ShadowPredictionLog, Transaction, User
from app.services.pipeline import (
    ingest_transaction,
    reconcile_transaction_delete,
    reconcile_transaction_update,
    _lock_accounts_deterministically,
)

PG_URL = os.environ.get("DATABASE_URL", "")
IS_POSTGRES = PG_URL.startswith("postgresql")

pytestmark = pytest.mark.skipif(
    not IS_POSTGRES,
    reason="PostgreSQL live tests require DATABASE_URL=postgresql+psycopg://...",
)


@pytest.fixture
def pg_session_factory():
    engine = create_engine(PG_URL, pool_size=10, max_overflow=20, pool_pre_ping=True)
    with engine.connect() as conn:
        db_name, db_user = conn.execute(text("SELECT current_database(), current_user")).fetchone()
        assert db_name == "finora_postgres_test"
        assert db_user == "finora_test"

    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    # Clean test rows in reverse FK order before/after each test
    def _cleanup():
        with SessionLocal() as db:
            db.execute(delete(ShadowPredictionLog))
            db.execute(delete(Transaction))
            db.execute(delete(Account))
            db.execute(delete(User))
            db.commit()

    _cleanup()
    with SessionLocal() as db:
        db.add(User(id=1, email="pg1@finora.test", hashed_password="pw", full_name="PG User 1"))
        db.add(User(id=2, email="pg2@finora.test", hashed_password="pw", full_name="PG User 2"))
        db.add(Account(id="pg_acc_a", user_id=1, name="PG Checking A", type="checking", balance=Decimal("20000.00")))
        db.add(Account(id="pg_acc_b", user_id=1, name="PG Savings B", type="savings", balance=Decimal("20000.00")))
        db.add(Account(id="pg_acc_u2", user_id=2, name="PG User 2 Checking", type="checking", balance=Decimal("5000.00")))
        db.commit()

    try:
        yield SessionLocal, engine
    finally:
        _cleanup()
        engine.dispose()


def test_pg_select_for_update_lock_acquired(pg_session_factory):
    """Verify SELECT ... FOR UPDATE genuinely acquires a PostgreSQL row lock."""
    SessionLocal, _ = pg_session_factory
    with SessionLocal() as db1:
        locked = _lock_accounts_deterministically(db1, ["pg_acc_a"])
        assert "pg_acc_a" in locked

        with SessionLocal() as db2:
            with pytest.raises(OperationalError):
                db2.execute(
                    select(Account).where(Account.id == "pg_acc_a").with_for_update(nowait=True)
                ).all()
            db2.rollback()
        db1.rollback()


def test_pg_concurrent_partial_refunds(pg_session_factory):
    """A. Concurrent partial refunds against ₹10,000 purchase must never exceed ₹10,000."""
    SessionLocal, _ = pg_session_factory

    with SessionLocal() as db:
        purchase = ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "PG Original Purchase 10k",
            "amount": Decimal("10000.00"),
            "transaction_type": "expense",
            "category": "Shopping",
            "account_id": "pg_acc_a",
        }, user_id=1)
        purchase_id = purchase.id
        # pg_acc_a is now 10000.00

    def try_refund(idx: int) -> bool:
        try:
            with SessionLocal() as db:
                ingest_transaction(db, {
                    "transaction_date": date.today(),
                    "description": f"PG Concurrent Refund #{idx}",
                    "amount": Decimal("3000.00"),
                    "transaction_type": "income",
                    "category": "Shopping",
                    "is_refund": True,
                    "refund_of_transaction_id": purchase_id,
                    "account_id": "pg_acc_a",
                }, user_id=1)
            return True
        except Exception:
            return False

    # 6 threads * 3000 = 18000 attempted against 10000 purchase -> at most 3 (9000) can succeed
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(try_refund, range(6)))

    accepted = sum(1 for r in results if r)
    assert accepted == 3, f"Expected exactly 3 accepted refunds of 3000 against 10000, got {accepted}"

    with SessionLocal() as db:
        linked = db.scalars(select(Transaction).where(Transaction.refund_of_transaction_id == purchase_id)).all()
        total_refunded = sum((r.amount for r in linked), Decimal("0.00"))
        assert total_refunded == Decimal("9000.00")
        assert db.get(Account, "pg_acc_a").balance == Decimal("19000.00")


def test_pg_concurrent_account_transactions_and_overlapping_transfers(pg_session_factory):
    """B & C. Concurrent income/expense transactions + overlapping bidirectional transfers."""
    SessionLocal, _ = pg_session_factory

    def run_tx(idx: int) -> bool:
        with SessionLocal() as db:
            is_inc = (idx % 2 == 0)
            ingest_transaction(db, {
                "transaction_date": date.today(),
                "description": f"PG Conc Tx {idx}",
                "amount": Decimal("100.00") if is_inc else Decimal("40.00"),
                "transaction_type": "income" if is_inc else "expense",
                "category": "Income" if is_inc else "Shopping",
                "account_id": "pg_acc_a",
            }, user_id=1)
        return True

    def run_xfer(idx: int) -> bool:
        with SessionLocal() as db:
            a_to_b = (idx % 2 == 0)
            ingest_transaction(db, {
                "transaction_date": date.today(),
                "description": f"PG Conc Xfer {idx}",
                "amount": Decimal("50.00"),
                "transaction_type": "expense",
                "category": "Transfer",
                "is_transfer": True,
                "account_id": "pg_acc_a" if a_to_b else "pg_acc_b",
                "transfer_account_id": "pg_acc_b" if a_to_b else "pg_acc_a",
            }, user_id=1)
        return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        tx_res = list(pool.map(run_tx, range(10)))      # +5*100 -5*40 = +300 on A
        xf_res = list(pool.map(run_xfer, range(8)))     # 4 A->B (-200 A, +200 B) and 4 B->A (+200 A, -200 B)

    assert all(tx_res) and all(xf_res)
    with SessionLocal() as db:
        bal_a = db.get(Account, "pg_acc_a").balance
        bal_b = db.get(Account, "pg_acc_b").balance
        assert bal_a == Decimal("20300.00")
        assert bal_b == Decimal("20000.00")


def test_pg_updates_deletes_on_delete_set_null_and_rollback(pg_session_factory):
    """D. Edits, deletes, cross-user refund rejection, rollback, and ON DELETE SET NULL."""
    SessionLocal, _ = pg_session_factory

    with SessionLocal() as db:
        p = ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "PG Editable Purchase",
            "amount": Decimal("500.00"),
            "transaction_type": "expense",
            "category": "Shopping",
            "account_id": "pg_acc_a",
        }, user_id=1)
        r = ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "PG Linked Refund",
            "amount": Decimal("200.00"),
            "transaction_type": "income",
            "category": "Shopping",
            "is_refund": True,
            "refund_of_transaction_id": p.id,
            "account_id": "pg_acc_a",
        }, user_id=1)
        # Balance: 20000 - 500 + 200 = 19700.00
        assert db.get(Account, "pg_acc_a").balance == Decimal("19700.00")

        # Cross-user refund rejected
        with pytest.raises(PermissionError):
            ingest_transaction(db, {
                "transaction_date": date.today(),
                "description": "PG Cross User Refund",
                "amount": Decimal("50.00"),
                "transaction_type": "income",
                "category": "Shopping",
                "is_refund": True,
                "refund_of_transaction_id": p.id,
                "account_id": "pg_acc_u2",
            }, user_id=2)

        # Failed update (cross-user account) rolls back completely
        with pytest.raises(PermissionError):
            reconcile_transaction_update(db, r, {"account_id": "pg_acc_u2"}, user_id=1)
        assert db.get(Account, "pg_acc_a").balance == Decimal("19700.00")
        assert db.get(Account, "pg_acc_u2").balance == Decimal("5000.00")

        # Valid edit of refund 200 -> 300
        reconcile_transaction_update(db, r, {"amount": Decimal("300.00")}, user_id=1)
        assert db.get(Account, "pg_acc_a").balance == Decimal("19800.00")

        # Deleting original purchase triggers ON DELETE SET NULL on refund and reverses -500 -> +500
        r_id = r.id
        reconcile_transaction_delete(db, p, user_id=1)
        assert db.get(Account, "pg_acc_a").balance == Decimal("20300.00")

        db.expire_all()
        surviving_refund = db.get(Transaction, r_id)
        assert surviving_refund is not None
        assert surviving_refund.refund_of_transaction_id is None
