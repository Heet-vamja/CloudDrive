"""search indexes: pg_trgm on files.name, listing/search composite indexes

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-29 13:30:00

"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # covers "list this folder, alphabetically" and keyset pagination on (name, id)
    op.execute(
        "CREATE INDEX ix_files_owner_folder_name ON files (owner_id, folder_id, name, id)"
    )
    # covers "recent files" ordering
    op.execute(
        "CREATE INDEX ix_files_owner_created_at ON files (owner_id, created_at DESC)"
    )
    # fast substring/fuzzy filename search (ILIKE '%term%')
    op.execute(
        "CREATE INDEX ix_files_name_trgm ON files USING gin (name gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_files_name_trgm")
    op.execute("DROP INDEX IF EXISTS ix_files_owner_created_at")
    op.execute("DROP INDEX IF EXISTS ix_files_owner_folder_name")
