"use client";

import { FileText, FileUp, FolderOpen, Plus } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { apiClient, type DashboardResponse } from "@/lib/api-client";

export default function StudentDashboardPage() {
  const { loading: authLoading, accessToken, me } = useAuth();
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const workspaceId = me?.workspace.id ?? null;

  useEffect(() => {
    if (!accessToken || !workspaceId) return;
    let active = true;
    setLoading(true);
    setError(null);
    apiClient
      .getDashboard(accessToken, workspaceId)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [accessToken, workspaceId]);

  return (
    <StudentShell pageTitle="Student Dashboard" breadcrumb="Workspace / Overview">
      <div className="space-y-6">
        {!authLoading && !accessToken && (
          <Alert variant="info" title="Sign in to view your workspace">
            Authenticate on{" "}
            <Link href="/login" className="font-semibold underline">
              Sign In
            </Link>{" "}
            to load your personal subjects, uploaded documents, and study activity.
          </Alert>
        )}

        {error && <Alert variant="error">{error}</Alert>}

        {/* Honest Summary Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {loading ? (
            Array.from({ length: 4 }).map((_, idx) => (
              <Card key={idx}>
                <CardHeader>
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-8 w-16" />
                </CardHeader>
              </Card>
            ))
          ) : (
            <>
              <Card>
                <CardHeader>
                  <CardDescription>Active Subjects</CardDescription>
                  <CardTitle className="text-3xl">{data?.subject_count ?? 0}</CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader>
                  <CardDescription>Documents Indexed</CardDescription>
                  <CardTitle className="text-3xl">{data?.ready_document_count ?? 0}</CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader>
                  <CardDescription>Processing Queue</CardDescription>
                  <CardTitle className="text-3xl">{data?.processing_document_count ?? 0}</CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader>
                  <CardDescription>Failed Ingestions</CardDescription>
                  <CardTitle className="text-3xl">{data?.failed_document_count ?? 0}</CardTitle>
                </CardHeader>
              </Card>
            </>
          )}
        </div>

        {/* Quick Actions */}
        <div className="flex flex-wrap gap-3">
          <Link href="/app/subjects" className={buttonVariants({ variant: "primary" })}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Manage Subjects
          </Link>
          <Link href="/app/documents/upload" className={buttonVariants({ variant: "secondary" })}>
            <FileUp className="h-4 w-4" aria-hidden="true" />
            Upload Documents
          </Link>
          <Link href="/app/documents" className={buttonVariants({ variant: "ghost" })}>
            <FileText className="h-4 w-4" aria-hidden="true" />
            Open Library
          </Link>
        </div>

        {/* Recent Subjects & Documents */}
        {data && data.subject_count === 0 && data.active_document_count === 0 ? (
          <EmptyState
            icon={<FolderOpen className="h-6 w-6" />}
            title="Start your first study workspace"
            description="Create a subject and upload your lecture notes or textbook PDFs to unlock cited AI answers, summaries, flashcards, and quizzes."
            action={
              <Link href="/app/subjects" className={buttonVariants({ variant: "primary" })}>
                Create First Subject
              </Link>
            }
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Recent Subjects</CardTitle>
                <CardDescription>Jump back into your organized courses.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {data?.recent_subjects.length ? (
                  data.recent_subjects.map((subject) => (
                    <Link
                      key={subject.id}
                      href={`/app/subjects/${subject.id}`}
                      className="flex items-center justify-between rounded-xl border border-border bg-background px-4 py-3 transition-colors hover:bg-selected/50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-foreground">
                          {subject.name}
                        </p>
                        <p className="text-xs text-muted">
                          {subject.document_count} document(s)
                        </p>
                      </div>
                      <Badge variant="default">Open</Badge>
                    </Link>
                  ))
                ) : (
                  <p className="text-sm text-muted">No active subjects yet.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recent Documents</CardTitle>
                <CardDescription>Latest uploads and ingestion statuses.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {data?.recent_documents.length ? (
                  data.recent_documents.map((doc) => (
                    <div
                      key={doc.id}
                      className="flex items-center justify-between rounded-xl border border-border bg-background px-4 py-3"
                    >
                      <p className="truncate text-sm font-medium text-foreground">{doc.title}</p>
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
                ) : (
                  <p className="text-sm text-muted">No uploaded documents yet.</p>
                )}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </StudentShell>
  );
}
