"use client";

import { CheckCircle2, FileUp, Trash2, UploadCloud } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { apiClient, type SubjectOut } from "@/lib/api-client";

const ALLOWED_EXT = [".pdf", ".docx", ".pptx", ".txt", ".md"];
const MAX_BYTES = 25 * 1024 * 1024;

interface QueuedFile {
  id: string;
  file: File;
  status: "queued" | "uploading" | "ready" | "failed";
  message?: string;
}

export default function UploadDocumentsPage() {
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [subjects, setSubjects] = useState<SubjectOut[]>([]);
  const [selectedSubjectId, setSelectedSubjectId] = useState<string>("");
  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [uploadingAll, setUploadingAll] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const preselected = new URLSearchParams(window.location.search).get("subjectId");
      if (preselected) setSelectedSubjectId(preselected);
    }
  }, []);

  useEffect(() => {
    if (!accessToken || !workspaceId) return;
    apiClient
      .listSubjects(accessToken, workspaceId)
      .then((res) => setSubjects(res.items))
      .catch(() => {});
  }, [accessToken, workspaceId]);

  function addFiles(files: FileList | null) {
    if (!files) return;
    const next: QueuedFile[] = [];
    for (const file of Array.from(files)) {
      const lower = file.name.toLowerCase();
      const validExt = ALLOWED_EXT.some((ext) => lower.endsWith(ext));
      if (!validExt) {
        next.push({
          id: `${file.name}-${Date.now()}-${Math.random()}`,
          file,
          status: "failed",
          message: "Unsupported file type. Allowed: PDF (text), DOCX, PPTX, TXT, Markdown.",
        });
        continue;
      }
      if (file.size > MAX_BYTES) {
        next.push({
          id: `${file.name}-${Date.now()}-${Math.random()}`,
          file,
          status: "failed",
          message: "File exceeds the 25 MB upload limit.",
        });
        continue;
      }
      next.push({
        id: `${file.name}-${Date.now()}-${Math.random()}`,
        file,
        status: "queued",
      });
    }
    setQueue((prev) => [...prev, ...next]);
  }

  async function processQueue() {
    if (!accessToken || !workspaceId) return;
    setUploadingAll(true);
    try {
      for (const item of queue) {
        if (item.status !== "queued") continue;
        setQueue((prev) =>
          prev.map((q) => (q.id === item.id ? { ...q, status: "uploading", message: undefined } : q))
        );
        try {
          const mime =
            item.file.type ||
            (item.file.name.toLowerCase().endsWith(".md") ? "text/markdown" : "text/plain");
          const session = await apiClient.createUploadSession(
            accessToken,
            workspaceId,
            {
              filename: item.file.name,
              file_bytes: item.file.size,
              mime_type: mime,
              subject_id: selectedSubjectId || null,
            },
            item.id
          );

          const uploadUrl = session.signed_upload_url.startsWith("http")
            ? session.signed_upload_url
            : `${apiClient.getBaseUrl()}${session.signed_upload_url}`;

          const sessionPath = `/api/v1/uploads/${session.upload_id}/content`;
          const putRes = await fetch(uploadUrl, {
            method: "PUT",
            body: item.file,
            redirect: "error",
            headers: session.signed_upload_url === sessionPath
              ? { Authorization: `Bearer ${accessToken}` }
              : undefined,
          });
          if (!putRes.ok) {
            throw new Error("Signed storage upload failed.");
          }

          const completed = await apiClient.completeUpload(accessToken, session.upload_id);
          setQueue((prev) =>
            prev.map((q) =>
              q.id === item.id
                ? {
                    ...q,
                    status: completed.status === "ready" ? "ready" : "failed",
                    message:
                      completed.status === "ready"
                        ? "Indexed and ready for retrieval."
                        : `Document status: ${completed.status}`,
                  }
                : q
            )
          );
        } catch (err: unknown) {
          setQueue((prev) =>
            prev.map((q) =>
              q.id === item.id
                ? {
                    ...q,
                    status: "failed",
                    message: err instanceof Error ? err.message : "Upload failed.",
                  }
                : q
            )
          );
        }
      }
    } finally {
      setUploadingAll(false);
    }
  }

  return (
    <StudentShell pageTitle="Upload Documents" breadcrumb="Workspace / Documents / Upload">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Add Study Material</CardTitle>
            <CardDescription>
              Supported formats: text-based PDF, DOCX, TXT, and Markdown (up to 25 MB). Scanned
              image-only PDFs without extractable text are rejected clearly until OCR is enabled.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="max-w-sm">
              <label htmlFor="upload-subject" className="mb-1.5 block text-xs font-medium">
                Assign to subject (optional)
              </label>
              <Select
                id="upload-subject"
                value={selectedSubjectId}
                onChange={(e) => setSelectedSubjectId(e.target.value)}
              >
                <option value="">Unassigned</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>

            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                addFiles(e.dataTransfer.files);
              }}
              className="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-border bg-surface-subtle px-6 py-10 text-center"
            >
              <UploadCloud className="h-10 w-10 text-primary" aria-hidden="true" />
              <p className="mt-3 text-sm font-semibold text-foreground">
                Drag and drop study files here, or browse from your device
              </p>
              <p className="mt-1 text-xs text-muted">PDF (text), DOCX, PPTX, TXT, MD · Max 25 MB</p>
              <input
                ref={inputRef}
                type="file"
                multiple
                accept=".pdf,.docx,.pptx,.txt,.md"
                className="sr-only"
                onChange={(e) => addFiles(e.target.files)}
              />
              <Button
                variant="secondary"
                className="mt-4"
                onClick={() => inputRef.current?.click()}
              >
                <FileUp className="h-4 w-4" aria-hidden="true" />
                Choose Files
              </Button>
            </div>

            {!accessToken && (
              <Alert variant="warning">
                Sign in to upload and index documents into your private workspace.
              </Alert>
            )}

            {queue.length > 0 && (
              <div className="space-y-3 pt-2">
                {queue.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-3 rounded-xl border border-border bg-background px-4 py-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">
                        {item.file.name}
                      </p>
                      <p className="text-xs text-muted">
                        {(item.file.size / 1024).toFixed(1)} KB
                        {item.message ? ` · ${item.message}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={
                          item.status === "ready"
                            ? "success"
                            : item.status === "failed"
                              ? "error"
                              : "warning"
                        }
                      >
                        {item.status === "ready" && (
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        )}
                        {item.status}
                      </Badge>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={`Remove ${item.file.name}`}
                        onClick={() =>
                          setQueue((prev) => prev.filter((q) => q.id !== item.id))
                        }
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    </div>
                  </div>
                ))}

                <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                  <Link href="/app/documents" className={buttonVariants({ variant: "ghost" })}>
                    View Document Library
                  </Link>
                  <Button
                    onClick={processQueue}
                    disabled={
                      uploadingAll ||
                      !accessToken ||
                      !queue.some((q) => q.status === "queued")
                    }
                  >
                    {uploadingAll ? "Uploading & Indexing..." : "Upload & Index Files"}
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
