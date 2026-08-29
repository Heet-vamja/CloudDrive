from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.folder import Folder


async def _get_owned_folder(db: AsyncSession, folder_id: uuid.UUID, owner_id: uuid.UUID) -> Folder:
    folder = await db.get(Folder, folder_id)
    if folder is None or folder.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="folder not found")
    return folder


async def create_folder(db: AsyncSession, owner_id: uuid.UUID, name: str, parent_id: uuid.UUID | None) -> Folder:
    parent: Folder | None = None
    if parent_id is not None:
        parent = await _get_owned_folder(db, parent_id, owner_id)

    existing = await db.execute(
        select(Folder).where(Folder.owner_id == owner_id, Folder.parent_id == parent_id, Folder.name == name)
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="a folder with this name already exists here")

    folder = Folder(
        owner_id=owner_id,
        parent_id=parent_id,
        name=name,
        path="/",  # placeholder until we know our own id
        depth=(parent.depth + 1) if parent else 0,
    )
    db.add(folder)
    await db.flush()  # assigns folder.id

    folder.path = f"{parent.path}{folder.id}/" if parent else f"/{folder.id}/"

    await db.commit()
    await db.refresh(folder)
    return folder


async def list_children(db: AsyncSession, owner_id: uuid.UUID, parent_id: uuid.UUID | None) -> list[Folder]:
    result = await db.execute(
        select(Folder).where(Folder.owner_id == owner_id, Folder.parent_id == parent_id).order_by(Folder.name)
    )
    return list(result.scalars().all())


async def rename_folder(db: AsyncSession, owner_id: uuid.UUID, folder_id: uuid.UUID, new_name: str) -> Folder:
    folder = await _get_owned_folder(db, folder_id, owner_id)

    existing = await db.execute(
        select(Folder).where(
            Folder.owner_id == owner_id,
            Folder.parent_id == folder.parent_id,
            Folder.name == new_name,
            Folder.id != folder_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="a folder with this name already exists here")

    folder.name = new_name
    await db.commit()
    await db.refresh(folder)
    return folder


async def move_folder(db: AsyncSession, owner_id: uuid.UUID, folder_id: uuid.UUID, new_parent_id: uuid.UUID | None) -> Folder:
    folder = await _get_owned_folder(db, folder_id, owner_id)

    new_parent: Folder | None = None
    if new_parent_id is not None:
        new_parent = await _get_owned_folder(db, new_parent_id, owner_id)
        if new_parent.path.startswith(folder.path):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="cannot move a folder into its own subtree")

    old_path = folder.path
    old_depth = folder.depth

    folder.parent_id = new_parent_id
    folder.depth = (new_parent.depth + 1) if new_parent else 0
    new_path = f"{new_parent.path}{folder.id}/" if new_parent else f"/{folder.id}/"
    folder.path = new_path
    depth_delta = folder.depth - old_depth

    # re-point all descendants' path/depth under the new subtree root
    descendants = await db.execute(
        select(Folder).where(Folder.owner_id == owner_id, Folder.path.like(f"{old_path}%"), Folder.id != folder_id)
    )
    for descendant in descendants.scalars().all():
        descendant.path = new_path + descendant.path[len(old_path):]
        descendant.depth += depth_delta

    await db.commit()
    await db.refresh(folder)
    return folder


async def delete_folder(db: AsyncSession, owner_id: uuid.UUID, folder_id: uuid.UUID) -> None:
    folder = await _get_owned_folder(db, folder_id, owner_id)
    await db.delete(folder)  # ON DELETE CASCADE removes descendants at the DB level
    await db.commit()
