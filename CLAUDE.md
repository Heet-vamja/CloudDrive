# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

CloudDrive is a Google-Drive-style file storage/sharing platform: chunked resumable uploads (up to 2GB), a replicated multi-node storage backend with checksum verification, folder hierarchy, JWT auth, permission-based share links, and indexed search. Stack: FastAPI + SQLAlchemy(async) + Postgres for the API, three identical FastAPI "storage-node" services as the chunk store, React + TS + Vite + Tailwind for the frontend, nginx as the reverse proxy, all wired via `docker-compose.yml`.

## Commands

Run everything:
```bash
cp .env.example .env        # first time only
docker compose up --build
```
- Frontend (via nginx): http://localhost:8080
- API docs: http://localhost:8080/api/docs
- Direct API: http://localhost:8000, storage nodes: 8001/8002/8003, Postgres: 5432

Database migrations (run inside the `api` container, or locally with `DATABASE_URL` pointed at Postgres):
```bash
docker compose exec api alembic upgrade head
docker compose exec api alembic revision -m "description"   # new migration, write it by hand (see api/alembic/versions/*)
```

API tests:
```bash
cd api && pip install -r requirements.txt
pytest app/tests/                       # all tests
pytest app/tests/test_replication.py -v # single file
```
Tests are pure/unit-level only (JWT create/verify/expiry, password hashing, rendezvous-hash placement) — no DB fixtures exist yet. `app/services/placement.py` is intentionally free of model/DB imports so it can be tested without a database.

Frontend:
```bash
cd frontend && npm install
npm run dev      # vite dev server; proxies /api to VITE_API_PROXY_TARGET (default localhost:8000) when run standalone
npm run build     # tsc -b && vite build — treat tsc failures as real errors, not noise
```
No lint config is set up on either side yet.

Rebuild a single service after code changes (faster than a full `up --build`):
```bash
docker compose up -d --build api        # or frontend / storage-node-1 / etc.
```

Demo/verification scripts (see README.md for the full walkthrough):
```bash
./infra/failover_demo.sh <access_token>                 # kill a storage node, prove read/write survive, re-replicate
python infra/seed_files.py --count 15000                # bulk-seed files for the search benchmark
python infra/benchmark_search.py --phase before|after   # times listing/search before/after the indexing migration, appends to infra/benchmark_report.md
```

## Architecture

**Services** (`docker-compose.yml`): `nginx` fronts everything — `/api/*` → `api:8000` (prefix stripped), everything else → `frontend:5173`. `api` is the only service that talks to Postgres and to the storage nodes; the frontend never calls storage nodes directly. `storage-node-1/2/3` are dumb content-addressed chunk stores (`storage-node/app/`) — `PUT/GET/HEAD/DELETE /chunks/{sha256}`, plus `/healthz`. All three run the identical image; they're distinguished by the `NODE_ID` env var and, in `app/config.py`'s `storage_node_ids`, by the `host:port` netloc of their configured URL (not just hostname — this matters for running multiple nodes on `localhost` at different ports outside Docker).

**Chunking & replication** (`api/app/services/replication.py`, `placement.py`): files are split into 4MiB (`CHUNK_SIZE_BYTES`) chunks, content-addressed by SHA-256 (the hash *is* the ID *is* the integrity checksum — no separate checksum column). `placement.py` holds pure rendezvous/HRW hashing with zero DB/model imports, deliberately kept unit-testable in isolation. `replication.py` uses it to rank healthy nodes per chunk, fans writes out to `REPLICATION_FACTOR` (default 2) of them, and on read tries replicas in rank order, falling back past any that are unreachable or fail their checksum. Node health is polled every 5s in the background (`main.py` lifespan) and cached, not checked per-request. Chunks that couldn't reach full replication are flagged `under_replicated` in `chunk_locations` and can be healed via `POST /admin/re-replicate`.

**Resumable upload** (`upload_service.py`, `routers/uploads.py`): `POST /uploads` creates a session sized into `total_chunks`; each chunk is `PUT /uploads/{id}/chunks/{index}` with an `X-Chunk-SHA256` header the server re-verifies; `GET /uploads/{id}/status` returns already-committed indices so a client only re-sends what's missing; `POST /uploads/{id}/complete` assembles the `files`/`file_chunks` manifest once all chunks are in. Committed chunks are tracked in a dedicated `upload_session_chunks` table (upload_id, chunk_index) → chunk_hash, written via an atomic `INSERT ... ON CONFLICT DO UPDATE` — **not** a shared array/JSON column. That used to be a JSON array on `upload_sessions` with a read-modify-write per commit, which lost updates under real concurrent chunk uploads (the browser fires several PUTs in parallel); if you're touching this path, keep commits as independent per-row upserts, not shared-state mutations.

**Folders**: materialized path (`folders.path`, `parent_id`, `depth`), not adjacency-list or closure table — gives O(1) ancestor checks and cheap subtree queries (`path LIKE '/x/%'`) at the cost of rewriting descendants' paths on move (`folder_service.move_folder`).

**Auth**: JWT access tokens (15min, HS256) + refresh tokens (30d, stored server-side as a SHA-256 hash in `refresh_tokens`, rotated on every use). Refresh token travels as an httpOnly cookie scoped to path `/api/auth` — that path assumes nginx's `/api` prefix, so testing the API directly (bypassing nginx) means the cookie won't be sent; use the bearer access token directly in that case.

**Share links** (`share_service.py`, `routers/share.py`): a `share_links` row carries a random token, `resource_type` (file/folder), `role` (viewer/editor), optional `expires_at`. Public `/share/{token}` routes are separate from the authenticated `/files`, `/folders`, `/uploads` routes (no unified permission-checking dependency across both — a deliberate scope tradeoff, not an oversight). Folder shares cover descendants via the same materialized-path prefix check as folders use internally.

**Search** (`search_service.py`, migration `0004`): keyset pagination (`WHERE (name, id) > (?, ?) ORDER BY name, id`, no `OFFSET`) plus a `pg_trgm` GIN index on `files.name` for fast `ILIKE '%term%'`. `infra/seed_files.py` and `infra/benchmark_search.py` exist specifically to produce real, reproducible before/after evidence for this rather than an asserted number — re-run them after any change to the search query shape or indexes.

**Nginx gotcha**: don't add a location block with a trailing slash (e.g. `location /api/uploads/`) alongside a less-specific one — nginx will 301-redirect any request to the bare path without the trailing slash (e.g. `POST /api/uploads`) instead of proxying it. `nginx/nginx.conf` uses one `location /api/` block with a single global `client_max_body_size` for exactly this reason.

## Environment

Config is all env vars via `.env` (see `.env.example`), read through `api/app/config.py`'s `Settings` (pydantic-settings). Key ones: `STORAGE_NODES` (comma-separated URLs), `REPLICATION_FACTOR`, `CHUNK_SIZE_BYTES`, `MAX_FILE_SIZE_BYTES`, `JWT_SECRET`.
