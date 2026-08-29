from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class FolderCreateRequest(BaseModel):
    name: str
    parent_id: uuid.UUID | None = None


class FolderRenameRequest(BaseModel):
    name: str


class FolderMoveRequest(BaseModel):
    parent_id: uuid.UUID | None = None


class FolderResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    path: str
    depth: int
    created_at: datetime

    model_config = {"from_attributes": True}
