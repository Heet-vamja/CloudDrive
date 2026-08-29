# Learning CloudDrive

This is a from-scratch walkthrough of everything in this project: what it does, why it's built
the way it is, and how the pieces fit together. It assumes you can read Python/TypeScript but
haven't necessarily built a distributed storage system, an auth flow, or a Postgres-backed search
feature before. Read it top to bottom once, then use it as a reference.

---

## 1. What this project actually is

CloudDrive is a Google-Drive-style file storage app. You can register, make folders, upload
files (even large ones, resumably), share them via a link, and search for them. The interesting
engineering isn't the CRUD — it's four things:

1. **Files aren't stored whole.** They're split into 4MB pieces ("chunks"), each chunk is stored
   on multiple machines ("storage nodes") for redundancy, and every chunk is checksummed so
   corruption gets caught automatically.
2. **Uploads are resumable.** If your upload dies halfway through a 1GB file, you don't restart
   from zero — the client asks the server "which pieces do you already have?" and only sends
   the rest.
3. **The system tolerates a machine dying.** If one of the three storage nodes goes down, reads
   and writes both keep working using the other two.
4. **Search is actually fast because of a database index, provably** — there's a script that
   proves it with real numbers, not just a claim.

## 2. The tech stack, and why each piece is there

| Piece | What | Why this and not something else |
|---|---|---|
| **FastAPI** | Python web framework for the API | Async-native (important — see §5), automatic OpenAPI docs, Pydantic validation for free |
| **SQLAlchemy 2.0 (async)** | ORM / query builder | Lets you write Python objects instead of raw SQL for 90% of queries, but you can still drop to raw SQL (see the benchmark scripts) when you need to |
| **Alembic** | Database migrations | Every schema change is a numbered, reviewable, revertible file in `api/alembic/versions/` |
| **PostgreSQL** | The database | Because it has `pg_trgm` (fast fuzzy text search) and solid support for arrays/JSON if needed — see §11 |
| **React + TypeScript + Vite** | Frontend | Vite for fast dev reloads; TypeScript so a wrong API shape is a compile error, not a runtime surprise |
| **Tailwind CSS** | Styling | Utility classes directly in JSX — no separate CSS files to keep in sync with components |
| **Docker + docker-compose** | Running everything together | The whole point of the storage-node design is "multiple machines" — containers are the cheap way to simulate that on one laptop |
| **nginx** | Reverse proxy | One entry point (`localhost:8080`) that routes `/api/*` to the backend and everything else to the frontend, so the browser never needs to know there are 6 different processes behind it |

## 3. The system, as a picture

```
                     ┌─────────────┐
   you (browser) ──► │    nginx    │  :8080
                     └──────┬──────┘
                 ┌──────────┴──────────┐
                 ▼                     ▼
          ┌─────────────┐      ┌─────────────┐
          │  frontend   │      │     api     │  :8000
          │ (React/Vite)│      │  (FastAPI)  │
          └─────────────┘      └──────┬──────┘
                          ┌────────────┼────────────┐
                          ▼            ▼             ▼
                   ┌───────────┐┌───────────┐┌───────────┐
                   │storage-   ││storage-   ││storage-   │
                   │node-1     ││node-2     ││node-3     │
                   └───────────┘└───────────┘└───────────┘
                          ▲
                          │
                   ┌─────────────┐
                   │  postgres   │
                   └─────────────┘
```

**Critical rule: only `api` talks to Postgres and to the storage nodes.** The frontend never
calls a storage node directly, and never queries the database. This isn't an accident — it's
what lets `api` enforce "you can only read chunks you have permission for" and "verify every
chunk's checksum before handing it back" in one place instead of scattered across every client.

Every service in this picture is defined in `docker-compose.yml` — open it side-by-side with
this section, it maps 1:1.

## 4. The data model

Six tables matter most (see `api/app/models/`):

- **`users`** — email + bcrypt password hash.
- **`folders`** — has `parent_id` *and* a `path` column like `/folder1-id/folder2-id/`. This is
  called a **materialized path** (§9).
- **`files`** — metadata only (name, size, owner, which folder). No file bytes live here.
- **`chunks`** / **`chunk_locations`** — the actual storage layer. `chunks` is one row per
  distinct chunk (by hash); `chunk_locations` says which storage node(s) hold a copy.
- **`file_chunks`** — the "manifest": for a given file, this is the ordered list of
  `chunk_index → chunk_hash`. To reconstruct a file, you read this table in order and fetch each
  chunk hash's bytes.
