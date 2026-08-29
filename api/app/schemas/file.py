from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class FileResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    folder_id: uuid.UUID | None
    name: str
    size_bytes: int
    mime_type: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
