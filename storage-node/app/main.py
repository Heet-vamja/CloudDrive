import os

from fastapi import FastAPI, HTTPException, Request, Response

from app.storage import chunk_exists, compute_hash, delete_chunk, read_chunk, write_chunk

NODE_ID = os.environ.get("NODE_ID", "storage-node")

app = FastAPI(title=f"CloudDrive Storage Node ({NODE_ID})")


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "node_id": NODE_ID}


@app.put("/chunks/{chunk_hash}")
async def put_chunk(chunk_hash: str, request: Request):
    data = await request.body()
    actual_hash = compute_hash(data)
    if actual_hash != chunk_hash:
        raise HTTPException(status_code=409, detail="chunk hash mismatch")
    write_chunk(chunk_hash, data)
    return {"chunk_hash": chunk_hash, "size_bytes": len(data), "node_id": NODE_ID}


@app.get("/chunks/{chunk_hash}")
async def get_chunk(chunk_hash: str):
    data = read_chunk(chunk_hash)
    if data is None:
        raise HTTPException(status_code=404, detail="chunk not found")
    actual_hash = compute_hash(data)
    if actual_hash != chunk_hash:
        # on-disk corruption: report as not-found so the caller falls back to another replica
        raise HTTPException(status_code=422, detail="chunk failed integrity check on this node")
    return Response(content=data, media_type="application/octet-stream")


@app.head("/chunks/{chunk_hash}")
async def head_chunk(chunk_hash: str):
    if not chunk_exists(chunk_hash):
        raise HTTPException(status_code=404, detail="chunk not found")
    return Response(status_code=200)


@app.delete("/chunks/{chunk_hash}")
async def delete_chunk_endpoint(chunk_hash: str):
    if not delete_chunk(chunk_hash):
        raise HTTPException(status_code=404, detail="chunk not found")
    return {"deleted": True}
