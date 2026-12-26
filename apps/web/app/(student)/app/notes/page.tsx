"use client";

import { FileText, Pencil, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { apiClient, type DocumentOut } from "@/lib/api-client";

interface NoteItem {
  id: string;
  kind: "personal_note" | "summary";
  title: string;
  content_markdown: string;
  version_no: number;
  user_edited: boolean;
}

export default function NotesPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [notes, setNotes] = useState<NoteItem[]>([]);
  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [summaryDocId, setSummaryDocId] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editContent, setEditContent] = useState("");
  const [editVersion, setEditVersion] = useState(1);

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const [noteList, docRes] = await Promise.all([
      apiClient.request<NoteItem[]>(`/api/v1/workspaces/${workspaceId}/artifacts`, { accessToken }),
      apiClient.listDocuments(accessToken, workspaceId, { status: "ready" }),
    ]);
    setNotes(noteList);
    setDocs(docRes.items);
  }, [accessToken, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreateNote(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !workspaceId || !title.trim()) return;
    await apiClient.request(`/api/v1/workspaces/${workspaceId}/artifacts`, {
      method: "POST",
      accessToken,
      body: { title: title.trim(), content_markdown: content },
    });
    setTitle("");
    setContent("");
    pushToast({ tone: "success", title: "Note saved" });
    await load();
  }

  async function handleGenerateSummary() {
    if (!accessToken || !workspaceId || !summaryDocId) return;
    const doc = docs.find((d) => d.id === summaryDocId);
    await apiClient.request(`/api/v1/workspaces/${workspaceId}/summaries/generate`, {
      method: "POST",
      accessToken,
      body: {
        title: `Summary: ${doc?.title ?? "Study Document"}`,
        document_ids: [summaryDocId],
      },
    });
    pushToast({ tone: "success", title: "Grounded summary generated" });
    await load();
  }

  async function handleSaveEdit(noteId: string) {
    if (!accessToken) return;
    try {
      await apiClient.request(`/api/v1/artifacts/${noteId}`, {
        method: "PATCH",
        accessToken,
        body: { content_markdown: editContent, expected_version_no: editVersion },
      });
      setEditingId(null);
      pushToast({ tone: "success", title: "Note updated" });
      await load();
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Save conflict",
        description: err instanceof Error ? err.message : "Reload and try again.",
      });
    }
  }

  async function handleDelete(noteId: string) {
    if (!accessToken) return;
    await apiClient.request(`/api/v1/artifacts/${noteId}`, { method: "DELETE", accessToken });
    pushToast({ tone: "success", title: "Note deleted" });
    await load();
  }

  return (
    <StudentShell pageTitle="Notes & Summaries" breadcrumb="Workspace / Notes">
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>New Note or Summary</CardTitle>
            <CardDescription>
              Create manual study notes or generate grounded summaries from ready documents.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <form onSubmit={handleCreateNote} className="space-y-3">
              <Input
                placeholder="Note title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
              <textarea
                rows={5}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Write Markdown study notes..."
                className="w-full rounded-lg border border-border bg-surface p-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
              <Button type="submit" disabled={!accessToken}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Save Note
              </Button>
            </form>

            <div className="space-y-2 border-t border-border pt-4">
              <p className="text-xs font-semibold uppercase text-muted">Generate Summary</p>
              <Select
                aria-label="Select document to summarize"
                value={summaryDocId}
                onChange={(e) => setSummaryDocId(e.target.value)}
              >
                <option value="">Choose a ready document...</option>
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                  </option>
                ))}
              </Select>
              <Button
                variant="secondary"
                className="w-full"
                disabled={!accessToken || !summaryDocId}
                onClick={handleGenerateSummary}
              >
                <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
                Generate Summary
              </Button>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4 lg:col-span-7">
          {notes.length === 0 ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted">
                No notes or summaries yet.
              </CardContent>
            </Card>
          ) : (
            notes.map((n) => (
              <Card key={n.id}>
                <CardHeader className="flex flex-row items-start justify-between gap-2">
                  <div>
                    <CardTitle>{n.title}</CardTitle>
                    <div className="mt-1 flex gap-2">
                      <Badge variant={n.kind === "summary" ? "info" : "default"}>
                        {n.kind === "summary" ? "Summary" : "Personal Note"}
                      </Badge>
                      {n.user_edited && <Badge variant="success">User Edited</Badge>}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${n.title}`}
                      onClick={() => {
                        setEditingId(n.id);
                        setEditContent(n.content_markdown);
                        setEditVersion(n.version_no);
                      }}
                    >
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Delete ${n.title}`}
                      onClick={() => handleDelete(n.id)}
                    >
                      <Trash2 className="h-4 w-4 text-status-error-fg" aria-hidden="true" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {editingId === n.id ? (
                    <div className="space-y-3">
                      <textarea
                        rows={5}
                        value={editContent}
                        onChange={(e) => setEditContent(e.target.value)}
                        className="w-full rounded-lg border border-border bg-background p-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      />
                      <div className="flex justify-end gap-2">
                        <Button variant="secondary" size="sm" onClick={() => setEditingId(null)}>
                          Cancel
                        </Button>
                        <Button size="sm" onClick={() => handleSaveEdit(n.id)}>
                          Save Revision
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <p className="whitespace-pre-wrap text-sm text-muted">{n.content_markdown}</p>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>
    </StudentShell>
  );
}
