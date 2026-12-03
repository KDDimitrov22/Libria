"""Add per-device API tokens."""
from alembic import op
import sqlalchemy as sa

revision = "851df492cc71"
down_revision = "3c054b915be0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("api_tokens",
                    sa.Column("digest", sa.String(64), primary_key=True),
                    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_api_tokens_user_id", "api_tokens", ["user_id"])
    op.create_index("ix_api_tokens_expires_at", "api_tokens", ["expires_at"])


def downgrade():
    op.drop_table("api_tokens")
