import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import "./App.css";

const STARTER_QUESTIONS = [
  "What is the refund policy for Pro subscriptions?",
  "How do I resolve a 429 Too Many Requests API error?",
  "How do team roles and SAML SSO work in DocuChat?",
];

export default function App() {
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [pasteModalOpen, setPasteModalOpen] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("");
  const [pasteContent, setPasteContent] = useState("");

  const fileInputRef = useRef(null);
  const chatEndRef = useRef(null);

  useEffect(() => {
    bootstrap();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function bootstrap() {
    try {
      const [h, docs, sess] = await Promise.all([
        api.health(),
        api.listDocuments(),
        api.listSessions(),
      ]);
      setHealth(h);
      setDocuments(docs);
      setSessions(sess);
      if (sess.length > 0) {
        await openSession(sess[0].id);
      }
    } catch (err) {
      setError(
        err.message || "Could not connect to Django backend. Make sure it is running on port 8000."
      );
    }
  }

  async function refreshHealthAndDocs() {
    const [h, docs] = await Promise.all([api.health(), api.listDocuments()]);
    setHealth(h);
    setDocuments(docs);
  }

  async function openSession(id) {
    try {
      const detail = await api.getSession(id);
      setActiveSessionId(detail.id);
      setMessages(detail.messages || []);
      setSidebarOpen(false);
    } catch (err) {
      setError(err.message);
    }
  }

  function startNewChat() {
    setActiveSessionId(null);
    setMessages([]);
    setSidebarOpen(false);
  }

  async function handleDeleteSession(e, id) {
    e.stopPropagation();
    try {
      await api.deleteSession(id);
      const remaining = sessions.filter((s) => s.id !== id);
      setSessions(remaining);
      if (activeSessionId === id) {
        if (remaining.length > 0) {
          await openSession(remaining[0].id);
        } else {
          startNewChat();
        }
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleFileUpload(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    setUploading(true);
    setError("");
    try {
      for (const file of files) {
        await api.uploadFile(file);
      }
      await refreshHealthAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handlePasteSubmit(e) {
    e.preventDefault();
    if (!pasteContent.trim()) return;
    setUploading(true);
    setError("");
    try {
      await api.uploadText(pasteTitle.trim() || "Pasted Support Note", pasteContent);
      setPasteTitle("");
      setPasteContent("");
      setPasteModalOpen(false);
      await refreshHealthAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleSeedDocs() {
    setUploading(true);
    setError("");
    try {
      await api.seedDocuments();
      await refreshHealthAndDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteDoc(id) {
    try {
      await api.deleteDocument(id);
      setSelectedDocIds((prev) => prev.filter((item) => item !== id));
      await refreshHealthAndDocs();
    } catch (err) {
      setError(err.message);
    }
  }

  function toggleDocScope(id) {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  async function sendMessage(overrideText) {
    const text = (overrideText ?? input).trim();
    if (!text || sending) return;

    setError("");
    if (!overrideText) setInput("");
    setSending(true);

    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: text,
      sources: [],
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await api.ask({
        sessionId: activeSessionId,
        message: text,
        documentIds: selectedDocIds,
      });

      setActiveSessionId(res.session.id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticUser.id),
        res.user_message,
        res.assistant_message,
      ]);

      setSessions((prev) => {
        const without = prev.filter((s) => s.id !== res.session.id);
        return [res.session, ...without];
      });
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  }

  const scopeLabel =
    selectedDocIds.length > 0
      ? `Searching ${selectedDocIds.length} selected doc${selectedDocIds.length > 1 ? "s" : ""}`
      : `Searching all ${documents.length} doc${documents.length === 1 ? "" : "s"}`;

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="brand-header">
          <div className="brand-row">
            <div className="brand-title-wrap">
              <div className="brand-logo">D</div>
              <div>
                <h1 className="brand-title">DocuChat</h1>
                <p className="brand-sub">AI Support Assistant</p>
              </div>
            </div>
            <button className="btn btn-primary btn-sm" onClick={startNewChat}>
              + New Chat
            </button>
          </div>

          <div
            className={`status-pill ${
              health?.gemini_configured ? "ready" : "fallback"
            }`}
            title={
              health?.gemini_configured
                ? `Connected to ${health.chat_model}`
                : "Set GEMINI_API_KEY in backend/.env for full Gemini answers"
            }
          >
            <span className="status-dot" />
            {health
              ? health.gemini_configured
                ? `Gemini Ready (${health.chat_model})`
                : "Local Fallback (No Gemini Key)"
              : "Connecting to Django API..."}
          </div>
        </div>

        <div className="sidebar-scroll">
          <div>
            <div className="section-head">
              <span className="section-label">Conversations</span>
            </div>
            <div className="session-list">
              {sessions.length === 0 ? (
                <div style={{ fontSize: 12, color: "var(--text-muted)", padding: "4px 2px" }}>
                  No conversations yet. Ask a question to begin.
                </div>
              ) : (
                sessions.map((s) => (
                  <div
                    key={s.id}
                    className={`session-item ${s.id === activeSessionId ? "active" : ""}`}
                    onClick={() => openSession(s.id)}
                    role="button"
                    tabIndex={0}
                  >
                    <span className="session-title">{s.title}</span>
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={(e) => handleDeleteSession(e, s.id)}
                      aria-label="Delete conversation"
                      title="Delete conversation"
                    >
                      ✕
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>

          <div>
            <div className="section-head">
              <span className="section-label">
                Knowledge Base ({documents.length})
              </span>
            </div>

            <div
              className={`dropzone ${dragging ? "dragging" : ""}`}
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                handleFileUpload(e.dataTransfer.files);
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".txt,.md,.markdown,.csv,.json,.pdf"
                style={{ display: "none" }}
                onChange={(e) => handleFileUpload(e.target.files)}
              />
              <p className="dropzone-title">
                {uploading ? "Indexing document..." : "Drop or click to upload docs"}
              </p>
              <p className="dropzone-hint">.txt, .md, .csv, .json, .pdf</p>
            </div>

            <div className="kb-actions">
              <button
                className="btn btn-sm"
                onClick={() => setPasteModalOpen(true)}
                disabled={uploading}
              >
                + Paste Text
              </button>
              <button
                className="btn btn-sm"
                onClick={handleSeedDocs}
                disabled={uploading}
              >
                Load Sample Docs
              </button>
            </div>

            <div className="doc-list">
              {documents.map((doc) => (
                <div key={doc.id} className="doc-card">
                  <div className="doc-card-top">
                    <input
                      type="checkbox"
                      className="doc-check"
                      checked={selectedDocIds.includes(doc.id)}
                      onChange={() => toggleDocScope(doc.id)}
                      title="Filter retrieval to this document"
                    />
                    <span className="doc-name" title={doc.title}>
                      {doc.title}
                    </span>
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() => handleDeleteDoc(doc.id)}
                      title="Remove document"
                    >
                      ✕
                    </button>
                  </div>
                  <div className="doc-meta">
                    <span className="badge">{doc.file_type}</span>
                    <span>{doc.chunk_count} chunks</span>
                    <span>{doc.char_count.toLocaleString()} chars</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <button
              className="btn btn-sm mobile-toggle"
              onClick={() => setSidebarOpen((v) => !v)}
            >
              ☰ Menu
            </button>
            <span>Support Knowledge Assistant</span>
          </div>
          <span className="scope-chip">{scopeLabel}</span>
        </header>

        {error && (
          <div className="error-banner">
            <span>{error}</span>
            <button className="btn btn-ghost btn-sm" onClick={() => setError("")}>
              Dismiss
            </button>
          </div>
        )}

        <div className="chat-scroll">
          {messages.length === 0 ? (
            <div className="empty-hero">
              <div className="hero-icon">💬</div>
              <h2>Ask DocuChat anything about your docs</h2>
              <p>
                Upload support guides, FAQs, or API manuals on the left—or click{" "}
                <strong>Load Sample Docs</strong>—and get grounded answers with source
                citations powered by Django + Gemini.
              </p>

              <div className="starter-grid">
                {STARTER_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    className="starter-card"
                    onClick={() => sendMessage(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={`message-row ${msg.role}`}>
                <div className="bubble">{msg.content}</div>
                {msg.role === "assistant" && (
                  <>
                    <div className="msg-meta">
                      <span>Model: {msg.model_used || "gemini"}</span>
                      {msg.sources?.length > 0 && (
                        <span>• {msg.sources.length} cited source(s)</span>
                      )}
                    </div>
                    {msg.sources?.length > 0 && (
                      <div className="sources-box">
                        {msg.sources.map((src) => (
                          <div
                            key={`${msg.id}-${src.index}`}
                            className="source-card"
                          >
                            <div className="source-head">
                              <span>
                                [Source {src.index}] {src.document_title}
                              </span>
                              <span>{Math.round((src.score || 0) * 100)}%</span>
                            </div>
                            <div className="source-excerpt">{src.excerpt}</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            ))
          )}

          {sending && (
            <div className="message-row assistant">
              <div className="bubble">Searching knowledge base and drafting answer...</div>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        <div className="composer-wrap">
          <div className="composer">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a support question based on your uploaded documents..."
            />
            <button
              className="btn btn-primary"
              onClick={() => sendMessage()}
              disabled={sending || !input.trim()}
            >
              {sending ? "Sending..." : "Send"}
            </button>
          </div>
        </div>
      </main>

      {pasteModalOpen && (
        <div className="modal-backdrop" onClick={() => setPasteModalOpen(false)}>
          <form
            className="modal-card"
            onClick={(e) => e.stopPropagation()}
            onSubmit={handlePasteSubmit}
          >
            <h3>Add Support Document Text</h3>
            <input
              className="field-input"
              placeholder="Document title (e.g., SLA & Escalation Policy)"
              value={pasteTitle}
              onChange={(e) => setPasteTitle(e.target.value)}
            />
            <textarea
              className="field-textarea"
              placeholder="Paste markdown, FAQ entries, or product documentation..."
              value={pasteContent}
              onChange={(e) => setPasteContent(e.target.value)}
              required
            />
            <div className="modal-actions">
              <button
                type="button"
                className="btn"
                onClick={() => setPasteModalOpen(false)}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={uploading || !pasteContent.trim()}
              >
                {uploading ? "Indexing..." : "Index Document"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
