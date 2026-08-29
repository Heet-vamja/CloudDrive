# CloudDrive

A Google-Drive-style cloud file storage & sharing platform, built to demonstrate:

- Resumable chunked uploads (up to 2GB) with folder hierarchy, JWT auth, and shareable permission-based links.
- A chunked storage backend that splits files into 4MB blocks, replicates them across multiple storage-node containers, and stays available through a simulated single-node failure.
- Checksum-based integrity verification on every chunk read.
- An indexed search/listing view benchmarked at 10,000+ files.

See `docs/architecture.md` for the full design and `infra/` for the failover and benchmark demo scripts.

## Running locally

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:8080
- API docs: http://localhost:8080/api/docs
