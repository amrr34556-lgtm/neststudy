"use client";

import { ArrowLeft, FileUp } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient, type DocumentOut, type SubjectOut } from "@/lib/api-client";

export default function SubjectDetailPage() {
  const params = useParams<{ id: string }>();
  const subjectId = params.id;
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;

  const [subject, setSubject] = useState<SubjectOut | null>(null);
  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !workspaceId || !subjectId) return;
    let active = true;
    Promise.all([
      apiClient.getSubject(accessToken, workspaceId, subjectId),
      apiClient.listDocuments(accessToken, workspaceId, { subject_id: subjectId }),
    ])
      .then(([sub, docRes]) => {
        if (!active) return;
        setSubject(sub);
        setDocs(docRes.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Could not load subject.");
      });
    return () => {
      active = false;
    };
  }, [accessToken, workspaceId, subjectId]);

  return (
    <StudentShell
      pageTitle={subject?.name ?? "Subject Detail"}
      breadcrumb="Workspace / Subjects / Detail"
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link href="/app/subjects" className={buttonVariants({ variant: "ghost", size: "sm" })}>
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            All Subjects
          </Link>
          <Link
            href={`/app/documents/upload?subjectId=${subjectId}`}
            className={buttonVariants({ variant: "primary", size: "sm" })}
          >
            <FileUp className="h-4 w-4" aria-hidden="true" />
            Upload to Subject
          </Link>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        <Card>
          <CardHeader>
            <CardTitle>{subject?.name ?? "Subject"}</CardTitle>
            <CardDescription>
              {subject?.description ?? "Documents linked to this subject workspace."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {docs.length === 0 ? (
              <p className="text-sm text-muted">
                No documents uploaded to this subject yet. Upload PDF, DOCX, TXT, or Markdown files
                to begin indexing.
              </p>
            ) : (
              docs.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-border bg-background px-4 py-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-foreground">{doc.title}</p>
                    <p className="text-xs text-muted">
                      {doc.page_count ? `${doc.page_count} page(s)` : "Pending extraction"}
                    </p>
                  </div>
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
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
