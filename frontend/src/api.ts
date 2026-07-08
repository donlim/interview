// Tiny fetch wrapper. Auth is stubbed: we send the selected user's id as X-User-Id.

export type User = { id: string; name: string };
export type Workspace = { id: string; name: string; created_at?: string; role?: string };
export type Member = { id: string; name: string; role: string };
export type Doc = {
  id: string;
  filename: string;
  status: string;
  error?: string | null;
  content_type?: string;
  created_at?: string;
  uploaded_by_name?: string | null;
};
export type SearchHit = {
  chunk_id: string;
  document_id: string;
  filename?: string | null;
  location: string | null;
  text: string;
};
export type Citation = {
  n: number;
  document_id: string;
  filename?: string | null;
  location: string | null;
};
export type ChatMessage = {
  id?: string;
  role: string;
  content: string;
  sender_name?: string | null;
  created_at?: string;
  citations?: Citation[];
};
export type ChatResponse = { answer: string; citations: Citation[] };
export type AgentRun = { id: string; status: string; report: string | null; created_at?: string };
export type DocChunk = { ordinal: number; location: string | null; text: string };
export type DocContent = { id: string; filename: string; chunks: DocChunk[] };

let currentUserId: string | null = null;
export function setCurrentUser(id: string | null) {
  currentUserId = id;
}

async function req<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (currentUserId) headers["X-User-Id"] = currentUserId;

  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const api = {
  listUsers: () => req<User[]>("/api/users"),
  listWorkspaces: () => req<Workspace[]>("/api/workspaces"),
  createWorkspace: (name: string) =>
    req<Workspace>("/api/workspaces", { method: "POST", body: JSON.stringify({ name }) }),
  listMembers: (wsId: string) => req<Member[]>(`/api/workspaces/${wsId}/members`),
  addMember: (wsId: string, userId: string) =>
    req(`/api/workspaces/${wsId}/members`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId }),
    }),

  listDocuments: (wsId: string) => req<Doc[]>(`/api/workspaces/${wsId}/documents`),
  getDocumentContent: (wsId: string, docId: string) =>
    req<DocContent>(`/api/workspaces/${wsId}/documents/${docId}/content`),

  // Uploads are multipart — don't set Content-Type (the browser adds the boundary).
  uploadDocument: async (wsId: string, file: File): Promise<Doc> => {
    const fd = new FormData();
    fd.append("file", file);
    const headers: Record<string, string> = {};
    if (currentUserId) headers["X-User-Id"] = currentUserId;
    const res = await fetch(`/api/workspaces/${wsId}/documents`, {
      method: "POST",
      body: fd,
      headers,
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => ({}));
      throw new Error(detail.detail || `${res.status} ${res.statusText}`);
    }
    return res.json();
  },

  search: (wsId: string, q: string) =>
    req<SearchHit[]>(`/api/workspaces/${wsId}/search?q=${encodeURIComponent(q)}`),

  listMessages: (wsId: string) => req<ChatMessage[]>(`/api/workspaces/${wsId}/messages`),
  chat: (wsId: string, question: string, documentIds?: string[]) =>
    req<ChatResponse>(`/api/workspaces/${wsId}/chat`, {
      method: "POST",
      body: JSON.stringify({
        question,
        document_ids: documentIds && documentIds.length ? documentIds : null,
      }),
    }),

  listAgentRuns: (wsId: string) => req<AgentRun[]>(`/api/workspaces/${wsId}/agent-runs`),
  runAgent: (wsId: string) =>
    req<AgentRun>(`/api/workspaces/${wsId}/agent-runs`, { method: "POST" }),
};
