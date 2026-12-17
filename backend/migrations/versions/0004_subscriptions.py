"""Persist test subscription state and webhook ordering."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "subscriptions",
        sa.Column(
            "workspace_id",
            sa.String(36),
            sa.ForeignKey("workspaces.id"),
            primary_key=True,
        ),
        sa.Column("customer_id", sa.String(120), unique=True, nullable=True),
        sa.Column("subscription_id", sa.String(120), unique=True, nullable=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False),
        sa.Column("event_created", sa.BigInteger(), nullable=False),
        sa.Column("event_priority", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("subscriptions")
