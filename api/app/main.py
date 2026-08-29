from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, folders

app = FastAPI(title="CloudDrive API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(folders.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