- **`upload_session_chunks`** — tracks which chunks of an *in-progress* upload have been
  received, before the file is finalized into `file_chunks`. (§8 explains why this is a separate
  table and not a column on the session.)

If you're trying to understand a feature, start by finding which table(s) it touches — the
models in `api/app/models/` are short and the column names are honest about what they do.

## 5. Deep dive: content-addressed chunked storage

When a file is uploaded, the **client** (not the server!) splits it into 4MB pieces using
`Blob.slice()` in the browser (`frontend/src/features/upload/useResumableUpload.ts`). Each piece
gets hashed with SHA-256, and **the hash becomes the chunk's permanent ID.**

This is called **content addressing**, and it's a genuinely useful trick:

- **The ID doubles as the checksum.** If you ask a storage node for chunk `abc123...` and it
  hands you back bytes that don't hash to `abc123...`, you know instantly something's wrong —
  no separate "checksum" column needed anywhere.
- **Free deduplication.** If two different files happen to share an identical 4MB block (common
  with, say, similar documents or padding), that block is only stored once — the `chunks` table
  has one row per *unique* chunk, with a `ref_count`.

Where to look: `storage-node/app/storage.py` (the storage node's local write/read, keyed by
hash), `storage-node/app/main.py` (the HTTP layer: `PUT/GET/DELETE /chunks/{hash}`).

## 6. Deep dive: replica placement (rendezvous hashing)

Every chunk needs to live on 2 of the 3 storage nodes (`REPLICATION_FACTOR=2`). The question is:
*which* 2? You could pick randomly, or round-robin, but this project uses **rendezvous hashing**
(also called "highest random weight" / HRW), in `api/app/services/placement.py`:

```python
def _rendezvous_score(chunk_hash, node_id):
    return sha256(f"{chunk_hash}:{node_id}")   # a deterministic "score" for this (chunk, node) pair

def rank_nodes_for_chunk(chunk_hash, node_ids):
    return sorted(node_ids, key=lambda n: _rendezvous_score(chunk_hash, n), reverse=True)
```

For a given chunk, every node gets a score, and you take the top N. Two properties make this
better than "pick 2 nodes randomly and remember which":

1. **It's deterministic and stateless.** Given the same chunk hash and the same set of nodes,
   you always get the same ranking — you don't need to look anything up or coordinate with
   anyone to know where a chunk *should* live.
2. **Removing a node barely reshuffles anything.** If `storage-node-2` dies, chunks that weren't
   using it are completely unaffected — only the chunks that *were* ranked to use it need to
   move. (Compare to naive round-robin, where losing a node can shift everything.) This property
   is directly tested in `api/app/tests/test_replication.py::test_rank_survives_node_removal`.

This function is deliberately kept in its own file with zero database or network imports — it's
pure math, so it's trivially unit-testable without spinning up Postgres or a storage node.

The orchestration layer, `api/app/services/replication.py`, uses this ranking to:
- **write a chunk**: rank healthy nodes, send the bytes to the top 2, record the result in
  `chunk_locations` — mark `under_replicated` if fewer than 2 nodes accepted it.
- **read a chunk**: rank the nodes that are known to have this chunk, try them in order, and if
  one returns nothing (node is down) or bytes that fail the SHA-256 check (node's disk is
  corrupted), silently move to the next one. This is the mechanism behind "the app survives a
  node dying" — there's no special "failover" code path, reads just naturally try the next
  candidate.
- **re-replicate**: a background-triggerable job (`POST /admin/re-replicate`) that finds
  `under_replicated` chunks and copies them onto a healthy node to restore full replication —
  this is what runs after you bring a dead node back up.

Node health itself is tracked with a simple polling loop (`main.py`, `_poll_node_health`, every
5 seconds) rather than checked on every single request — that keeps the hot read/write path fast.

## 7. Deep dive: the resumable upload protocol

This is a 4-step conversation between client and server (`api/app/routers/uploads.py`,
`api/app/services/upload_service.py`, and on the client,
`frontend/src/features/upload/useResumableUpload.ts`):

1. **`POST /uploads`** — client says "I want to upload `movie.mp4`, it's 1.2GB". Server computes
   `total_chunks = ceil(size / 4MB)` and creates an `upload_session` row. Returns an `upload_id`.
