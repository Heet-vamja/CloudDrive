# CloudDrive

A Google-Drive-style cloud file storage & sharing platform, built to demonstrate:

- Resumable chunked uploads (up to 2GB) with folder hierarchy, JWT auth (access + refresh), and shareable permission-based links (viewer/editor, optional expiry).
- A chunked storage backend that splits files into 4MB blocks, replicates each chunk across 2 of 3 storage-node containers, and stays available through a simulated single-node failure.
- Checksum-based integrity verification on every chunk read, with automatic fallback to a healthy replica on corruption.
- An indexed search/listing view with a real, reproducible before/after benchmark.

## Running locally

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:8080
- API docs: http://localhost:8080/api/docs

## Demos

- **Failover**: `./infra/failover_demo.sh <access_token>` — uploads a file, kills a storage-node
  container, shows a download and a fresh upload both still succeed, restarts the node, and
  triggers re-replication.
- **Search benchmark**: `python infra/seed_files.py --count 15000` to seed synthetic files,
  `python infra/benchmark_search.py --phase before`, then `alembic upgrade head` to add the
  indexes, then `python infra/benchmark_search.py --phase after`. Results (including
  `EXPLAIN ANALYZE` output) are written to `infra/benchmark_report.md`.

  Measured locally against 15,000 seeded files: the `ILIKE` filename search went from a mean
  of **3.4ms** (sequential scan) to **0.2ms** (trigram GIN index scan) — see
  `infra/benchmark_report.md` for the full report and query plans. That's the real, checked-in
  evidence for the indexing work; the specific numbers will vary with dataset size and hardware.

## Architecture

See the plan this was built from for the full design (chunking scheme, rendezvous-hash
replica placement, resumable upload protocol, materialized-path folders, share-link
permission model, and search indexing strategy).
