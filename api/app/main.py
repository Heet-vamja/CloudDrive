import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import admin, auth, downloads, files, folders, search, share, uploads
from app.services.replication import registry

HEALTH_POLL_INTERVAL_SECONDS = 5


async def _poll_node_health() -> None:
    while True:
        await registry.refresh_health()
        await asyncio.sleep(HEALTH_POLL_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await registry.refresh_health()
    poll_task = asyncio.create_task(_poll_node_health())
    try:
        yield
    finally:
        poll_task.cancel()
        await registry.aclose()


app = FastAPI(title="CloudDrive API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(folders.router)
app.include_router(uploads.router)
app.include_router(files.router)
app.include_router(downloads.router)
app.include_router(admin.router)
app.include_router(share.router)
app.include_router(search.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