2. **`PUT /uploads/{id}/chunks/{index}`** — client sends one 4MB chunk at a time (3 in parallel,
   see `MAX_CONCURRENT_CHUNKS` in the hook). The server re-hashes the bytes and compares to the
   client's claimed hash (`X-Chunk-SHA256` header) — catches corruption *in transit*, before it
   ever reaches storage. Then it replicates the chunk (§6) and records it as committed.
3. **`GET /uploads/{id}/status`** — returns which chunk indices are already committed. This is
   the actual "resume" mechanism: if your browser crashes and you reload the page, the client
   re-derives the same chunk boundaries from the file (same file, same 4MB size ⇒ same indices),
   calls `/status`, and only PUTs the indices that aren't already there.
4. **`POST /uploads/{id}/complete`** — once every index is committed, the server builds the
   `files` + `file_chunks` rows (the permanent manifest) and deletes the scratch upload session.

Why chunk on the *client* instead of streaming the whole file to the server and chunking there?
Two reasons: the browser never has to hold the entire file in memory (important for a 2GB file
on a phone), and hashing happens where the bytes originate, so transit corruption is caught
immediately rather than discovered later.

## 8. Case study: a real concurrency bug (and why the fix looks the way it does)

This actually happened while building the project, and it's a good example of a bug class you'll
run into constantly in backend work, so it's worth understanding in detail.

**The original design**: `upload_sessions` had a column `committed_chunk_hashes`, an array like
`[hash0, hash1, None, hash3, ...]`. Committing chunk `i` meant:

```python
committed = list(session.committed_chunk_hashes)  # read the whole array
committed[chunk_index] = server_hash               # mutate your local copy
session.committed_chunk_hashes = committed          # write the whole array back
```

This works fine if chunks are uploaded one at a time. But the browser hook uploads **3 chunks
concurrently** (for speed). Say chunk 5 and chunk 9 are being committed at the same moment:

- Request A reads the array (chunk 5 not yet in it), sets index 5, prepares to write back.
- Request B reads the array (chunk 9 not yet in it either — A hasn't written yet), sets index 9,
  writes back first.
- Request A now writes *its* array back — which still doesn't have chunk 9's update in it,
  because A read the array *before* B wrote. B's update just vanished.

This is called a **lost update** (a classic read-modify-write race). It's insidious because each
individual request looks completely successful (both return `200 OK`) — the bug only shows up
later, at `/complete`, as scattered missing chunk indices, which is exactly the bug report that
led to finding this.

**Why didn't testing catch it earlier?** Every manual/scripted test up to that point uploaded
chunks strictly sequentially (one `curl` at a time). The race needs genuine concurrency to
trigger, and only the real browser UI (with its 3-way parallel upload) produced that.

**The fix** (`api/app/models/upload_session.py`, migration `0005`): instead of one shared array
column, there's now a separate table, `upload_session_chunks`, with one row per committed chunk
— primary key `(upload_id, chunk_index)`. Committing a chunk is now:

```python
INSERT INTO upload_session_chunks (upload_id, chunk_index, chunk_hash) VALUES (...)
ON CONFLICT (upload_id, chunk_index) DO UPDATE SET chunk_hash = EXCLUDED.chunk_hash
```

There is no read step at all — each commit is a single atomic database statement with nothing
shared to race on. Two concurrent commits for *different* chunk indices simply insert two
different rows; they can't collide. (Verified by literally firing 20 chunk uploads at once and
confirming all 20 land — see `infra/` testing notes in the git history if you want the receipts.)

**The general lesson**: when multiple requests might update "the same record" concurrently, ask
whether you actually need a shared mutable field at all. Often (like here) the real requirement
is "N independent facts," and modeling each fact as its own row with a unique key turns a
locking/concurrency problem into something the database's own constraints solve for free.

## 9. Deep dive: folders as a materialized path

A naive folder tree just stores `parent_id`. That's fine for "list direct children" but painful
for "is folder X anywhere inside folder Y?" (needs a recursive query) or "list every file inside
this folder and all its subfolders" (same problem).

This project stores both `parent_id` *and* `path`, e.g. a folder 3 levels deep might have
`path = "/root-id/docs-id/2024-id/"`. This is a **materialized path**. It gives you, in plain SQL:

- **"List everything under folder X"**: `WHERE path LIKE '/root-id/docs-id/%'` — one indexed
  query, no recursion.
- **"Is X an ancestor of Y?"**: check if `Y.path` starts with `X.path` — no query needed at all
  if you already have both rows loaded.

