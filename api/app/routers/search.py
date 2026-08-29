from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.file import FileResponse
from app.services import search_service

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/files", response_model=list[FileResponse])
async def search_files(
    q: str | None = Query(default=None, description="substring match against filename"),
    after_name: str | None = Query(default=None),
    after_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    files = await search_service.search_files(db, user.id, q, after_name, after_id, limit)
    return [FileResponse.model_validate(f) for f in files]
