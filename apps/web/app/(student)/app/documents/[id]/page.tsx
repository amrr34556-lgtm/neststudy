"use client";

import { ArrowLeft, ExternalLink, MessageSquareText } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient, type DocumentOut } from "@/lib/api-client";

interface ExtractedChunk {
  chunk_no: number;
  page_start: number | null;
  section_path: string | null;
  text_content: string;
}

export default function DocumentWorkspacePage() {
  const params = useParams<{ id: string }>();
  const { accessToken } = useAuth();
  const [doc, setDoc] = useState<DocumentOut | null>(null);
  const [chunks, setChunks] = useState<ExtractedChunk[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !params.id) return;
    setError(null);
    Promise.all([
      apiClient.request<DocumentOut>(`/api/v1/documents/${params.id}`, { accessToken }),
      apiClient.request<{ chunks: ExtractedChunk[] }>(`/api/v1/documents/${params.id}/text`, {
        accessToken,
      }),
    ])
      .then(([docRes, textRes]) => {
        setDoc(docRes);
        setChunks(textRes.chunks);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Document not found.")
      );
  }, [accessToken, params.id]);

  async function handleOpenSource() {
    if (!accessToken || !doc) return;
    const res = await apiClient.getDocumentSourceUrl(accessToken, doc.id);
    const fullUrl = res.signed_url.startsWith("http")
      ? res.signed_url
      : `${apiClient.getBaseUrl()}${res.signed_url}`;
    window.open(fullUrl, "_blank", "noopener,noreferrer");
  }

  return (
    <StudentShell
      pageTitle={doc?.title ?? "Document Workspace"}
      breadcrumb="Workspace / Documents / Viewer"
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link href="/app/documents" className={buttonVariants({ variant: "ghost", size: "sm" })}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Library
          </Link>
          <div className="flex gap-2">
            {doc && (
              <Button variant="secondary" size="sm" onClick={handleOpenSource}>
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
                Open Signed Source
              </Button>
            )}
            <Link href="/app/chat" className={buttonVariants({ variant: "primary", size: "sm" })}>
              <MessageSquareText className="h-4 w-4" aria-hidden="true" />
              Chat with Document
            </Link>
          </div>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        {doc && (
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>{doc.title}</CardTitle>
                <Badge variant={doc.status === "ready" ? "success" : "warning"}>{doc.status}</Badge>
              </div>
              <CardDescription>
                Type: {doc.source_kind} · Pages: {doc.page_count ?? "N/A"} · Size:{" "}
                {doc.file_bytes ? `${(doc.file_bytes / 1024).toFixed(1)} KB` : "N/A"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {chunks.length === 0 ? (
                <Alert variant="info" title="No extracted text preview available">
                  Use &quot;Open Signed Source&quot; to download the original file or wait until
                  indexing reaches Ready state.
                </Alert>
              ) : (
                chunks.map((c) => (
                  <div
                    key={c.chunk_no}
                    className="rounded-xl border border-border bg-background p-4 text-sm"
                  >
                    <p className="mb-1 text-xs font-semibold uppercase text-primary">
                      {c.section_path ?? `Chunk ${c.chunk_no + 1}`}
                      {c.page_start ? ` · Page ${c.page_start}` : ""}
                    </p>
                    <p className="leading-relaxed text-foreground">{c.text_content}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </StudentShell>
  );
}