The cost: moving a folder means rewriting the `path` of every descendant (see
`folder_service.move_folder` — it finds all rows whose path starts with the old path and
rewrites the prefix). That's an acceptable tradeoff here because folder moves are rare compared
to folder *listing*, which happens on every page load.

This same trick is reused for **share-link scoping** (§11): "does this share link, which covers
folder X, also cover this file that lives in some subfolder?" is answered the same way — check
if the file's folder's path starts with the shared folder's path.

## 10. Deep dive: authentication

Two kinds of tokens, both JWTs, doing different jobs (`api/app/core/security.py`,
`api/app/services/auth_service.py`):

- **Access token**: short-lived (15 minutes), sent as a normal `Authorization: Bearer ...`
  header, and it's *stateless* — the server can verify it just by checking the signature, no
  database lookup needed. That's why it's short-lived: if it leaks, the damage window is small,
  and there's no way to "revoke" a stateless token before it naturally expires.
- **Refresh token**: long-lived (30 days), and *stateful* — it's stored server-side (as a
  SHA-256 hash, not plaintext, in `refresh_tokens`) so it actually can be revoked (logout does
  exactly this). It's delivered via an **httpOnly cookie**, meaning client-side JavaScript can't
  read it — this limits the damage from an XSS bug, since malicious JS on the page still
  couldn't steal the refresh token.

The frontend never stores the access token anywhere persistent (no `localStorage`) — it lives
only in memory (`frontend/src/api/client.ts`, a module-level variable). On page reload, the app
silently calls `/auth/refresh` (which works because the httpOnly cookie is still there) to get a
fresh access token, without the user re-entering a password.

**Refresh token rotation**: every time `/auth/refresh` is called, the old refresh token is
revoked and a brand new one is issued. This means if a refresh token is ever stolen and used, the
legitimate user's *next* refresh will fail (because their now-revoked token stopped working) —
that's a detectable signal of compromise, not just a security nice-to-have.

## 11. Deep dive: share links & permissions

A share link (`share_links` table) is just: a random token, which resource it points at (a file
or a folder), a role (`viewer` or `editor`), and an optional expiry. Anyone with the link URL can
hit `GET /share/{token}` — **no login required**. The server checks expiry/revocation on every
request (`share_service.resolve_share_link`).

Two deliberate design choices worth understanding:

- **Share routes are separate from the normal authenticated routes.** `/files`, `/folders`,
  `/uploads` all require a JWT and only ever operate on *your own* resources. `/share/{token}/*`
  is a parallel, smaller set of routes (view, download, and — for editors — delete) that check
  the share token instead. This is simpler than trying to make every existing route accept
  *either* a JWT *or* a share token, at the cost of some duplicated download logic.
- **Folder shares cover their entire subtree**, using the materialized-path trick from §9: when
  you're given a share link to a folder, downloading a file three levels deep inside it is
  allowed because the file's folder's `path` starts with the shared folder's `path` — checked in
  `share.py`'s `_file_within_share`.

## 12. Deep dive: search & why it's fast

Two separate techniques, and it matters which problem each one solves:

**Keyset pagination** (`search_service.py`) — instead of `LIMIT 50 OFFSET 5000` (which makes
Postgres scan and discard the first 5000 rows every time), the query is
`WHERE (name, id) > (last_name, last_id) ORDER BY name, id LIMIT 50`. This means "give me the
next 50 after where I left off," which Postgres can satisfy with an index seek — the cost
doesn't grow as you page deeper into a large folder.

**Trigram index** (`gin (name gin_trgm_ops)`, from the `pg_trgm` Postgres extension) — this is
what makes `ILIKE '%something%'` fast. Without it, Postgres has no choice but to check every row
one by one (a "sequential scan") because a substring match can start anywhere in the string, so
a normal B-tree index (which is great for "starts with") doesn't help. `pg_trgm` indexes
overlapping 3-character fragments of each name, so `'%report%'` becomes "find rows containing the
trigram `rep`, `epo`, `por`, `ort`" — an index lookup instead of a full scan.

**Don't just believe the claim — see it proven**: `infra/seed_files.py` bulk-inserts realistic
synthetic data, and `infra/benchmark_search.py` runs the *exact* same query before and after the
index exists, using `EXPLAIN ANALYZE` to show Postgres's actual execution plan changing from
`Seq Scan` to `Bitmap Index Scan on ix_files_name_trgm`. The results are checked into
`infra/benchmark_report.md` — that file is real evidence, not a number someone typed into a
resume.

