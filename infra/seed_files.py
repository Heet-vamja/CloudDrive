"""Bulk-seed synthetic `files` rows for the search/listing benchmark.

Bypasses the ORM/API entirely and uses asyncpg COPY for speed, since inserting
10k-50k rows through SQLAlchemy's ORM would dominate the seeding time itself.

Usage:
    DATABASE_URL=postgresql://user@localhost:5432/clouddrive \
    python infra/seed_files.py --owner-email bench@example.com --count 10000
"""

import argparse
import asyncio
import io
import os
import random
import uuid

import asyncpg
from faker import Faker

fake = Faker()

EXTENSIONS = ["pdf", "docx", "xlsx", "png", "jpg", "mp4", "txt", "csv", "zip", "pptx"]


async def get_or_create_owner(conn: asyncpg.Connection, email: str) -> uuid.UUID:
    row = await conn.fetchrow("SELECT id FROM users WHERE email = $1", email)
    if row:
        return row["id"]
    user_id = uuid.uuid4()
    # bcrypt hash of a throwaway password; this account is for benchmarking only
    await conn.execute(
        "INSERT INTO users (id, email, password_hash) VALUES ($1, $2, $3)",
        user_id,
        email,
        "$2b$12$KIXQ8n1s0i5c5b1c5b1c5eK9m0i5c5b1c5b1c5b1c5b1c5b1c5b1c5",
    )
    return user_id


def _random_filename() -> str:
    words = "-".join(fake.words(nb=random.randint(1, 4)))
    return f"{words}.{random.choice(EXTENSIONS)}"


async def seed(database_url: str, owner_email: str, count: int, batch_size: int = 5000) -> None:
    conn = await asyncpg.connect(database_url)
    try:
        owner_id = await get_or_create_owner(conn, owner_email)
        print(f"seeding {count} files for owner {owner_email} ({owner_id})")

        inserted = 0
        while inserted < count:
            n = min(batch_size, count - inserted)
            text_buf = io.StringIO()
            for _ in range(n):
                file_id = uuid.uuid4()
                name = _random_filename()
                size = random.randint(1024, 500 * 1024 * 1024)
                text_buf.write(f"{file_id}\t{owner_id}\t\\N\t{name}\t{size}\tapplication/octet-stream\tready\n")
            buf = io.BytesIO(text_buf.getvalue().encode())
            await conn.copy_to_table(
                "files",
                source=buf,
                columns=["id", "owner_id", "folder_id", "name", "size_bytes", "mime_type", "status"],
                format="text",
            )
            inserted += n
            print(f"  inserted {inserted}/{count}")

        print("done.")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-email", default="bench@example.com")
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL_SYNC") or os.environ.get("DATABASE_URL"))
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit("set DATABASE_URL (postgresql://... , not the +asyncpg SQLAlchemy form) or pass --database-url")

    database_url = args.database_url.replace("postgresql+asyncpg://", "postgresql://")
    asyncio.run(seed(database_url, args.owner_email, args.count))


if __name__ == "__main__":
    main()
