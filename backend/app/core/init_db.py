from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .database import Base, engine, SessionLocal
from .security import get_password_hash
from ..models import User, Account, Goal, Budget, Transaction
from ..services.pipeline import compute_dedupe_key

try:
    from data.seed_data import SEED_ACCOUNTS, SEED_GOALS, SEED_TRANSACTIONS
except ImportError:
    from backend.data.seed_data import SEED_ACCOUNTS, SEED_GOALS, SEED_TRANSACTIONS

def migrate_missing_columns(db: Session) -> None:
    """Safely add any missing columns to existing SQLite tables."""
    # Table: goals
    goal_cols = {r[1] for r in db.execute(text("PRAGMA table_info(goals)")).fetchall()}
    if "user_id" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN user_id INTEGER REFERENCES users(id)"))
    if "title" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN title VARCHAR(200)"))
    if "category" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN category VARCHAR(100) DEFAULT 'emergency'"))
    if "monthly_contribution" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN monthly_contribution NUMERIC(14, 2) DEFAULT 0"))
    if "priority" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN priority VARCHAR(20) DEFAULT 'medium'"))
    if "status" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN status VARCHAR(20) DEFAULT 'active'"))

    # Table: budgets
    budget_cols = {r[1] for r in db.execute(text("PRAGMA table_info(budgets)")).fetchall()}
    if "user_id" not in budget_cols:
        db.execute(text("ALTER TABLE budgets ADD COLUMN user_id INTEGER REFERENCES users(id)"))
    if "currency" not in budget_cols:
        db.execute(text("ALTER TABLE budgets ADD COLUMN currency VARCHAR(10) DEFAULT 'USD'"))

    # Table: goals
    if "currency" not in goal_cols:
        db.execute(text("ALTER TABLE goals ADD COLUMN currency VARCHAR(10) DEFAULT 'USD'"))

    # Table: transactions
    tx_cols = {r[1] for r in db.execute(text("PRAGMA table_info(transactions)")).fetchall()}
    if "user_id" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN user_id INTEGER REFERENCES users(id)"))
    if "account_id" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN account_id VARCHAR(64)"))
    if "account_name" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN account_name VARCHAR(200)"))
    if "is_recurring" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN is_recurring BOOLEAN DEFAULT 0"))
    if "is_transfer" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN is_transfer BOOLEAN DEFAULT 0"))
    if "is_refund" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN is_refund BOOLEAN DEFAULT 0"))
    if "transfer_account_id" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN transfer_account_id VARCHAR(64)"))
    if "refund_of_transaction_id" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN refund_of_transaction_id INTEGER REFERENCES transactions(id)"))
    if "status" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN status VARCHAR(20) DEFAULT 'completed'"))
    if "confidence" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN confidence NUMERIC(5, 2)"))
    if "review_required" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN review_required BOOLEAN DEFAULT 0"))
    if "currency" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN currency VARCHAR(10) DEFAULT 'USD'"))
    if "reference_id" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN reference_id VARCHAR(128)"))
    if "classification_status" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN classification_status VARCHAR(20) DEFAULT 'EXPENSE'"))
    if "subcategory" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN subcategory VARCHAR(100)"))
    if "classification_source" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN classification_source VARCHAR(40)"))
    if "is_business" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN is_business BOOLEAN DEFAULT 0"))
    if "ai_suggestion_status" not in tx_cols:
        db.execute(text("ALTER TABLE transactions ADD COLUMN ai_suggestion_status VARCHAR(20)"))

    # Table: accounts
    acc_cols = {r[1] for r in db.execute(text("PRAGMA table_info(accounts)")).fetchall()}
    if "currency" not in acc_cols:
        db.execute(text("ALTER TABLE accounts ADD COLUMN currency VARCHAR(10) DEFAULT 'USD'"))

    # Table: import_batches
    batch_cols = {r[1] for r in db.execute(text("PRAGMA table_info(import_batches)")).fetchall()}
    if "user_id" not in batch_cols:
        db.execute(text("ALTER TABLE import_batches ADD COLUMN user_id INTEGER REFERENCES users(id)"))
    if "currency" not in batch_cols:
        db.execute(text("ALTER TABLE import_batches ADD COLUMN currency VARCHAR(10) DEFAULT 'USD'"))

    db.commit()

