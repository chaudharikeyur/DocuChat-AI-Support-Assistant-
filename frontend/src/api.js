const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request("/api/health/"),
  listDocuments: () => request("/api/documents/"),
  seedDocuments: () => request("/api/documents/seed/", { method: "POST" }),
  uploadFile: (file, title) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request("/api/documents/", { method: "POST", body: form });
  },
  uploadText: (title, content) =>
    request("/api/documents/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, content, file_type: "txt" }),
    }),
  deleteDocument: (id) => request(`/api/documents/${id}/`, { method: "DELETE" }),
  listSessions: () => request("/api/sessions/"),
  createSession: (title) =>
    request("/api/sessions/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
  getSession: (id) => request(`/api/sessions/${id}/`),
  deleteSession: (id) => request(`/api/sessions/${id}/`, { method: "DELETE" }),
  ask: ({ sessionId, message, documentIds }) =>
    request("/api/chat/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId || null,
        message,
        document_ids: documentIds?.length ? documentIds : undefined,
      }),
    }),
};
