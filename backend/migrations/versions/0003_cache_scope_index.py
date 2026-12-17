"""Index tenant/principal/configuration filtering before vector distance search."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_semantic_scope",
        "semantic_entries",
        ["workspace_id", "principal", "fingerprint", "expires_at"],
    )


def downgrade():
    op.drop_index("ix_semantic_scope", table_name="semantic_entries")
