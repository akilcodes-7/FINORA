"""sync full SQLAlchemy models with Alembic migrations"""
from alembic import op
import sqlalchemy as sa


revision = "0003_sync_full_models"
down_revision = "0002_refund_link"
branch_labels = None
depends_on = None


def _ensure_index(inspector, table_name: str, index_name: str, columns: list[str], unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def _drop_index_if_exists(inspector, table_name: str, index_name: str) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name in existing:
        op.drop_index(index_name, table_name=table_name)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    # 1. users (root parent for user_id FKs)
    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("hashed_password", sa.String(255), nullable=False),
            sa.Column("full_name", sa.String(200), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
    else:
        _ensure_index(inspector, "users", "ix_users_email", ["email"], unique=True)

    # 2. accounts (depends on users)
    if "accounts" not in tables:
        op.create_table(
            "accounts",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_accounts_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("type", sa.String(50), nullable=False),
            sa.Column("balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
            sa.Column("institution", sa.String(200), nullable=False, server_default=""),
            sa.Column("mask", sa.String(10), nullable=False, server_default="••••"),
            sa.Column("apr", sa.Numeric(5, 2), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_accounts_user_id", "accounts", ["user_id"])
    else:
        _ensure_index(inspector, "accounts", "ix_accounts_user_id", ["user_id"])

    # 3. import_batches missing columns
    batch_cols = {c["name"] for c in inspector.get_columns("import_batches")}
    if "user_id" not in batch_cols:
        with op.batch_alter_table("import_batches") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "user_id",
                    sa.Integer(),
                    sa.ForeignKey("users.id", name="fk_import_batches_user_id", ondelete="CASCADE"),
                    nullable=True,
                )
            )

    # 4. transactions missing columns & indexes
    tx_cols = {c["name"] for c in inspector.get_columns("transactions")}
    tx_to_add = [
        (
            "user_id",
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_transactions_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
        ),
        (
            "account_id",
            sa.Column(
                "account_id",
                sa.String(64),
                sa.ForeignKey("accounts.id", name="fk_transactions_account_id", ondelete="SET NULL"),
                nullable=True,
            ),
        ),
        ("account_name", sa.Column("account_name", sa.String(200), nullable=True)),
        ("is_recurring", sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_transfer", sa.Column("is_transfer", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_refund", sa.Column("is_refund", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("transfer_account_id", sa.Column("transfer_account_id", sa.String(64), nullable=True)),
        ("status", sa.Column("status", sa.String(20), nullable=False, server_default="completed")),
        ("confidence", sa.Column("confidence", sa.Numeric(5, 2), nullable=True)),
        ("review_required", sa.Column("review_required", sa.Boolean(), nullable=False, server_default=sa.false())),
    ]
    missing_tx = [(name, col) for name, col in tx_to_add if name not in tx_cols]
    if missing_tx:
        with op.batch_alter_table("transactions") as batch_op:
            for _, col in missing_tx:
                batch_op.add_column(col)

    inspector = sa.inspect(bind)
    _ensure_index(inspector, "transactions", "ix_transactions_user_id", ["user_id"])
    _ensure_index(inspector, "transactions", "ix_transactions_account_id", ["account_id"])
    _ensure_index(inspector, "transactions", "ix_transactions_dedupe_key", ["dedupe_key"])

    # 5. budgets missing columns & indexes
    budget_cols = {c["name"] for c in inspector.get_columns("budgets")}
    if "user_id" not in budget_cols:
        with op.batch_alter_table("budgets") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "user_id",
                    sa.Integer(),
                    sa.ForeignKey("users.id", name="fk_budgets_user_id", ondelete="CASCADE"),
                    nullable=True,
                )
            )
    inspector = sa.inspect(bind)
    _ensure_index(inspector, "budgets", "ix_budgets_user_id", ["user_id"])
    _ensure_index(inspector, "budgets", "ix_budgets_category", ["category"])

    # 6. goals missing columns & indexes
    goal_cols = {c["name"] for c in inspector.get_columns("goals")}
    goal_to_add = [
        (
            "user_id",
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_goals_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
        ),
        ("title", sa.Column("title", sa.String(200), nullable=True)),
        ("category", sa.Column("category", sa.String(100), nullable=False, server_default="emergency")),
        ("monthly_contribution", sa.Column("monthly_contribution", sa.Numeric(14, 2), nullable=False, server_default="0.00")),
        ("priority", sa.Column("priority", sa.String(20), nullable=False, server_default="medium")),
        ("status", sa.Column("status", sa.String(20), nullable=False, server_default="active")),
    ]
    missing_goal = [(name, col) for name, col in goal_to_add if name not in goal_cols]
    if missing_goal:
        with op.batch_alter_table("goals") as batch_op:
            for _, col in missing_goal:
                batch_op.add_column(col)
    inspector = sa.inspect(bind)
    _ensure_index(inspector, "goals", "ix_goals_user_id", ["user_id"])

    # 7. goal_contributions (depends on goals, users)
    if "goal_contributions" not in tables:
        op.create_table(
            "goal_contributions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "goal_id",
                sa.Integer(),
                sa.ForeignKey("goals.id", name="fk_goal_contributions_goal_id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_goal_contributions_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("contribution_date", sa.Date(), nullable=False),
            sa.Column("notes", sa.String(500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_goal_contributions_goal_id", "goal_contributions", ["goal_id"])
        op.create_index("ix_goal_contributions_user_id", "goal_contributions", ["user_id"])

    # 8. user_corrections (depends on users)
    if "user_corrections" not in tables:
        op.create_table(
            "user_corrections",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_user_corrections_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("raw_merchant", sa.String(255), nullable=False),
            sa.Column("clean_merchant", sa.String(255), nullable=False),
            sa.Column("category", sa.String(100), nullable=False),
            sa.Column("transaction_type", sa.String(10), nullable=False, server_default="expense"),
            sa.Column("count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_user_corrections_user_id", "user_corrections", ["user_id"])
        op.create_index("ix_user_corrections_raw_merchant", "user_corrections", ["raw_merchant"])

    # 9. shadow_prediction_logs (depends on transactions, users)
    if "shadow_prediction_logs" not in tables:
        op.create_table(
            "shadow_prediction_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "transaction_id",
                sa.Integer(),
                sa.ForeignKey("transactions.id", name="fk_shadow_prediction_logs_transaction_id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", name="fk_shadow_prediction_logs_user_id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("description", sa.String(500), nullable=False),
            sa.Column("authoritative_category", sa.String(100), nullable=False),
            sa.Column("predicted_category", sa.String(100), nullable=False),
            sa.Column("confidence", sa.Numeric(5, 4), nullable=False),
            sa.Column("ml_matches_authoritative", sa.Boolean(), nullable=False),
            sa.Column("inference_duration_ms", sa.Numeric(8, 3), nullable=False),
            sa.Column("model_version", sa.String(100), nullable=False, server_default="transaction_classifier_v1"),
            sa.Column("is_valid_taxonomy", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("status", sa.String(50), nullable=False, server_default="success"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_shadow_prediction_logs_transaction_id", "shadow_prediction_logs", ["transaction_id"])
        op.create_index("ix_shadow_prediction_logs_user_id", "shadow_prediction_logs", ["user_id"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    # Drop child tables first (reverse FK order)
    if "shadow_prediction_logs" in tables:
        _drop_index_if_exists(inspector, "shadow_prediction_logs", "ix_shadow_prediction_logs_user_id")
        _drop_index_if_exists(inspector, "shadow_prediction_logs", "ix_shadow_prediction_logs_transaction_id")
        op.drop_table("shadow_prediction_logs")

    if "user_corrections" in tables:
        _drop_index_if_exists(inspector, "user_corrections", "ix_user_corrections_raw_merchant")
        _drop_index_if_exists(inspector, "user_corrections", "ix_user_corrections_user_id")
        op.drop_table("user_corrections")

    if "goal_contributions" in tables:
        _drop_index_if_exists(inspector, "goal_contributions", "ix_goal_contributions_user_id")
        _drop_index_if_exists(inspector, "goal_contributions", "ix_goal_contributions_goal_id")
        op.drop_table("goal_contributions")

    # Drop added columns from goals, budgets, transactions, import_batches
    goal_cols = {c["name"] for c in inspector.get_columns("goals")}
    _drop_index_if_exists(inspector, "goals", "ix_goals_user_id")
    drop_goal = [c for c in ("status", "priority", "monthly_contribution", "category", "title", "user_id") if c in goal_cols]
    if drop_goal:
        with op.batch_alter_table("goals") as batch_op:
            for c in drop_goal:
                batch_op.drop_column(c)

    budget_cols = {c["name"] for c in inspector.get_columns("budgets")}
    _drop_index_if_exists(inspector, "budgets", "ix_budgets_category")
    _drop_index_if_exists(inspector, "budgets", "ix_budgets_user_id")
    if "user_id" in budget_cols:
        with op.batch_alter_table("budgets") as batch_op:
            batch_op.drop_column("user_id")

    tx_cols = {c["name"] for c in inspector.get_columns("transactions")}
    _drop_index_if_exists(inspector, "transactions", "ix_transactions_dedupe_key")
    _drop_index_if_exists(inspector, "transactions", "ix_transactions_account_id")
    _drop_index_if_exists(inspector, "transactions", "ix_transactions_user_id")
    drop_tx = [
        c for c in (
            "review_required", "confidence", "status", "transfer_account_id",
            "is_refund", "is_transfer", "is_recurring", "account_name", "account_id", "user_id"
        ) if c in tx_cols
    ]
    if drop_tx:
        with op.batch_alter_table("transactions") as batch_op:
            for c in drop_tx:
                batch_op.drop_column(c)

    batch_cols = {c["name"] for c in inspector.get_columns("import_batches")}
    if "user_id" in batch_cols:
        with op.batch_alter_table("import_batches") as batch_op:
            batch_op.drop_column("user_id")

    if "accounts" in tables:
        _drop_index_if_exists(inspector, "accounts", "ix_accounts_user_id")
        op.drop_table("accounts")

    if "users" in tables:
        _drop_index_if_exists(inspector, "users", "ix_users_email")
        op.drop_table("users")
