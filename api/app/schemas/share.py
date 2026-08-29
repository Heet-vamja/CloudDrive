from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.share_link import ResourceType, ShareRole


class CreateShareLinkRequest(BaseModel):
    resource_type: ResourceType
    resource_id: uuid.UUID
    role: ShareRole = ShareRole.viewer
    expires_at: datetime | None = None


class ShareLinkResponse(BaseModel):
    id: uuid.UUID
    token: str
    resource_type: ResourceType
    resource_id: uuid.UUID
    role: ShareRole
    expires_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SharedFileResponse(BaseModel):
    id: uuid.UUID
    name: str
    size_bytes: int
    mime_type: str

    model_config = {"from_attributes": True}


class SharedFolderResponse(BaseModel):
    id: uuid.UUID
    name: str

    model_config = {"from_attributes": True}


class SharedResourceResponse(BaseModel):
    role: ShareRole
    resource_type: ResourceType
    file: SharedFileResponse | None = None
    folder: SharedFolderResponse | None = None
    files: list[SharedFileResponse] = []
    subfolders: list[SharedFolderResponse] = []
