"""Operator-managed immutable provider model versions."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"


def upgrade():
    op.create_table(
        "registry_entries",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("spec", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("registry_entries")
