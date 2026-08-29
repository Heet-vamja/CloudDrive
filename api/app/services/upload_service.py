from __future__ import annotations

import hashlib
import math
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.file import File, FileStatus
from app.models.file_chunk import FileChunk
from app.models.upload_session import UploadSession
from app.services import replication

settings = get_settings()


async def create_session(
    db: AsyncSession,
    owner_id: uuid.UUID,
    filename: str,
    size_bytes: int,
    mime_type: str,
    folder_id: uuid.UUID | None,
) -> UploadSession:
    if size_bytes <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="size_bytes must be positive")
    if size_bytes > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"file exceeds the {settings.max_file_size_bytes} byte limit",
        )

    total_chunks = math.ceil(size_bytes / settings.chunk_size_bytes)
    session = UploadSession(
        owner_id=owner_id,
        folder_id=folder_id,
        filename=filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        total_chunks=total_chunks,
        committed_chunk_hashes=[None] * total_chunks,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_owned_session(db: AsyncSession, upload_id: uuid.UUID, owner_id: uuid.UUID) -> UploadSession:
    session = await db.get(UploadSession, upload_id)
    if session is None or session.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="upload session not found")
    return session


def committed_indices(session: UploadSession) -> list[int]:
    return [i for i, h in enumerate(session.committed_chunk_hashes) if h is not None]


def _expected_chunk_size(session: UploadSession, chunk_index: int) -> int:
    if chunk_index < session.total_chunks - 1:
        return settings.chunk_size_bytes
    remainder = session.size_bytes - settings.chunk_size_bytes * (session.total_chunks - 1)
    return remainder


async def commit_chunk(
    db: AsyncSession,
    session: UploadSession,
    chunk_index: int,
    data: bytes,
    client_hash: str | None,
) -> str:
    if not (0 <= chunk_index < session.total_chunks):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="chunk_index out of range")

    expected_size = _expected_chunk_size(session, chunk_index)
    if len(data) != expected_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"chunk {chunk_index} has size {len(data)}, expected {expected_size}",
        )

    server_hash = hashlib.sha256(data).hexdigest()
    if client_hash is not None and client_hash != server_hash:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="chunk hash mismatch (transit corruption)")

    await replication.write_chunk(db, server_hash, data)

    committed = list(session.committed_chunk_hashes)
    committed[chunk_index] = server_hash
    session.committed_chunk_hashes = committed
    await db.commit()

    return server_hash


async def complete_upload(db: AsyncSession, session: UploadSession) -> File:
    missing = [i for i, h in enumerate(session.committed_chunk_hashes) if h is None]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"upload incomplete, missing chunk indices: {missing[:10]}",
        )

    file = File(
        owner_id=session.owner_id,
        folder_id=session.folder_id,
        name=session.filename,
        size_bytes=session.size_bytes,
        mime_type=session.mime_type,
        status=FileStatus.ready,
    )
    db.add(file)
    await db.flush()

    for index, chunk_hash in enumerate(session.committed_chunk_hashes):
        chunk_size = _expected_chunk_size(session, index)
        db.add(FileChunk(file_id=file.id, chunk_index=index, chunk_hash=chunk_hash, chunk_size=chunk_size))

    await db.delete(session)
    await db.commit()
    await db.refresh(file)
    return file
