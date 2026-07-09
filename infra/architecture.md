# Architecture

A deliberately small POC, with the seams noted for where each choice changes
under real load. Everything runs locally in one process today.

```
Browser (React/Vite)
      │  /api  (same origin)
      ▼
FastAPI  ── ingestion (extract → chunk) ──┐
      │                                    ▼
      └──────────────► SQLite  (documents, chunks, FTS5, messages, agent_runs)
                          ▲
              Anthropic API (chat + agent report)
```

## Hosting
- **POC:** one FastAPI process (`uvicorn`) serving the API and the built React
  bundle; frontend dev server (Vite) in development. Runs on a laptop.
- **At scale:** containerize the API, run several stateless replicas behind a
  load balancer, autoscale on CPU/RTT. Frontend on a CDN/static host.

## Storage
- **POC:** files are parsed on upload and **not retained** — we keep only the
  extracted text (chunks) in SQLite. Small files (MB), so no streaming.
- **At scale:** upload straight to object storage (GCS/S3) with presigned
  multipart URLs so 5GB files never pass through the API; store only the object
  key + metadata in the DB.

## Database
- **POC:** **SQLite** with **FTS5** for keyword search. One file, zero services,
  transactional consistency between documents, chunks, membership, and messages.
- **At scale:** **Postgres** (connection pooling, read replicas). Retrieval moves
  to `pgvector` (or a dedicated vector store like Qdrant) for semantic search,
  with per-workspace namespaces once a single workspace holds ~1M docs.

## Background jobs / queue
- **POC:** ingestion is **synchronous** in the request (files are small), so a
  document is `indexed` by the time upload returns. No queue.
- **At scale:** push extraction and agent runs onto a **queue** (Celery/RQ +
  Redis, or a durable workflow engine like Temporal for multi-step agent runs)
  with autoscaling workers and per-document status tracking. Live collaboration
  fans out workspace events over Redis pub/sub → SSE/WebSocket.

## Sandboxing agent-generated code
- **POC:** the agent **does not execute code** — it summarizes retrieved
  document text into a report, so there is no untrusted-code surface.
- **At scale (design):** if the agent runs generated Python, execute each run in
  an ephemeral, isolated container:
  - **Container + kernel isolation:** gVisor or Firecracker microVM, non-root.
  - **Resource limits:** CPU/memory caps and a hard wall-clock timeout; killed on
    breach.
  - **Network isolation:** no outbound network by default; inputs staged in, only
    the report/artifact copied out.
  - **Cleanup:** container is destroyed after the run (or timeout); nothing
    persists between runs.

## Auth
Stubbed (per the brief) via an `X-User-Id` header. **Membership is real** —
every route is scoped to workspace membership. In production this becomes real
sessions/SSO, with the same workspace-scoped authorization checks unchanged.
