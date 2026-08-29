from __future__ import annotations

import uuid

from pydantic import BaseModel


class CreateUploadRequest(BaseModel):
    filename: str
    size_bytes: int
    mime_type: str = "application/octet-stream"
    folder_id: uuid.UUID | None = None


class CreateUploadResponse(BaseModel):
    upload_id: uuid.UUID
    total_chunks: int
    chunk_size_bytes: int


class UploadStatusResponse(BaseModel):
    upload_id: uuid.UUID
    total_chunks: int
    committed_chunk_indices: list[int]


class ChunkCommitResponse(BaseModel):
    chunk_index: int
    chunk_hash: str


class CompleteUploadResponse(BaseModel):
    file_id: uuid.UUID
    name: str
    size_bytes: int
    status: str
