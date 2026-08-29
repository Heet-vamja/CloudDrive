from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.services import replication

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/nodes")
async def node_health(user: User = Depends(get_current_user)):
    return {node_id: healthy for node_id, healthy in replication.registry.healthy.items()}


@router.post("/re-replicate")
async def trigger_re_replication(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await replication.registry.refresh_health()
    under_replicated = await replication.find_under_replicated(db)
    healed: list[str] = []
    still_under_replicated: list[str] = []
    for chunk_hash in under_replicated:
        ok = await replication.re_replicate_chunk(db, chunk_hash)
        (healed if ok else still_under_replicated).append(chunk_hash)
    await db.commit()
    return {"healed": healed, "still_under_replicated": still_under_replicated}
