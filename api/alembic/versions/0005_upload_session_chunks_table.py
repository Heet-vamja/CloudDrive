"""replace upload_sessions.committed_chunk_hashes array with a proper
upload_session_chunks table to fix a lost-update race under concurrent
chunk uploads (the array column required an unsynchronized
read-modify-write per commit).

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-29 14:00:00

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "upload_session_chunks",
        sa.Column(
            "upload_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("upload_sessions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("chunk_index", sa.Integer, primary_key=True),
        sa.Column("chunk_hash", sa.String(64), nullable=False),
    )
    op.drop_column("upload_sessions", "committed_chunk_hashes")


def downgrade() -> None:
    op.add_column(
        "upload_sessions",
        sa.Column("committed_chunk_hashes", postgresql.ARRAY(sa.String(64)), nullable=True),
    )
    op.drop_table("upload_session_chunks")
