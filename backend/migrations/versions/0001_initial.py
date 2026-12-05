"""initial financial tables"""
from alembic import op
import sqlalchemy as sa
revision="0001_initial"
down_revision=None
branch_labels=None
depends_on=None
def upgrade():
    op.create_table("import_batches",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("filename",sa.String(255),nullable=False),sa.Column("imported_count",sa.Integer(),nullable=False),sa.Column("skipped_count",sa.Integer(),nullable=False),sa.Column("failed_count",sa.Integer(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_table("transactions",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("transaction_date",sa.Date(),nullable=False),sa.Column("description",sa.String(500),nullable=False),sa.Column("merchant",sa.String(200),nullable=False),sa.Column("amount",sa.Numeric(14,2),nullable=False),sa.Column("transaction_type",sa.String(10),nullable=False),sa.Column("category",sa.String(100),nullable=False),sa.Column("payment_method",sa.String(100)),sa.Column("notes",sa.Text()),sa.Column("import_batch_id",sa.Integer(),sa.ForeignKey("import_batches.id")),sa.Column("dedupe_key",sa.String(64),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.UniqueConstraint("dedupe_key",name="uq_transaction_dedupe"))
    op.create_index("ix_transactions_transaction_date","transactions",["transaction_date"]);op.create_index("ix_transactions_category","transactions",["category"]);op.create_index("ix_transactions_transaction_type","transactions",["transaction_type"])
    op.create_table("budgets",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("category",sa.String(100),nullable=False,unique=True),sa.Column("limit_amount",sa.Numeric(14,2),nullable=False),sa.Column("period",sa.String(20),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False))
    op.create_table("goals",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("name",sa.String(200),nullable=False),sa.Column("target_amount",sa.Numeric(14,2),nullable=False),sa.Column("current_amount",sa.Numeric(14,2),nullable=False),sa.Column("target_date",sa.Date()),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False))
def downgrade():
    op.drop_table("goals");op.drop_table("budgets");op.drop_index("ix_transactions_transaction_type",table_name="transactions");op.drop_index("ix_transactions_category",table_name="transactions");op.drop_index("ix_transactions_transaction_date",table_name="transactions");op.drop_table("transactions");op.drop_table("import_batches")
