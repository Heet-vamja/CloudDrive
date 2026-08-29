"""chunked storage: chunks, chunk_locations, files, file_chunks, upload_sessions

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-29 12:30:00

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chunks",
        sa.Column("chunk_hash", sa.String(64), primary_key=True),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("ref_count", sa.Integer, nullable=False, server_default="0"),
    )

    chunk_location_status = postgresql.ENUM("committed", "under_replicated", name="chunklocationstatus")
    op.create_table(
        "chunk_locations",
        sa.Column("chunk_hash", sa.String(64), sa.ForeignKey("chunks.chunk_hash"), primary_key=True),
        sa.Column("node_id", sa.String(64), primary_key=True),
        sa.Column("status", chunk_location_status, nullable=False, server_default="committed"),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )

    file_status = postgresql.ENUM("uploading", "ready", name="filestatus")
    op.create_table(
        "files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("folder_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("folders.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("mime_type", sa.String(255), nullable=False, server_default="application/octet-stream"),
        sa.Column("status", file_status, nullable=False, server_default="uploading"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("folder_id", "name", name="uq_file_folder_name"),
    )
    op.create_index("ix_files_owner_id", "files", ["owner_id"])

    op.create_table(
        "file_chunks",
        sa.Column("file_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("files.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("chunk_index", sa.Integer, primary_key=True),
        sa.Column("chunk_hash", sa.String(64), sa.ForeignKey("chunks.chunk_hash"), nullable=False),
        sa.Column("chunk_size", sa.Integer, nullable=False),
    )
    op.create_index("ix_file_chunks_chunk_hash", "file_chunks", ["chunk_hash"])

    op.create_table(
        "upload_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("folder_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("folders.id", ondelete="CASCADE"), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(255), nullable=False, server_default="application/octet-stream"),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("total_chunks", sa.Integer, nullable=False),
        sa.Column("committed_chunk_hashes", postgresql.ARRAY(sa.String(64)), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_upload_sessions_owner_id", "upload_sessions", ["owner_id"])


def downgrade() -> None:
    op.drop_table("upload_sessions")
    op.drop_table("file_chunks")
    op.drop_table("files")
    op.drop_table("chunk_locations")
    op.drop_table("chunks")
    sa.Enum(name="filestatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="chunklocationstatus").drop(op.get_bind(), checkfirst=True)
