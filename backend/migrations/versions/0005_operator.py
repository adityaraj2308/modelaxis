"""Operator controls and append-only application audit."""

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"


def upgrade():
    op.create_table(
        "operator_blocks",
        sa.Column("kind", sa.String(16), primary_key=True),
        sa.Column("target", sa.String(120), primary_key=True),
    )
    op.create_table(
        "operator_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("actor", sa.String(36), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("target", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False, index=True),
    )


def downgrade():
    op.drop_table("operator_events")
    op.drop_table("operator_blocks")
