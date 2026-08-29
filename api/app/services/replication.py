from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.chunk import Chunk
from app.models.chunk_location import ChunkLocation, ChunkLocationStatus
from app.services.chunk_client import ChunkClient
from app.services.placement import rank_nodes_for_chunk

settings = get_settings()


class NodeRegistry:
    """Holds one ChunkClient per configured storage node plus a cached health status."""

    def __init__(self):
        self.clients: dict[str, ChunkClient] = {
            node_id: ChunkClient(url)
            for node_id, url in zip(settings.storage_node_ids, settings.storage_node_urls)
        }
        self.healthy: dict[str, bool] = dict.fromkeys(self.clients, True)

    async def refresh_health(self) -> None:
        for node_id, client in self.clients.items():
            self.healthy[node_id] = await client.healthz()

    def healthy_node_ids(self) -> list[str]:
        return [node_id for node_id, ok in self.healthy.items() if ok]

    async def aclose(self) -> None:
        for client in self.clients.values():
            await client.aclose()


registry = NodeRegistry()


async def write_chunk(db: AsyncSession, chunk_hash: str, data: bytes) -> None:
    """Fan a chunk out to REPLICATION_FACTOR healthy nodes, ranked by rendezvous hashing."""
    healthy = registry.healthy_node_ids()
    ranked = rank_nodes_for_chunk(chunk_hash, healthy)
    targets = ranked[: settings.replication_factor]

    committed_nodes: list[str] = []
    for node_id in targets:
        ok = await registry.clients[node_id].put_chunk(chunk_hash, data)
        if ok:
            committed_nodes.append(node_id)

    chunk = await db.get(Chunk, chunk_hash)
    if chunk is None:
        chunk = Chunk(chunk_hash=chunk_hash, size_bytes=len(data), ref_count=0)
        db.add(chunk)
    chunk.ref_count += 1

    status = (
        ChunkLocationStatus.committed
        if len(committed_nodes) >= settings.replication_factor
        else ChunkLocationStatus.under_replicated
    )
    now = datetime.now(timezone.utc)
    for node_id in committed_nodes:
        existing = await db.get(ChunkLocation, (chunk_hash, node_id))
        if existing is None:
            db.add(ChunkLocation(chunk_hash=chunk_hash, node_id=node_id, status=status, last_verified_at=now))
        else:
            existing.status = status
            existing.last_verified_at = now

    await db.flush()


async def read_chunk(db: AsyncSession, chunk_hash: str) -> bytes | None:
    """Try replicas in rendezvous rank order; fall back on connection failure or checksum mismatch."""
    result = await db.execute(select(ChunkLocation.node_id).where(ChunkLocation.chunk_hash == chunk_hash))
    known_nodes = [row[0] for row in result.all()]
    ranked = rank_nodes_for_chunk(chunk_hash, known_nodes)

    for node_id in ranked:
        client = registry.clients.get(node_id)
        if client is None:
            continue
        data = await client.get_chunk(chunk_hash)
        if data is None:
            continue
        if hashlib.sha256(data).hexdigest() != chunk_hash:
            continue  # corrupted on this replica; fall through to the next one
        return data

    return None


async def find_under_replicated(db: AsyncSession) -> list[str]:
    result = await db.execute(
        select(ChunkLocation.chunk_hash)
        .where(ChunkLocation.status == ChunkLocationStatus.under_replicated)
        .distinct()
    )
    return [row[0] for row in result.all()]


async def re_replicate_chunk(db: AsyncSession, chunk_hash: str) -> bool:
    """Copy a chunk from a healthy replica onto any missing target nodes."""
    data = await read_chunk(db, chunk_hash)
    if data is None:
        return False  # no healthy replica has it right now; try again later

    healthy = registry.healthy_node_ids()
    ranked = rank_nodes_for_chunk(chunk_hash, healthy)
    targets = ranked[: settings.replication_factor]

    result = await db.execute(select(ChunkLocation.node_id).where(ChunkLocation.chunk_hash == chunk_hash))
    have_nodes = {row[0] for row in result.all()}

    now = datetime.now(timezone.utc)
    committed_nodes = set(have_nodes)
    for node_id in targets:
        if node_id in have_nodes:
            continue
        ok = await registry.clients[node_id].put_chunk(chunk_hash, data)
        if ok:
            committed_nodes.add(node_id)
            db.add(ChunkLocation(chunk_hash=chunk_hash, node_id=node_id, status=ChunkLocationStatus.committed, last_verified_at=now))

    fully_replicated = len(committed_nodes & set(targets)) >= settings.replication_factor
    if fully_replicated:
        rows = (await db.execute(select(ChunkLocation).where(ChunkLocation.chunk_hash == chunk_hash))).scalars().all()
        for row in rows:
            row.status = ChunkLocationStatus.committed

    await db.flush()
    return fully_replicated
