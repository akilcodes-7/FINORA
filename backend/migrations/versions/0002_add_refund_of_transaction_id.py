"""add refund_of_transaction_id to transactions"""
from alembic import op
import sqlalchemy as sa


revision = "0002_refund_link"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("transactions")}
    indexes = {i["name"] for i in inspector.get_indexes("transactions")}

    if "refund_of_transaction_id" not in cols:
        with op.batch_alter_table("transactions") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "refund_of_transaction_id",
                    sa.Integer(),
                    sa.ForeignKey(
                        "transactions.id",
                        name="fk_transactions_refund_of_transaction_id",
                        ondelete="SET NULL",
                    ),
                    nullable=True,
                )
            )
    if "ix_transactions_refund_of_transaction_id" not in indexes:
        op.create_index(
            "ix_transactions_refund_of_transaction_id",
            "transactions",
            ["refund_of_transaction_id"],
        )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = {c["name"] for c in inspector.get_columns("transactions")}
    indexes = {i["name"] for i in inspector.get_indexes("transactions")}

    if "ix_transactions_refund_of_transaction_id" in indexes:
        op.drop_index("ix_transactions_refund_of_transaction_id", table_name="transactions")
    if "refund_of_transaction_id" in cols:
        with op.batch_alter_table("transactions") as batch_op:
            batch_op.drop_column("refund_of_transaction_id")