## 13. The frontend, structurally

`frontend/src/features/` is organized by feature, not by file type — `auth/`, `browser/`,
`upload/`, `share/`, `search/` each contain everything specific to that feature. Shared,
feature-agnostic pieces live in `src/components/ui.tsx` (Button, Modal, Card, etc.) and
`src/api/` (the typed HTTP client).

A few things worth knowing:

- **`api/client.ts`** wraps every request. If a request comes back `401`, it automatically tries
  `/auth/refresh` once and retries the original request — this is why you rarely see "session
  expired" errors even though access tokens only last 15 minutes.
- **Downloads use a blob, not a plain `<a href>`.** A normal link can't attach an
  `Authorization` header, so `api/download.ts` fetches the file with `fetch()` (which *can* carry
  the header), turns the response into a `Blob`, makes a temporary object URL from it, and clicks
  a hidden `<a>` pointing at that URL. This is the standard workaround for "authenticated
  download" in a browser.
- **`useResumableUpload`** is a custom React hook, not a component — it's pure upload logic
  (chunking, hashing, concurrency, progress state) with no rendering, so any component can use it
  by calling `upload(file, folderId)` and reading back `progress`.

## 14. Docker & nginx, and a gotcha worth remembering

`docker-compose.yml` defines 7 services (§3). Two nginx details are worth internalizing because
they're the kind of thing that silently breaks things:

- **Only `api` has an internal port `8000`; the three storage nodes also listen on `8000`
  *inside their own containers*** — they just get mapped to different *host* ports (8001/8002/
  8003) for your own debugging convenience. Inside the Docker network, `api` reaches them at
  `http://storage-node-1:8000`, `http://storage-node-2:8000`, etc.
- **A trailing slash on an nginx `location` changes matching behavior in a surprising way.**
  This project briefly had `location /api/uploads/ { ... }` alongside `location /api/ { ... }`,
  intending the more specific block to apply extra rules just for uploads. But a request to the
  *exact* path `/api/uploads` (no trailing slash — which is what `POST /uploads` actually is)
  doesn't match a location that requires a trailing slash, and nginx's own directory-redirect
  behavior kicks in and 301-redirects it to add the slash — breaking the request entirely
  instead of proxying it. The fix was to not special-case that path at all and just use one
  `client_max_body_size` for everything. If you ever add a new nginx location block, test the
  *exact* base path with no trailing content, not just subpaths.

## 15. How to actually run and poke at this yourself

```bash
cp .env.example .env
docker compose up --build          # first run: builds everything, starts 7 containers
docker compose exec api alembic upgrade head   # create the database schema
```

Then open http://localhost:8080. To watch what's happening under the hood:

```bash
docker compose logs -f api                     # API request logs
docker compose exec postgres psql -U clouddrive -d clouddrive   # poke the database directly
```

To see the failure-tolerance behavior with your own eyes:

```bash
docker compose stop storage-node-2   # kill a node
# ...upload/download a file through the UI — it still works
docker compose start storage-node-2  # bring it back
curl -X POST http://localhost:8080/api/admin/re-replicate -H "Authorization: Bearer <token>"
```

or just run the scripted version: `./infra/failover_demo.sh <access_token>`.

## 16. Glossary

- **Chunk**: a fixed-size (4MB) piece of a file.
- **Content addressing**: naming data by the hash of its own contents, so the name doubles as an
  integrity check.
- **Replica / replication factor**: a copy of a chunk on a given node; "replication factor 2"
  means every chunk is kept on 2 nodes.
- **Rendezvous hashing (HRW)**: a way to deterministically pick which nodes should hold a piece
  of data, without any central coordinator, that minimizes reshuffling when nodes come and go.
- **Materialized path**: storing a node's full ancestry as a string on the row itself, trading
  cheaper moves for much cheaper subtree queries.
- **Keyset pagination** (a.k.a. "seek pagination"): paging through results using "give me rows
  after this specific row" instead of "skip N rows," which stays fast at any page depth.
- **Lost update**: a race condition where two concurrent read-modify-write operations on the same
  data cause one update to silently overwrite the other.
- **JWT (JSON Web Token)**: a signed token that carries claims (like "this is user X, expires at
  time Y") that can be verified without a database lookup.
- **httpOnly cookie**: a cookie that's invisible to JavaScript running on the page, used
  specifically so an XSS bug can't steal it.
