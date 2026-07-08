-- Collaborative Workspace — SQLite schema
-- One file, no ORM. FTS5 (stdlib) powers search. Every domain row is scoped by workspace_id.

PRAGMA foreign_keys = ON;

-- Users (stubbed auth — no passwords; the frontend picks a user via X-User-Id header)
CREATE TABLE IF NOT EXISTS users (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workspaces (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  created_at TEXT NOT NULL
);

-- Workspace membership = the tenancy boundary. RBAC is just owner|member for now.
CREATE TABLE IF NOT EXISTS memberships (
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id      TEXT NOT NULL REFERENCES users(id)      ON DELETE CASCADE,
  role         TEXT NOT NULL DEFAULT 'member',
  created_at   TEXT NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);

-- Uploaded documents. status: uploaded -> extracting -> indexed | failed
CREATE TABLE IF NOT EXISTS documents (
  id           TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  filename     TEXT NOT NULL,
  content_type TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'uploaded',   -- uploaded -> extracting -> indexed | failed
  error        TEXT,
  uploaded_by  TEXT NOT NULL REFERENCES users(id),
  created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_workspace ON documents(workspace_id);

-- Extracted, chunked text. Source of truth (ordered access for the agent's map-reduce).
CREATE TABLE IF NOT EXISTS chunks (
  id           TEXT PRIMARY KEY,
  document_id  TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  workspace_id TEXT NOT NULL,
  ordinal      INTEGER NOT NULL,       -- order within the document
  location     TEXT,                   -- human citation, e.g. "p.3", "slide 5", "Sheet1"
  text         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);

-- Search mirror. Standalone FTS5 (no external-content triggers to keep in sync).
-- Filter columns are UNINDEXED so `MATCH ... AND workspace_id = ?` scopes cheaply at this scale.
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  chunk_id     UNINDEXED,
  document_id  UNINDEXED,
  workspace_id UNINDEXED,
  location     UNINDEXED,
  text
);

-- Chat history, per workspace. user_id is NULL for assistant turns.
CREATE TABLE IF NOT EXISTS messages (
  id           TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id      TEXT REFERENCES users(id),
  role         TEXT NOT NULL,          -- 'user' | 'assistant'
  content      TEXT NOT NULL,
  created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_workspace ON messages(workspace_id, created_at);

-- Agent runs that produce a report. status: queued -> running -> done | failed
CREATE TABLE IF NOT EXISTS agent_runs (
  id           TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  status       TEXT NOT NULL DEFAULT 'queued',
  triggered_by TEXT NOT NULL REFERENCES users(id),
  report       TEXT,
  error        TEXT,
  created_at   TEXT NOT NULL,
  updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_runs_workspace ON agent_runs(workspace_id, created_at);
