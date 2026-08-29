from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.file import File
from app.models.user import User
from app.schemas.file import FileResponse

router = APIRouter(prefix="/files", tags=["files"])


async def get_owned_file(db: AsyncSession, file_id: uuid.UUID, owner_id: uuid.UUID) -> File:
    file = await db.get(File, file_id)
    if file is None or file.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="file not found")
    return file


@router.get("", response_model=list[FileResponse])
async def list_files(
    folder_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(File)
        .where(File.owner_id == user.id, File.folder_id == folder_id)
        .order_by(File.name)
    )
    return [FileResponse.model_validate(f) for f in result.scalars().all()]


@router.get("/{file_id}", response_model=FileResponse)
async def get_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file = await get_owned_file(db, file_id, user.id)
    return FileResponse.model_validate(file)


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file = await get_owned_file(db, file_id, user.id)
    await db.delete(file)  # cascades to file_chunks; chunk bytes are left in place (content-addressed, may be shared)
    await db.commit()
