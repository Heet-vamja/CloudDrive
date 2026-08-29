from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.file_chunk import FileChunk
from app.models.user import User
from app.routers.files import get_owned_file
from app.services import replication

router = APIRouter(prefix="/downloads", tags=["downloads"])


async def _stream_file_chunks(db: AsyncSession, chunks: list[FileChunk]) -> AsyncIterator[bytes]:
    # Note: once StreamingResponse starts sending, headers/status are already committed,
    # so a failure on a later chunk here can only truncate the connection, not surface as
    # a clean error response. We de-risk the common case by verifying the first chunk
    # (and thus overall replica health) before the response is created at all, below.
    for chunk in chunks:
        data = await replication.read_chunk(db, chunk.chunk_hash)
        if data is None:
            return
        yield data


@router.get("/{file_id}")
async def download_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file = await get_owned_file(db, file_id, user.id)
    result = await db.execute(
        select(FileChunk).where(FileChunk.file_id == file.id).order_by(FileChunk.chunk_index)
    )
    chunks = list(result.scalars().all())

    if chunks:
        first_chunk_data = await replication.read_chunk(db, chunks[0].chunk_hash)
        if first_chunk_data is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="file unavailable: no healthy replica has its first chunk",
            )

        async def stream() -> AsyncIterator[bytes]:
            yield first_chunk_data
            async for piece in _stream_file_chunks(db, chunks[1:]):
                yield piece
    else:

        async def stream() -> AsyncIterator[bytes]:
            return
            yield b""  # pragma: no cover - makes this an async generator for an empty file

    return StreamingResponse(
        stream(),
        media_type=file.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{file.name}"'},
    )
