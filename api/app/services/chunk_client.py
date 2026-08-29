from __future__ import annotations

import httpx


class ChunkClient:
    """Thin HTTP wrapper around a single storage-node's chunk API."""

    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    async def healthz(self) -> bool:
        try:
            resp = await self._client.get("/healthz")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def put_chunk(self, chunk_hash: str, data: bytes) -> bool:
        try:
            resp = await self._client.put(f"/chunks/{chunk_hash}", content=data)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def get_chunk(self, chunk_hash: str) -> bytes | None:
        try:
            resp = await self._client.get(f"/chunks/{chunk_hash}")
        except httpx.HTTPError:
            return None
        if resp.status_code != 200:
            return None
        return resp.content

    async def delete_chunk(self, chunk_hash: str) -> bool:
        try:
            resp = await self._client.delete(f"/chunks/{chunk_hash}")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def aclose(self) -> None:
        await self._client.aclose()
