"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiClient } from "@/lib/api-client";

interface AdminDocRow {
  document_id: string;
  source_kind: string;
  status: string;
  file_bytes: number | null;
  failed_reason_code: string | null;
  latest_job_id: string | null;
}

export default function AdminDocumentsJobsPage() {
  const { accessToken, me } = useAuth();
  const [rows, setRows] = useState<AdminDocRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!accessToken) return;
    try {
      const data = await apiClient.request<AdminDocRow[]>("/api/v1/admin/documents", {
        accessToken,
      });
      setRows(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Admin privileges required.");
    }
  }, [accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  async function retryJob(jobId: string) {
    if (!accessToken) return;
    await apiClient.request(`/api/v1/admin/jobs/${jobId}/retry`, {
      method: "POST",
      accessToken,
    });
    await load();
  }

  return (
    <AdminShell pageTitle="Admin · Documents & Jobs">
      <div className="space-y-4">
        <Alert variant="info">
          Metadata-only view: private student file contents and extracted text are never exposed in
          the admin console.
        </Alert>
        {error && <Alert variant="error">{error}</Alert>}
        <TableContainer>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Document ID</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Error Code</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.document_id}>
                  <TableCell className="font-mono text-xs">{r.document_id.slice(0, 8)}…</TableCell>
                  <TableCell>{r.source_kind}</TableCell>
                  <TableCell>
                    <Badge variant={r.status === "ready" ? "success" : r.status === "failed" ? "error" : "warning"}>
                      {r.status}
                    </Badge>
                  </TableCell>
                  <TableCell>{r.failed_reason_code ?? "—"}</TableCell>
                  <TableCell className="text-right">
                    {r.status === "failed" && r.latest_job_id && (
                      <Button size="sm" variant="secondary" disabled={me?.admin_role === "support"} onClick={() => retryJob(r.latest_job_id!)}>
                        Retry Job
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </div>
    </AdminShell>
  );
}
