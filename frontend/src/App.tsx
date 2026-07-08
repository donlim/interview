import { useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  setCurrentUser,
  type User,
  type Workspace,
  type Member,
  type Doc,
  type SearchHit,
  type ChatMessage,
  type DocContent,
} from "./api";

const STATUS_LABEL: Record<string, string> = {
  uploaded: "queued",
  extracting: "extracting…",
  indexed: "indexed",
  failed: "failed",
};

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function formatTime(iso?: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d.getTime())
    ? ""
    : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatWhen(iso?: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d.getTime())
    ? ""
    : d.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

// Render text with the search term's word tokens wrapped in <mark>.
function Highlight({ text, term }: { text: string; term: string }) {
  const tokens = term.trim().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return <>{text}</>;
  const re = new RegExp(`(${tokens.map(escapeRegExp).join("|")})`, "gi");
  const lower = new Set(tokens.map((t) => t.toLowerCase()));
  return (
    <>
      {text.split(re).map((part, i) =>
        lower.has(part.toLowerCase()) ? <mark key={i}>{part}</mark> : <span key={i}>{part}</span>
      )}
    </>
  );
}

export default function App() {
  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState<string | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWs, setActiveWs] = useState<Workspace | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [documents, setDocuments] = useState<Doc[]>([]);
  const [selectedDocs, setSelectedDocs] = useState<Set<string>>(new Set());
  const [uploading, setUploading] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<SearchHit[] | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [report, setReport] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [viewerDoc, setViewerDoc] = useState<DocContent | null>(null);
  const [viewerTerm, setViewerTerm] = useState("");
  const [viewerFocus, setViewerFocus] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  // Load the seeded users once, default to the first.
  useEffect(() => {
    api.listUsers().then((u) => {
      setUsers(u);
      if (u.length) selectUser(u[0].id);
    }).catch((e) => setError(String(e.message)));
  }, []);

  function selectUser(id: string) {
    setCurrentUser(id);
    setUserId(id);
    setActiveWs(null);
    refreshWorkspaces();
  }

  function refreshWorkspaces() {
    setLoading(true);
    api.listWorkspaces()
      .then(setWorkspaces)
      .catch((e) => setError(String(e.message)))
      .finally(() => setLoading(false));
  }

  async function createWorkspace() {
    const name = newName.trim();
    if (!name) return;
    setError(null);
    try {
      await api.createWorkspace(name);
      setNewName("");
      refreshWorkspaces();
    } catch (e: any) {
      setError(String(e.message));
    }
  }

  async function openWorkspace(ws: Workspace) {
    setActiveWs(ws);
    setSearchResults(null);
    setSearchQ("");
    setMessages([]);
    setReport(null);
    setSelectedDocs(new Set());
    try {
      setMembers(await api.listMembers(ws.id));
      setMessages(await api.listMessages(ws.id));
      const runs = await api.listAgentRuns(ws.id);
      if (runs.length) setReport(runs[0].report);
    } catch (e: any) {
      setError(String(e.message));
    }
  }

  function toggleDoc(id: string) {
    setSelectedDocs((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  async function addMember(userId: string) {
    if (!activeWs || !userId) return;
    setError(null);
    try {
      await api.addMember(activeWs.id, userId);
      setMembers(await api.listMembers(activeWs.id));
    } catch (err: any) {
      setError(String(err.message));
    }
  }

  async function runAgent() {
    if (!activeWs || running) return;
    setError(null);
    setRunning(true);
    try {
      const run = await api.runAgent(activeWs.id);
      setReport(run.report);
    } catch (err: any) {
      setError(String(err.message));
    } finally {
      setRunning(false);
    }
  }

  async function askQuestion() {
    const q = question.trim();
    if (!q || !activeWs || asking) return;
    setError(null);
    setAsking(true);
    setQuestion("");
    // Optimistic user bubble (attributed to the current user) while we wait.
    setMessages((m) => [
      ...m,
      { role: "user", content: q, sender_name: currentUser?.name, created_at: new Date().toISOString() },
    ]);
    try {
      await api.chat(activeWs.id, q, Array.from(selectedDocs));
      // Reload from the server so attribution + timestamps are authoritative.
      setMessages(await api.listMessages(activeWs.id));
    } catch (err: any) {
      setError(String(err.message));
    } finally {
      setAsking(false);
    }
  }

  // Load documents when a workspace opens. Ingestion is synchronous, so status is
  // final by the time the upload call returns — no polling needed.
  useEffect(() => {
    if (!activeWs) {
      setDocuments([]);
      return;
    }
    api.listDocuments(activeWs.id).then(setDocuments).catch(() => {});
  }, [activeWs]);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !activeWs) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(activeWs.id, file);
      setDocuments(await api.listDocuments(activeWs.id));
    } catch (err: any) {
      setError(String(err.message));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function runSearch() {
    if (!activeWs || !searchQ.trim()) return;
    setError(null);
    try {
      setSearchResults(await api.search(activeWs.id, searchQ));
    } catch (err: any) {
      setError(String(err.message));
    }
  }

  async function openDocument(docId: string, term: string, focusLocation: string | null) {
    if (!activeWs) return;
    setError(null);
    try {
      const content = await api.getDocumentContent(activeWs.id, docId);
      setViewerTerm(term);
      setViewerFocus(focusLocation);
      setViewerDoc(content);
    } catch (err: any) {
      setError(String(err.message));
    }
  }

  const currentUser = users.find((u) => u.id === userId);

  // Search hits grouped by document, so matches read as "found in X here, and Y here".
  const groupedResults = useMemo(() => {
    const map = new Map<string, { filename: string; hits: SearchHit[] }>();
    (searchResults ?? []).forEach((h) => {
      if (!map.has(h.document_id))
        map.set(h.document_id, { filename: h.filename ?? "document", hits: [] });
      map.get(h.document_id)!.hits.push(h);
    });
    return [...map.entries()].map(([document_id, v]) => ({ document_id, ...v }));
  }, [searchResults]);

  // Merge consecutive chunks with the same location so the viewer reads as continuous
  // text with light page labels instead of one box per chunk.
  const viewerSections = useMemo(() => {
    const secs: { location: string | null; text: string }[] = [];
    for (const c of viewerDoc?.chunks ?? []) {
      const last = secs[secs.length - 1];
      if (last && last.location === c.location) last.text += "\n" + c.text;
      else secs.push({ location: c.location, text: c.text });
    }
    return secs;
  }, [viewerDoc]);

  // Scroll to the section that matched when the viewer opens from a search hit.
  useEffect(() => {
    if (!viewerDoc || !viewerFocus) return;
    const idx = viewerSections.findIndex((s) => s.location === viewerFocus);
    if (idx >= 0) {
      requestAnimationFrame(() =>
        document.getElementById(`vsec-${idx}`)?.scrollIntoView({ block: "center" })
      );
    }
  }, [viewerDoc, viewerFocus, viewerSections]);

  return (
    <div className="app">
      <header className="topbar">
        <h1>Collaborative Workspace</h1>
        <label className="user-switcher">
          Acting as{" "}
          <select value={userId ?? ""} onChange={(e) => selectUser(e.target.value)}>
            {users.map((u) => (
              <option key={u.id} value={u.id}>{u.name}</option>
            ))}
          </select>
        </label>
      </header>

      {error && <div className="banner error">{error}</div>}

      <div className="layout">
        <aside className="sidebar">
          <div className="section-head">
            <h2>Workspaces</h2>
          </div>
          <div className="create-row">
            <input
              placeholder="New workspace name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && createWorkspace()}
            />
            <button onClick={createWorkspace}>Create</button>
          </div>
          {loading ? (
            <p className="muted">Loading…</p>
          ) : workspaces.length === 0 ? (
            <p className="muted">No workspaces yet. Create one above.</p>
          ) : (
            <ul className="ws-list">
              {workspaces.map((ws) => (
                <li
                  key={ws.id}
                  className={activeWs?.id === ws.id ? "active" : ""}
                  onClick={() => openWorkspace(ws)}
                >
                  <span>{ws.name}</span>
                  {ws.role && <span className="role">{ws.role}</span>}
                </li>
              ))}
            </ul>
          )}
        </aside>

        <main className="content">
          {!activeWs ? (
            <div className="placeholder">
              <p>Signed in as <strong>{currentUser?.name}</strong>.</p>
              <p className="muted">
                Select a workspace to upload documents, search them, chat with
                citations, and run an agent report. Create one above to start.
              </p>
            </div>
          ) : (
            <div>
              <h2>{activeWs.name}</h2>
              <section>
                <h3>Members</h3>
                <ul className="member-list">
                  {members.map((m) => (
                    <li key={m.id}>{m.name} <span className="role">{m.role}</span></li>
                  ))}
                </ul>
                {(() => {
                  const memberIds = new Set(members.map((m) => m.id));
                  const candidates = users.filter((u) => !memberIds.has(u.id));
                  if (candidates.length === 0) return null;
                  return (
                    <div className="add-member">
                      <select
                        value=""
                        onChange={(e) => e.target.value && addMember(e.target.value)}
                      >
                        <option value="">+ Add member…</option>
                        {candidates.map((u) => (
                          <option key={u.id} value={u.id}>{u.name}</option>
                        ))}
                      </select>
                    </div>
                  );
                })()}
              </section>

              <section>
                <div className="section-row">
                  <h3>Documents</h3>
                  <label className="upload-btn">
                    {uploading ? "Uploading…" : "Upload"}
                    <input
                      ref={fileRef}
                      type="file"
                      accept=".pdf,.pptx,.xlsx"
                      onChange={handleUpload}
                      disabled={uploading}
                      hidden
                    />
                  </label>
                </div>
                {documents.length === 0 ? (
                  <p className="muted">No documents yet. Upload a PDF, PPTX, or XLSX.</p>
                ) : (
                  <ul className="doc-list">
                    {documents.map((d) => (
                      <li key={d.id}>
                        <input
                          type="checkbox"
                          checked={selectedDocs.has(d.id)}
                          disabled={d.status !== "indexed"}
                          onChange={() => toggleDoc(d.id)}
                          title="Include in chat"
                        />
                        <div className="doc-main">
                          {d.status === "indexed" ? (
                            <span
                              className="doc-name clickable"
                              onClick={() => openDocument(d.id, "", null)}
                              title="Open document"
                            >
                              {d.filename}
                            </span>
                          ) : (
                            <span className="doc-name">{d.filename}</span>
                          )}
                          <span className="doc-meta">
                            uploaded by {d.uploaded_by_name ?? "someone"}
                            {d.created_at ? ` · ${formatWhen(d.created_at)}` : ""}
                          </span>
                        </div>
                        <span className={`status status-${d.status}`}>
                          {STATUS_LABEL[d.status] ?? d.status}
                        </span>
                        {d.status === "failed" && d.error && (
                          <span className="doc-error" title={d.error}>⚠</span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section>
                <h3>Search</h3>
                <div className="create-row">
                  <input
                    placeholder="Search across indexed documents"
                    value={searchQ}
                    onChange={(e) => setSearchQ(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && runSearch()}
                  />
                  <button onClick={runSearch}>Search</button>
                </div>
                {searchResults !== null && (
                  groupedResults.length === 0 ? (
                    <p className="muted">No matches.</p>
                  ) : (
                    <div className="results">
                      {groupedResults.map((g) => (
                        <div key={g.document_id} className="result-doc">
                          <div className="result-doc-head">
                            <span className="result-doc-name">{g.filename}</span>
                            <span className="result-count">
                              {g.hits.length} match{g.hits.length > 1 ? "es" : ""}
                            </span>
                          </div>
                          <ul className="hit-list">
                            {g.hits.map((h) => (
                              <li
                                key={h.chunk_id}
                                className="hit clickable"
                                onClick={() => openDocument(h.document_id, searchQ, h.location)}
                                title="Open in document"
                              >
                                {h.location && <span className="hit-loc">{h.location}</span>}
                                <span className="hit-text">
                                  <Highlight text={h.text.slice(0, 220)} term={searchQ} />
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  )
                )}
              </section>

              <section>
                <div className="section-row">
                  <h3>Chat</h3>
                  <span className="scope-note">
                    {selectedDocs.size > 0
                      ? `scoped to ${selectedDocs.size} selected document${selectedDocs.size > 1 ? "s" : ""}`
                      : "across all documents"}
                  </span>
                </div>
                <div className="chat">
                  <div className="chat-log">
                    {messages.length === 0 ? (
                      <p className="muted">
                        Ask a question. Tick documents above to scope the chat to them.
                      </p>
                    ) : (
                      messages.map((m, i) => (
                        <div key={m.id ?? i} className={`msg msg-${m.role}`}>
                          <div className="msg-meta">
                            <span className="msg-who">
                              {m.role === "assistant" ? "Assistant" : m.sender_name ?? "User"}
                            </span>
                            {m.created_at && <span className="msg-time">{formatTime(m.created_at)}</span>}
                          </div>
                          <div className="msg-body">{m.content}</div>
                          {m.citations && m.citations.length > 0 && (
                            <div className="msg-cites">
                              {m.citations.map((c) => (
                                <span key={c.n} className="cite">
                                  [{c.n}] {c.filename ?? "doc"}
                                  {c.location ? ` · ${c.location}` : ""}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))
                    )}
                    {asking && <div className="msg msg-assistant"><div className="msg-body muted">Thinking…</div></div>}
                  </div>
                  <div className="create-row">
                    <input
                      placeholder="Ask a question…"
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && askQuestion()}
                      disabled={asking}
                    />
                    <button onClick={askQuestion} disabled={asking}>Send</button>
                  </div>
                </div>
              </section>

              <section>
                <div className="section-row">
                  <h3>Agent report</h3>
                  <button onClick={runAgent} disabled={running}>
                    {running ? "Running…" : "Run agent"}
                  </button>
                </div>
                {report ? (
                  <pre className="report">{report}</pre>
                ) : (
                  <p className="muted">
                    Run the agent to generate a report from this workspace's documents.
                  </p>
                )}
              </section>
            </div>
          )}
        </main>
      </div>

      {viewerDoc && (
        <div className="modal-backdrop" onClick={() => setViewerDoc(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h3>{viewerDoc.filename}</h3>
              <input
                className="find-input"
                placeholder="Find in document…"
                value={viewerTerm}
                onChange={(e) => setViewerTerm(e.target.value)}
              />
              <button onClick={() => setViewerDoc(null)}>Close</button>
            </div>
            <div className="modal-body">
              {viewerSections.length === 0 ? (
                <p className="muted">No extractable text found in this document.</p>
              ) : (
                viewerSections.map((s, i) => (
                  <div
                    key={i}
                    id={`vsec-${i}`}
                    className={`vsec${s.location === viewerFocus ? " focus" : ""}`}
                  >
                    {s.location && <div className="vloc">{s.location}</div>}
                    <div className="vtext"><Highlight text={s.text} term={viewerTerm} /></div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
