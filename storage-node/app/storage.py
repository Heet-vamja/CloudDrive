import hashlib
import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))


def _chunk_path(chunk_hash: str) -> Path:
    # two-level fan-out so no single directory holds too many files
    return DATA_DIR / chunk_hash[:2] / chunk_hash[2:4] / chunk_hash


def write_chunk(chunk_hash: str, data: bytes) -> None:
    path = _chunk_path(chunk_hash)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_bytes(data)
    tmp_path.rename(path)


def read_chunk(chunk_hash: str) -> bytes | None:
    path = _chunk_path(chunk_hash)
    if not path.exists():
        return None
    return path.read_bytes()


def delete_chunk(chunk_hash: str) -> bool:
    path = _chunk_path(chunk_hash)
    if not path.exists():
        return False
    path.unlink()
    return True


def chunk_exists(chunk_hash: str) -> bool:
    return _chunk_path(chunk_hash).exists()


def compute_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
