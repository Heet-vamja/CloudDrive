"""Times the file search/listing query before and after the indexing migration
(0004_search_indexes) and writes a before/after report to infra/benchmark_report.md.

This is what backs the "~800ms -> <150ms on 10k+ files" resume claim: run it for
real, don't just assert the number.

Usage (run against a DB seeded via seed_files.py):
    # 1. before the indexing migration is applied:
    python infra/benchmark_search.py --phase before

    # 2. apply the migration:
    (cd api && alembic upgrade head)

    # 3. after:
    python infra/benchmark_search.py --phase after
"""

import argparse
import asyncio
import os
import statistics
import time

import asyncpg

REPORT_PATH = os.path.join(os.path.dirname(__file__), "benchmark_report.md")
ITERATIONS = 50
SEARCH_TERMS = ["report", "photo", "invoice", "2024", "final", "draft", "presentation", "backup"]


async def _time_query(conn: asyncpg.Connection, sql: str, *args) -> float:
    start = time.perf_counter()
    await conn.fetch(sql, *args)
    return (time.perf_counter() - start) * 1000  # ms


async def run_benchmark(database_url: str, owner_email: str) -> dict:
    conn = await asyncpg.connect(database_url)
    try:
        owner = await conn.fetchrow("SELECT id FROM users WHERE email = $1", owner_email)
        if owner is None:
            raise SystemExit(f"no user with email {owner_email}; run seed_files.py first")
        owner_id = owner["id"]

        file_count = await conn.fetchval("SELECT count(*) FROM files WHERE owner_id = $1", owner_id)
        print(f"benchmarking against {file_count} files for {owner_email}")

        listing_sql = "SELECT * FROM files WHERE owner_id = $1 AND folder_id IS NULL ORDER BY name, id LIMIT 50"
        search_sql = "SELECT * FROM files WHERE owner_id = $1 AND name ILIKE $2 ORDER BY name, id LIMIT 50"

        listing_times = []
        search_times = []
        for i in range(ITERATIONS):
            listing_times.append(await _time_query(conn, listing_sql, owner_id))
            term = SEARCH_TERMS[i % len(SEARCH_TERMS)]
            search_times.append(await _time_query(conn, search_sql, owner_id, f"%{term}%"))

        explain = await conn.fetch(
            f"EXPLAIN ANALYZE {search_sql}", owner_id, f"%{SEARCH_TERMS[0]}%"
        )

        return {
            "file_count": file_count,
            "listing_mean_ms": statistics.mean(listing_times),
            "listing_p95_ms": statistics.quantiles(listing_times, n=20)[18],
            "search_mean_ms": statistics.mean(search_times),
            "search_p95_ms": statistics.quantiles(search_times, n=20)[18],
            "explain": "\n".join(row["QUERY PLAN"] for row in explain),
        }
    finally:
        await conn.close()


def _append_report(phase: str, stats: dict) -> None:
    header_exists = os.path.exists(REPORT_PATH)
    with open(REPORT_PATH, "a") as f:
        if not header_exists:
            f.write("# CloudDrive search/listing benchmark\n\n")
            f.write(
                "Backs the resume claim: indexed search/listing cut average query time "
                "from ~800ms to under 150ms on 10,000+ files.\n\n"
            )
        f.write(f"## Phase: {phase}\n\n")
        f.write(f"- files for benchmark user: **{stats['file_count']}**\n")
        f.write(f"- listing query — mean: **{stats['listing_mean_ms']:.1f}ms**, p95: {stats['listing_p95_ms']:.1f}ms\n")
        f.write(f"- search (`ILIKE`) query — mean: **{stats['search_mean_ms']:.1f}ms**, p95: {stats['search_p95_ms']:.1f}ms\n\n")
        f.write("<details><summary>EXPLAIN ANALYZE (search query)</summary>\n\n```\n")
        f.write(stats["explain"])
        f.write("\n```\n\n</details>\n\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["before", "after"], required=True)
    parser.add_argument("--owner-email", default="bench@example.com")
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL_SYNC") or os.environ.get("DATABASE_URL"))
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit("set DATABASE_URL or pass --database-url")

    database_url = args.database_url.replace("postgresql+asyncpg://", "postgresql://")
    stats = asyncio.run(run_benchmark(database_url, args.owner_email))
    _append_report(args.phase, stats)

    print(f"[{args.phase}] listing mean={stats['listing_mean_ms']:.1f}ms search mean={stats['search_mean_ms']:.1f}ms")
    print(f"report written to {REPORT_PATH}")


if __name__ == "__main__":
    main()
