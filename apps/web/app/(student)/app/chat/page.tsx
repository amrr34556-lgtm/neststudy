"use client";

import { MessageSquarePlus, Send, ThumbsDown, ThumbsUp } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiClient, type DocumentOut } from "@/lib/api-client";

interface Citation {
  id: string;
  ordinal: number;
  evidence_id: string;
  document_id: string;
  document_title: string;
  page_no: number | null;
  section_path: string | null;
  quoted_excerpt: string;
  source_unavailable: boolean;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  body_markdown: string;
  citations: Citation[];
  feedback_vote: "up" | "down" | null;
  provider: string | null;
}

interface Conversation {
  id: string;
  title: string;
  scope_type: "workspace" | "subject" | "documents";
  document_ids: string[];
}

export default function AiChatPage() {
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;

  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const [mobileTab, setMobileTab] = useState<"chat" | "sources" | "citations">("chat");
  const [prompt, setPrompt] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadInitial = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    try {
      const [docRes, convs] = await Promise.all([
        apiClient.listDocuments(accessToken, workspaceId, { status: "ready" }),
        apiClient.request<Conversation[]>(`/api/v1/workspaces/${workspaceId}/conversations`, {
          accessToken,
        }),
      ]);
      setDocs(docRes.items);
      setConversations(convs);
      if (convs[0] && !activeConvId) {
        setActiveConvId(convs[0].id);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load chat workspace.");
    }
  }, [accessToken, workspaceId, activeConvId]);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  useEffect(() => {
    if (!accessToken || !activeConvId) return;
    apiClient
      .request<ChatMessage[]>(`/api/v1/conversations/${activeConvId}/messages`, { accessToken })
      .then(setMessages)
      .catch(() => {});
  }, [accessToken, activeConvId]);

  async function handleNewChat() {
    if (!accessToken || !workspaceId) return;
    const conv = await apiClient.request<Conversation>(
      `/api/v1/workspaces/${workspaceId}/conversations`,
      {
        method: "POST",
        accessToken,
        body: {
          title: selectedDocIds.length ? `Scoped Chat (${selectedDocIds.length} docs)` : "Workspace Chat",
          scope_type: selectedDocIds.length ? "documents" : "workspace",
          document_ids: selectedDocIds,
        },
      }
    );
    setConversations((prev) => [conv, ...prev]);
    setActiveConvId(conv.id);
    setMessages([]);
    setActiveCitation(null);
  }

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !workspaceId || !prompt.trim()) return;
    setError(null);
    setSending(true);
    try {
      let convId = activeConvId;
      if (!convId) {
        const conv = await apiClient.request<Conversation>(
          `/api/v1/workspaces/${workspaceId}/conversations`,
          {
            method: "POST",
            accessToken,
            body: {
              title: prompt.trim().slice(0, 48),
              scope_type: selectedDocIds.length ? "documents" : "workspace",
              document_ids: selectedDocIds,
            },
          }
        );
        convId = conv.id;
        setConversations((prev) => [conv, ...prev]);
        setActiveConvId(conv.id);
      }

      const res = await apiClient.request<{
        user_message: ChatMessage;
        assistant_message: ChatMessage;
      }>(`/api/v1/conversations/${convId}/messages`, {
        method: "POST",
        accessToken,
        idempotencyKey: `chat-${Date.now()}`,
        body: { content: prompt.trim() },
      });
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      if (res.assistant_message.citations[0]) {
        setActiveCitation(res.assistant_message.citations[0]);
      }
      setPrompt("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  async function handleFeedback(messageId: string, vote: "up" | "down") {
    if (!accessToken) return;
    const updated = await apiClient.request<ChatMessage>(
      `/api/v1/messages/${messageId}/feedback`,
      { method: "POST", accessToken, body: { vote } }
    );
    setMessages((prev) => prev.map((m) => (m.id === messageId ? updated : m)));
  }

  return (
    <StudentShell pageTitle="AI Document Chat" breadcrumb="Workspace / AI Chat">
      <div className="mb-4 flex gap-1 rounded-xl border border-border bg-surface p-1 lg:hidden" role="tablist" aria-label="Chat workspace panels">
        {(["chat", "sources", "citations"] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            role="tab"
            aria-selected={mobileTab === tab}
            onClick={() => setMobileTab(tab)}
            className={`flex-1 rounded-lg py-2 text-xs font-semibold capitalize ${
              mobileTab === tab ? "bg-selected text-foreground" : "text-muted"
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Sources & Threads */}
        <Card className={`lg:col-span-3 ${mobileTab === "sources" ? "block" : "hidden lg:block"}`}>
          <CardHeader className="flex flex-row items-center justify-between gap-2">
            <CardTitle className="text-base">Sources &amp; Threads</CardTitle>
            <Button size="icon" variant="secondary" aria-label="New chat" onClick={handleNewChat} disabled={!accessToken}>
              <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase text-muted">Ready Documents</p>
              {docs.length === 0 ? (
                <p className="text-xs text-muted">No ready documents yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {docs.map((doc) => (
                    <label key={doc.id} className="flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={selectedDocIds.includes(doc.id)}
                        onChange={(e) =>
                          setSelectedDocIds((prev) =>
                            e.target.checked ? [...prev, doc.id] : prev.filter((id) => id !== doc.id)
                          )
                        }
                        className="h-3.5 w-3.5 accent-primary"
                      />
                      <span className="truncate">{doc.title}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <div className="border-t border-border pt-3">
              <p className="mb-2 text-xs font-semibold uppercase text-muted">Conversations</p>
              <div className="space-y-1">
                {conversations.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setActiveConvId(c.id)}
                    className={`w-full truncate rounded-lg px-2.5 py-2 text-left text-xs font-medium ${
                      c.id === activeConvId ? "bg-selected text-foreground" : "text-muted hover:bg-selected/50"
                    }`}
                  >
                    {c.title}
                  </button>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Center: Conversation */}
        <Card className={`min-h-[520px] flex-col lg:col-span-6 ${mobileTab === "chat" ? "flex" : "hidden lg:flex"}`}>
          <CardHeader className="border-b border-border">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Source-Grounded Chat</CardTitle>
              <Badge variant="info">Grounded Mode</Badge>
            </div>
          </CardHeader>
          <CardContent className="flex flex-1 flex-col gap-4 pt-4">
            {error && <Alert variant="error">{error}</Alert>}
            <div className="flex-1 space-y-4 overflow-y-auto">
              {messages.length === 0 ? (
                <p className="text-sm text-muted">
                  Ask a question about your indexed documents. Answers cite exact retrieved excerpts
                  or abstain when evidence is insufficient.
                </p>
              ) : (
                messages.map((m) => (
                  <div
                    key={m.id}
                    className={`rounded-xl border p-4 text-sm ${
                      m.role === "user"
                        ? "ml-6 border-primary/30 bg-selected/60"
                        : "mr-6 border-border bg-background"
                    }`}
                  >
                    <p className="mb-1 text-[11px] font-semibold uppercase text-muted">
                      {m.role === "user" ? "You" : `StudyNest (${m.provider ?? "grounded"})`}
                    </p>
                    <p className="whitespace-pre-wrap leading-relaxed">{m.body_markdown}</p>
                    {m.citations.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border pt-2">
                        {m.citations.map((cit) => (
                          <button
                            key={cit.id}
                            type="button"
                            onClick={() => setActiveCitation(cit)}
                            className="rounded-md bg-selected px-2 py-0.5 text-xs font-semibold text-primary hover:opacity-80"
                          >
                            [{cit.evidence_id}] {cit.document_title}
                          </button>
                        ))}
                      </div>
                    )}
                    {m.role === "assistant" && (
                      <div className="mt-2 flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label="Mark answer helpful"
                          className={m.feedback_vote === "up" ? "bg-selected text-primary" : undefined}
                          onClick={() => handleFeedback(m.id, "up")}
                        >
                          <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label="Mark answer unhelpful"
                          className={m.feedback_vote === "down" ? "bg-selected text-status-error-fg" : undefined}
                          onClick={() => handleFeedback(m.id, "down")}
                        >
                          <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleSend} className="flex gap-2 border-t border-border pt-3">
              <Input
                aria-label="Ask a question about your documents"
                placeholder="Ask a question grounded in your sources..."
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                disabled={!accessToken || sending}
              />
              <Button type="submit" disabled={!accessToken || sending || !prompt.trim()}>
                <Send className="h-4 w-4" aria-hidden="true" />
                {sending ? "Sending" : "Send"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Right: Citation Evidence Panel */}
        <Card className={`lg:col-span-3 ${mobileTab === "citations" ? "block" : "hidden lg:block"}`}>
          <CardHeader>
            <CardTitle className="text-base">Citation Evidence</CardTitle>
          </CardHeader>
          <CardContent>
            {activeCitation ? (
              <div className="space-y-2 text-sm">
                <Badge variant={activeCitation.source_unavailable ? "error" : "success"}>
                  {activeCitation.evidence_id} ·{" "}
                  {activeCitation.page_no ? `Page ${activeCitation.page_no}` : "Excerpt"}
                </Badge>
                <p className="font-semibold text-foreground">{activeCitation.document_title}</p>
                <blockquote className="rounded-lg border border-border bg-background p-3 text-xs leading-relaxed text-muted">
                  {activeCitation.quoted_excerpt}
                </blockquote>
              </div>
            ) : (
              <p className="text-xs text-muted">
                Select any citation chip in an AI answer to inspect its verified source excerpt.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
