"use client";

import { ExternalLink, FileText, FileUp, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { apiClient, type DocumentOut } from "@/lib/api-client";

export default function DocumentLibraryPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<DocumentOut | null>(null);

  const loadDocs = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    setError(null);
    try {
      const res = await apiClient.listDocuments(accessToken, workspaceId, {
        search: search.trim() || undefined,
        status: statusFilter || undefined,
      });
      setDocs(res.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load documents.");
    }
  }, [accessToken, workspaceId, search, statusFilter]);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  async function handleOpenSource(doc: DocumentOut) {
    if (!accessToken) return;
    try {
      const res = await apiClient.getDocumentSourceUrl(accessToken, doc.id);
      const fullUrl = res.signed_url.startsWith("http")
        ? res.signed_url
        : `${apiClient.getBaseUrl()}${res.signed_url}`;
      window.open(fullUrl, "_blank", "noopener,noreferrer");
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Cannot open source",
        description: err instanceof Error ? err.message : "Signed URL unavailable.",
      });
    }
  }

  async function handleConfirmDelete() {
    if (!accessToken || !deleteTarget) return;
    try {
      await apiClient.deleteDocument(accessToken, deleteTarget.id);
      setDeleteTarget(null);
      pushToast({
        tone: "success",
        title: "Document deleted",
        description: "Retrieval and preview access revoked immediately.",
      });
      await loadDocs();
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not delete document.",
      });
    }
  }

  return (
    <StudentShell pageTitle="Document Library" breadcrumb="Workspace / Documents">
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="flex flex-1 flex-wrap gap-3">
            <div className="relative flex-1 min-w-[200px] max-w-sm">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                aria-hidden="true"
              />
              <Input
                aria-label="Search documents"
                placeholder="Search by filename..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>

            <div className="w-44">
              <Select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">All statuses</option>
                <option value="ready">Ready</option>
                <option value="queued">Queued</option>
                <option value="failed">Failed</option>
              </Select>
            </div>
          </div>

          <Link href="/app/documents/upload" className={buttonVariants({ variant: "primary" })}>
            <FileUp className="h-4 w-4" aria-hidden="true" />
            Upload Files
          </Link>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        {docs.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No documents found"
            description="Upload PDF, DOCX, TXT, or Markdown study materials to build your private RAG library."
            action={
              <Link href="/app/documents/upload" className={buttonVariants({ variant: "primary" })}>
                Upload First Document
              </Link>
            }
          />
        ) : (
          <TableContainer>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead scope="col">Title</TableHead>
                  <TableHead scope="col">Status</TableHead>
                  <TableHead scope="col">Pages</TableHead>
                  <TableHead scope="col">Size</TableHead>
                  <TableHead scope="col" className="text-right">
                    Actions
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {docs.map((doc) => (
                  <TableRow key={doc.id}>
                    <TableCell className="font-medium">
                      <Link href={`/app/documents/${doc.id}`} className="hover:text-primary hover:underline">
                        {doc.title}
                      </Link>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          doc.status === "ready"
                            ? "success"
                            : doc.status === "failed"
                              ? "error"
                              : "warning"
                        }
                      >
                        {doc.status}
                      </Badge>
                    </TableCell>
                    <TableCell>{doc.page_count ?? "—"}</TableCell>
                    <TableCell>
                      {doc.file_bytes ? `${(doc.file_bytes / 1024).toFixed(1)} KB` : "—"}
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Open ${doc.title}`}
                          onClick={() => handleOpenSource(doc)}
                        >
                          <ExternalLink className="h-4 w-4" aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Delete ${doc.title}`}
                          onClick={() => setDeleteTarget(doc)}
                        >
                          <Trash2 className="h-4 w-4 text-status-error-fg" aria-hidden="true" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}

        <Dialog
          open={Boolean(deleteTarget)}
          onClose={() => setDeleteTarget(null)}
          title="Delete document?"
          description={`Deleting "${deleteTarget?.title ?? ""}" immediately revokes retrieval, chunks, embeddings, and source preview access.`}
          footer={
            <>
              <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
                Cancel
              </Button>
              <Button variant="destructive" onClick={handleConfirmDelete}>
                Delete Permanently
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
