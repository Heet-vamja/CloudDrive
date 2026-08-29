from __future__ import annotations

import uuid

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File

DEFAULT_PAGE_SIZE = 50


def _base_query(owner_id: uuid.UUID, query: str | None) -> Select:
    stmt = select(File).where(File.owner_id == owner_id)
    if query:
        stmt = stmt.where(File.name.ilike(f"%{query}%"))
    return stmt


async def search_files(
    db: AsyncSession,
    owner_id: uuid.UUID,
    query: str | None = None,
    after_name: str | None = None,
    after_id: uuid.UUID | None = None,
    limit: int = DEFAULT_PAGE_SIZE,
) -> list[File]:
    """Keyset-paginated file search/listing, ordered by (name, id) to avoid OFFSET cost at scale."""
    stmt = _base_query(owner_id, query)

    if after_name is not None and after_id is not None:
        stmt = stmt.where(
            or_(
                File.name > after_name,
                and_(File.name == after_name, File.id > after_id),
            )
        )

    stmt = stmt.order_by(File.name, File.id).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())
