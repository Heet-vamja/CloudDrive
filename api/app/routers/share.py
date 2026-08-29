from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.file import File
from app.models.file_chunk import FileChunk
from app.models.folder import Folder
from app.models.share_link import ResourceType, ShareLink, ShareRole
from app.models.user import User
from app.schemas.share import (
    CreateShareLinkRequest,
    ShareLinkResponse,
    SharedFileResponse,
    SharedFolderResponse,
    SharedResourceResponse,
)
from app.services import replication, share_service

router = APIRouter(prefix="/share", tags=["share"])


@router.post("", response_model=ShareLinkResponse, status_code=status.HTTP_201_CREATED)
async def create_share_link(
    body: CreateShareLinkRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    link = await share_service.create_share_link(
        db, user.id, body.resource_type, body.resource_id, body.role, body.expires_at
    )
    return ShareLinkResponse.model_validate(link)


@router.get("/mine", response_model=list[ShareLinkResponse])
async def list_my_share_links(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ShareLink).where(ShareLink.created_by == user.id).order_by(ShareLink.created_at.desc()))
    return [ShareLinkResponse.model_validate(link) for link in result.scalars().all()]


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share_link(
    link_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await share_service.revoke_share_link(db, user.id, link_id)


async def _folder_within_share(db: AsyncSession, link: ShareLink, folder_id: uuid.UUID | None) -> Folder:
    """Resolve folder_id, ensuring it is the shared folder itself or one of its descendants."""
    shared_folder = await db.get(Folder, link.resource_id)
    if shared_folder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="shared folder no longer exists")

    target_id = folder_id or link.resource_id
    if target_id == link.resource_id:
        return shared_folder

    target = await db.get(Folder, target_id)
    if target is None or not target.path.startswith(shared_folder.path):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="folder is outside the shared scope")
    return target


@router.get("/{token}", response_model=SharedResourceResponse)
async def view_shared_resource(
    token: str,
    folder_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    link = await share_service.resolve_share_link(db, token)

    if link.resource_type == ResourceType.file:
        file = await db.get(File, link.resource_id)
        if file is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="shared file no longer exists")
        return SharedResourceResponse(role=link.role, resource_type=link.resource_type, file=SharedFileResponse.model_validate(file))

    target_folder = await _folder_within_share(db, link, folder_id)

    files_result = await db.execute(select(File).where(File.folder_id == target_folder.id).order_by(File.name))
    folders_result = await db.execute(select(Folder).where(Folder.parent_id == target_folder.id).order_by(Folder.name))

    return SharedResourceResponse(
        role=link.role,
        resource_type=link.resource_type,
        folder=SharedFolderResponse.model_validate(target_folder),
        files=[SharedFileResponse.model_validate(f) for f in files_result.scalars().all()],
        subfolders=[SharedFolderResponse.model_validate(f) for f in folders_result.scalars().all()],
    )


async def _file_within_share(db: AsyncSession, link: ShareLink, file_id: uuid.UUID) -> File:
    file = await db.get(File, file_id)
    if file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="file not found")

    if link.resource_type == ResourceType.file:
        if file.id != link.resource_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="file is outside the shared scope")
        return file

    shared_folder = await db.get(Folder, link.resource_id)
    file_folder = await db.get(Folder, file.folder_id) if file.folder_id else None
    is_direct_child = file.folder_id == shared_folder.id
    is_descendant = file_folder is not None and file_folder.path.startswith(shared_folder.path)
    if not (is_direct_child or is_descendant):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="file is outside the shared scope")
    return file


async def _stream_chunks(db: AsyncSession, chunks: list[FileChunk]) -> AsyncIterator[bytes]:
    for chunk in chunks:
        data = await replication.read_chunk(db, chunk.chunk_hash)
        if data is None:
            return
        yield data


@router.get("/{token}/download/{file_id}")
async def download_shared_file(
    token: str,
    file_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    link = await share_service.resolve_share_link(db, token)
    file = await _file_within_share(db, link, file_id)

    result = await db.execute(select(FileChunk).where(FileChunk.file_id == file.id).order_by(FileChunk.chunk_index))
    chunks = list(result.scalars().all())
    if chunks:
        first = await replication.read_chunk(db, chunks[0].chunk_hash)
        if first is None:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="file unavailable")

        async def stream() -> AsyncIterator[bytes]:
            yield first
            async for piece in _stream_chunks(db, chunks[1:]):
                yield piece
    else:

        async def stream() -> AsyncIterator[bytes]:
            return
            yield b""  # pragma: no cover

    return StreamingResponse(
        stream(), media_type=file.mime_type, headers={"Content-Disposition": f'attachment; filename="{file.name}"'}
    )


@router.delete("/{token}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_shared_file(
    token: str,
    file_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    link = await share_service.resolve_share_link(db, token)
    share_service.require_role(link, ShareRole.editor)
    file = await _file_within_share(db, link, file_id)
    await db.delete(file)
    await db.commit()
