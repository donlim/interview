# Collaborative Workspace

Build a workspace where users upload documents (PDF, PPTX, XLSX), chat with
them, run agents against them, and produce reports. Multiple users can
collaborate in the same workspace.

## Core requirements

- Upload PDFs, PowerPoints, and Excel files to a workspace
- Extract content from uploads to enable search over documents
- Chat interface where users ask questions against one or more documents
- Ability to trigger an agent run that produces a report from workspace
  documents
- Multiple users can be members of a workspace and see each other's
  uploads/chats

## What we're evaluating

Use whatever coding agent you'd like (Claude Code, Cursor, etc.) — we care
about the judgment behind what you build, not whether you typed every line
by hand. Be ready to explain what you built, where you trusted the agent,
and where you overrode it. There's no single correct architecture; make
reasonable tradeoffs and be ready to defend them, including how the design
would change under load (100k users, 5GB files, concurrent uploads, live
collaboration, one workspace with a million documents).

## Structure

```
/frontend       # UI: upload flow, chat, loading/error states
/backend        # API, background jobs, schema
/infra
  architecture.md   # describe your infra choices (no IaC needed)
```

`infra/architecture.md` should describe, in prose/diagrams: hosting,
storage, background job/queue setup, database choice, and how you'd
sandbox any code execution (e.g. agent-generated Python) — containers,
resource limits, network isolation, cleanup. No Terraform required, just
the reasoning.

## Not in scope

- Auth/SSO polish (a stubbed login is fine)
- Production-grade CI/CD
- Algorithmic puzzle-solving — this is a product-building exercise

## Running locally

Requires Python 3.9+ and Node 18+. One command sets everything up and runs both
servers:

```
./dev.sh
```

Then open http://localhost:5173. First run creates the Python venv, installs
deps, and `npm install`s the frontend, so give it a minute.

Or run the two halves separately:

```
# backend  -> http://localhost:8000
cd backend && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
./.venv/bin/python -m uvicorn app.main:app --port 8000

# frontend -> http://localhost:5173  (proxies /api to the backend)
cd frontend && npm install && npm run dev
```

### What works today

- **Stubbed auth**: pick a user from the top-right switcher (seeded: Ada, Grace,
  Alan). Open a second browser tab as a different user to see shared state.
- **Workspaces + membership**: create a workspace (creator = owner); add other
  users as members from the Members panel. Every route is membership-scoped, and
  members see each other's uploads and chats. Switch the "Acting as" user (or open
  a second tab) to see it from another member's view.
- **Upload + ingestion**: upload a PDF / PPTX / XLSX. It extracts, chunks, and
  indexes synchronously (small files), ending at `indexed` or `failed`.
- **Search**: keyword search across a workspace's indexed documents, with
  citation anchors (`p.3`, `slide 5`, sheet name).
- **Chat**: ask questions against the workspace's documents. Tick specific
  documents to scope the chat to them (one or more); answers come back with
  `[n]` citations labeled by **document name + location**.
- **Agent report**: one click generates a markdown report summarizing the
  workspace's documents.

### The Anthropic key (optional)

Chat and the agent report run on a **stub LLM** with no key — enough to see the
full loop. For real answers, put your key in `backend/.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
```

`backend/.env` is gitignored, so the key is never committed. With no key set, the
app automatically falls back to the stub (`backend/core/llm.py`).

### Layout

```
frontend/   React + Vite (TypeScript) — upload, search, chat, agent report
backend/    FastAPI + SQLite
  app/         routes, stubbed auth, schema
  core/        retriever (FTS5 search) + llm (Anthropic / stub)
  ingestion/   PDF/PPTX/XLSX extractors + chunker
  db/schema.sql
infra/       architecture.md — TODO
```

This is a deliberately minimal POC: synchronous ingestion, SQLite + FTS5, no
object store, no background queue, no code-execution sandbox. Those are the
things you'd add under real load — that reasoning belongs in
`infra/architecture.md` (not yet written).
