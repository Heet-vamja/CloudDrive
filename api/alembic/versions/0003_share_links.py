"""share links

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-29 13:00:00

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    resource_type = postgresql.ENUM("file", "folder", name="resourcetype")
    share_role = postgresql.ENUM("viewer", "editor", name="sharerole")

    op.create_table(
        "share_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("token", sa.String(64), nullable=False),
        sa.Column("resource_type", resource_type, nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", share_role, nullable=False, server_default="viewer"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_share_links_token", "share_links", ["token"], unique=True)
    op.create_index("ix_share_links_resource_id", "share_links", ["resource_id"])


def downgrade() -> None:
    op.drop_table("share_links")
    sa.Enum(name="sharerole").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="resourcetype").drop(op.get_bind(), checkfirst=True)
