from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.upload import (
    ChunkCommitResponse,
    CompleteUploadResponse,
    CreateUploadRequest,
    CreateUploadResponse,
    UploadStatusResponse,
)
from app.services import upload_service
from app.config import get_settings

router = APIRouter(prefix="/uploads", tags=["uploads"])
settings = get_settings()


@router.post("", response_model=CreateUploadResponse, status_code=status.HTTP_201_CREATED)
async def create_upload(
    body: CreateUploadRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await upload_service.create_session(
        db, user.id, body.filename, body.size_bytes, body.mime_type, body.folder_id
    )
    return CreateUploadResponse(
        upload_id=session.id, total_chunks=session.total_chunks, chunk_size_bytes=settings.chunk_size_bytes
    )


@router.get("/{upload_id}/status", response_model=UploadStatusResponse)
async def upload_status(
    upload_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await upload_service.get_owned_session(db, upload_id, user.id)
    committed = await upload_service.committed_chunks(db, session.id)
    return UploadStatusResponse(
        upload_id=session.id,
        total_chunks=session.total_chunks,
        committed_chunk_indices=sorted(committed.keys()),
    )


@router.put("/{upload_id}/chunks/{chunk_index}", response_model=ChunkCommitResponse)
async def put_chunk(
    upload_id: uuid.UUID,
    chunk_index: int,
    request: Request,
    x_chunk_sha256: str | None = Header(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await upload_service.get_owned_session(db, upload_id, user.id)
    data = await request.body()
    chunk_hash = await upload_service.commit_chunk(db, session, chunk_index, data, x_chunk_sha256)
    return ChunkCommitResponse(chunk_index=chunk_index, chunk_hash=chunk_hash)


@router.post("/{upload_id}/complete", response_model=CompleteUploadResponse)
async def complete_upload(
    upload_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await upload_service.get_owned_session(db, upload_id, user.id)
    file = await upload_service.complete_upload(db, session)
    return CompleteUploadResponse(file_id=file.id, name=file.name, size_bytes=file.size_bytes, status=file.status.value)
