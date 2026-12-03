"""Add reader settings, author preferences and recent views."""
from alembic import op
import sqlalchemy as sa

revision = "3c054b915be0"
down_revision = "268437eccb40"
branch_labels = None
depends_on = None


def user_id():
    return sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


def upgrade():
    op.create_table("reader_settings", user_id(), sa.Column("mode", sa.String(20), nullable=False))
    op.create_table("preferred_authors", user_id(),
                    sa.Column("author_id", sa.Integer, sa.ForeignKey("authors.id", ondelete="CASCADE"),
                              primary_key=True))
    op.create_table("recent_views", user_id(),
                    sa.Column("book_id", sa.Integer, sa.ForeignKey("books.id", ondelete="CASCADE"),
                              primary_key=True),
                    sa.Column("viewed_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("recent_views")
    op.drop_table("preferred_authors")
    op.drop_table("reader_settings")
