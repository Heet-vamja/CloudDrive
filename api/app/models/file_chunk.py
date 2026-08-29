import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class FileChunk(Base):
    """The manifest: ordered mapping of a file's chunk_index -> chunk_hash."""

    __tablename__ = "file_chunks"

    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("files.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    chunk_hash: Mapped[str] = mapped_column(String(64), ForeignKey("chunks.chunk_hash"), nullable=False, index=True)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False)
