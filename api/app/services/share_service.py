from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file import File
from app.models.folder import Folder
from app.models.share_link import ResourceType, ShareLink, ShareRole


async def create_share_link(
    db: AsyncSession,
    owner_id: uuid.UUID,
    resource_type: ResourceType,
    resource_id: uuid.UUID,
    role: ShareRole,
    expires_at: datetime | None,
) -> ShareLink:
    if resource_type == ResourceType.file:
        resource = await db.get(File, resource_id)
    else:
        resource = await db.get(Folder, resource_id)

    if resource is None or resource.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="resource not found")

    link = ShareLink(
        token=secrets.token_urlsafe(24),
        resource_type=resource_type,
        resource_id=resource_id,
        role=role,
        created_by=owner_id,
        expires_at=expires_at,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return link


async def resolve_share_link(db: AsyncSession, token: str) -> ShareLink:
    result = await db.execute(select(ShareLink).where(ShareLink.token == token))
    link = result.scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="share link not found")

    now = datetime.now(timezone.utc)
    if link.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="share link has been revoked")
    if link.expires_at is not None and link.expires_at < now:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="share link has expired")

    return link


async def revoke_share_link(db: AsyncSession, owner_id: uuid.UUID, link_id: uuid.UUID) -> None:
    link = await db.get(ShareLink, link_id)
    if link is None or link.created_by != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="share link not found")
    link.revoked_at = datetime.now(timezone.utc)
    await db.commit()


def require_role(link: ShareLink, minimum: ShareRole) -> None:
    if minimum == ShareRole.editor and link.role != ShareRole.editor:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="this share link is view-only")