def init_database(db: Session | None = None) -> None:
    """
    Initialize local SQLite database tables, non-destructive SQLite migrations, and seed data.
    In production/staging or PostgreSQL deployments, schema changes must be applied via Alembic
    rather than automatic startup DDL.
    """
    from .config import settings
    bind_engine = db.get_bind() if db is not None else engine
    is_sqlite = bind_engine is not None and bind_engine.dialect.name == "sqlite"

    if settings.is_production_like and not is_sqlite:
        return

    if is_sqlite:
        Base.metadata.create_all(bind=bind_engine)
    elif db is None:
        # Non-production Postgres convenience only if explicitly not production-like
        return

    session_created = False
    if db is None:
        db = SessionLocal()
        session_created = True

    try:
        if is_sqlite:
            migrate_missing_columns(db)

        # Check if users exist
        user = db.scalar(select(User).order_by(User.id.asc()))
        if not user:
            user = User(
                id=1,
                email="user@finora.internal",
                hashed_password=get_password_hash("finora_password_2026"),
                full_name="Alexander Sterling",
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
            db.add(user)
            db.flush()

        # Check if accounts exist
        existing_acc = db.scalar(select(Account.id))
        if not existing_acc:
            for acc in SEED_ACCOUNTS:
                db_acc = Account(
                    id=acc.id,
                    user_id=user.id,
                    name=acc.name,
                    type=acc.type,
                    balance=Decimal(str(acc.balance)),
                    institution=acc.institution,
                    mask=acc.mask,
                    apr=Decimal(str(acc.apr)) if acc.apr is not None else None,
                )
                db.add(db_acc)
            db.flush()

        # Check if goals exist
        existing_goal = db.scalar(select(Goal.id))
        if not existing_goal:
            for g in SEED_GOALS:
                t_date = None
                if g.target_date:
                    try:
                        t_date = date.fromisoformat(g.target_date)
                    except Exception:
                        pass
                db_goal = Goal(
                    user_id=user.id,
                    name=g.title,
                    title=g.title,
                    category=g.category,
                    target_amount=Decimal(str(g.target_amount)),
                    current_amount=Decimal(str(g.current_amount)),
                    target_date=t_date,
                    monthly_contribution=Decimal(str(g.monthly_contribution)),
                    priority=g.priority,
                    status=g.status,
                )
                db.add(db_goal)
            db.flush()

        # Check if budgets exist
        existing_budget = db.scalar(select(Budget.id))
        if not existing_budget:
            seed_budgets = [
                ("Housing & Rent", Decimal("2200.00")),
                ("Food & Dining", Decimal("800.00")),
                ("Groceries", Decimal("600.00")),
                ("Transport", Decimal("350.00")),
                ("Shopping", Decimal("400.00")),
                ("Entertainment", Decimal("300.00")),
                ("Utilities", Decimal("250.00")),
                ("Health & Fitness", Decimal("250.00")),
            ]
            for cat, limit in seed_budgets:
                db.add(Budget(user_id=user.id, category=cat, limit_amount=limit, period="monthly"))
            db.flush()

        # Check if transactions exist
        existing_tx = db.scalar(select(Transaction.id))
        if not existing_tx:
            for tx in SEED_TRANSACTIONS:
                try:
                    d = date.fromisoformat(tx.date)
                except Exception:
                    d = date.today()
                
                amt = abs(Decimal(str(tx.amount)))
                typ = "income" if tx.amount > 0 else "expense"
                key = compute_dedupe_key(d, tx.description, tx.merchant, amt, typ, user_id=user.id)
                
                db_tx = Transaction(
                    user_id=user.id,
                    account_id=tx.account_id,
                    account_name=tx.account_name,
                    transaction_date=d,
                    description=tx.description,
                    merchant=tx.merchant,
                    amount=amt,
                    transaction_type=typ,
                    category=tx.category,
                    is_recurring=tx.is_recurring,
                    status=tx.status,
                    notes=tx.notes,
                    confidence=Decimal("1.00"),
                    review_required=False,
                    dedupe_key=key,
                )
                db.add(db_tx)
            db.flush()

        db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        if session_created:
            db.close()
