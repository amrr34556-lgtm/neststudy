"use client";

import { Archive, FolderOpen, Pencil, Plus, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { apiClient, type SubjectOut } from "@/lib/api-client";

export default function SubjectsPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [subjects, setSubjects] = useState<SubjectOut[]>([]);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("updated_desc");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newColor, setNewColor] = useState<SubjectOut["color_key"]>("indigo");
  const [submitting, setSubmitting] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<SubjectOut | null>(null);
  const [editTarget, setEditTarget] = useState<SubjectOut | null>(null);
  const [editName, setEditName] = useState("");
  const [editDesc, setEditDesc] = useState("");

  const loadSubjects = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listSubjects(accessToken, workspaceId, {
        search: search.trim() || undefined,
        include_archived: includeArchived,
        sort_by: sortBy,
      });
      setSubjects(res.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load subjects.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, workspaceId, search, includeArchived, sortBy]);

  useEffect(() => {
    void loadSubjects();
  }, [loadSubjects]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !workspaceId || !newName.trim()) return;
    setSubmitting(true);
    try {
      await apiClient.createSubject(accessToken, workspaceId, {
        name: newName.trim(),
        description: newDesc.trim() || undefined,
        color_key: newColor,
      });
      setCreateOpen(false);
      setNewName("");
      setNewDesc("");
      pushToast({ tone: "success", title: "Subject created" });
      await loadSubjects();
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Could not create subject",
        description: err instanceof Error ? err.message : "Validation error.",
      });
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleArchive(subject: SubjectOut) {
    if (!accessToken || !workspaceId) return;
    try {
      await apiClient.updateSubject(accessToken, workspaceId, subject.id, {
        archived: subject.archived_at === null,
      });
      pushToast({
        tone: "success",
        title: subject.archived_at ? "Subject restored" : "Subject archived",
      });
      await loadSubjects();
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Update failed",
        description: err instanceof Error ? err.message : "Error updating subject.",
      });
    }
  }

  async function handleConfirmDelete() {
    if (!accessToken || !workspaceId || !deleteTarget) return;
    try {
      await apiClient.deleteSubject(accessToken, workspaceId, deleteTarget.id);
      setDeleteTarget(null);
      pushToast({ tone: "success", title: "Subject deleted" });
      await loadSubjects();
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not delete subject.",
      });
    }
  }

  return (
    <StudentShell pageTitle="Subjects" breadcrumb="Workspace / Subjects">
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1 max-w-md">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <Input
              aria-label="Search subjects"
              placeholder="Search subjects..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="w-40">
              <Select
                aria-label="Sort subjects"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
              >
                <option value="updated_desc">Recently updated</option>
                <option value="created_desc">Newest first</option>
                <option value="name_asc">Name (A–Z)</option>
              </Select>
            </div>
            <label className="inline-flex items-center gap-2 text-xs font-medium text-muted">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(e) => setIncludeArchived(e.target.checked)}
                className="h-4 w-4 rounded border-border accent-primary"
              />
              Show archived
            </label>
            <Button onClick={() => setCreateOpen(true)} disabled={!accessToken}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              New Subject
            </Button>
          </div>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        {!loading && subjects.length === 0 ? (
          <EmptyState
            icon={<FolderOpen className="h-6 w-6" />}
            title={search ? "No matching subjects" : "No subjects yet"}
            description={
              search
                ? "Try clearing your search filter or showing archived subjects."
                : "Organize your uploaded documents, notes, flashcards, and quizzes by subject."
            }
            action={
              search ? (
                <Button variant="secondary" onClick={() => setSearch("")}>
                  Reset Search
                </Button>
              ) : (
                <Button onClick={() => setCreateOpen(true)} disabled={!accessToken}>
                  Create First Subject
                </Button>
              )
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {subjects.map((subject) => (
              <Card key={subject.id} className="flex flex-col">
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={`/app/subjects/${subject.id}`}
                      className="font-display text-lg font-semibold text-foreground hover:text-primary"
                    >
                      {subject.name}
                    </Link>
                    {subject.archived_at && <Badge variant="warning">Archived</Badge>}
                  </div>
                  <CardDescription>
                    {subject.description ?? "No description provided."}
                  </CardDescription>
                </CardHeader>
                <CardContent className="mt-auto flex items-center justify-between gap-2 pt-2">
                  <Badge variant="default">{subject.document_count} docs</Badge>
                  <div className="flex items-center gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${subject.name}`}
                      onClick={() => {
                        setEditTarget(subject);
                        setEditName(subject.name);
                        setEditDesc(subject.description ?? "");
                      }}
                    >
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={subject.archived_at ? "Restore subject" : "Archive subject"}
                      onClick={() => handleToggleArchive(subject)}
                    >
                      <Archive className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Delete ${subject.name}`}
                      onClick={() => setDeleteTarget(subject)}
                    >
                      <Trash2 className="h-4 w-4 text-status-error-fg" aria-hidden="true" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <Dialog
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create Subject"
          description="Group documents and study tools under a dedicated subject."
        >
          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label htmlFor="sub-name" className="mb-1.5 block text-xs font-medium">
                Subject name
              </label>
              <Input
                id="sub-name"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g. Organic Chemistry"
              />
            </div>
            <div>
              <label htmlFor="sub-desc" className="mb-1.5 block text-xs font-medium">
                Description (optional)
              </label>
              <Input
                id="sub-desc"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder="Course code, semester, or focus topics"
              />
            </div>
            <div>
              <label htmlFor="sub-color" className="mb-1.5 block text-xs font-medium">
                Accent tag
              </label>
              <Select
                id="sub-color"
                value={newColor}
                onChange={(e) => setNewColor(e.target.value as SubjectOut["color_key"])}
              >
                <option value="indigo">Indigo</option>
                <option value="violet">Violet</option>
                <option value="emerald">Emerald</option>
                <option value="amber">Amber</option>
                <option value="rose">Rose</option>
                <option value="sky">Sky</option>
              </Select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={submitting}>
                {submitting ? "Creating..." : "Create Subject"}
              </Button>
            </div>
          </form>
        </Dialog>

        <Dialog
          open={Boolean(editTarget)}
          onClose={() => setEditTarget(null)}
          title="Edit Subject"
          description="Update subject name or description."
          footer={
            <>
              <Button variant="secondary" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
              <Button
                disabled={!editName.trim()}
                onClick={async () => {
                  if (!accessToken || !workspaceId || !editTarget) return;
                  await apiClient.updateSubject(accessToken, workspaceId, editTarget.id, {
                    name: editName.trim(),
                    description: editDesc.trim(),
                  });
                  setEditTarget(null);
                  pushToast({ tone: "success", title: "Subject updated" });
                  await loadSubjects();
                }}
              >
                Save Changes
              </Button>
            </>
          }
        >
          <div className="space-y-3">
            <Input
              aria-label="Edit subject name"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
            />
            <Input
              aria-label="Edit subject description"
              placeholder="Description (optional)"
              value={editDesc}
              onChange={(e) => setEditDesc(e.target.value)}
            />
          </div>
        </Dialog>

        <Dialog
          open={Boolean(deleteTarget)}
          onClose={() => setDeleteTarget(null)}
          title="Delete Subject?"
          description={`Deleting "${deleteTarget?.name ?? ""}" detaches its documents into Unassigned without deleting your uploaded files.`}
          footer={
            <>
              <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
                Cancel
              </Button>
              <Button variant="destructive" onClick={handleConfirmDelete}>
                Delete Subject
              </Button>
            </>
          }
        >
          <p className="text-sm text-muted">This action cannot be undone.</p>
        </Dialog>
      </div>
    </StudentShell>
  );
}
