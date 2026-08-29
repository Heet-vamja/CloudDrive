from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ChunkLocationStatus(str, enum.Enum):
    committed = "committed"
    under_replicated = "under_replicated"


class ChunkLocation(Base):
    """Which storage node holds a given chunk, and whether it's fully replicated."""

    __tablename__ = "chunk_locations"

    chunk_hash: Mapped[str] = mapped_column(String(64), ForeignKey("chunks.chunk_hash"), primary_key=True)
    node_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[ChunkLocationStatus] = mapped_column(
        Enum(ChunkLocationStatus), nullable=False, default=ChunkLocationStatus.committed
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
