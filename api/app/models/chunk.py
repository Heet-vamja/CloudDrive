from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Chunk(Base):
    """Dedup bookkeeping: one row per distinct chunk content across the whole system."""

    __tablename__ = "chunks"

    chunk_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ref_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
