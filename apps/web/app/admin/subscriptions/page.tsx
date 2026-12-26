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

interface AdminSubRow {
  workspace_id: string;
  plan_code: string;
  interval: string;
  provider: string;
  status: string;
}

export default function AdminSubscriptionsPage() {
  const { accessToken, me } = useAuth();
  const [rows, setRows] = useState<AdminSubRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!accessToken) return;
    try {
      const data = await apiClient.request<AdminSubRow[]>("/api/v1/admin/subscriptions", {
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

  async function reconcile(workspaceId: string) {
    if (!accessToken) return;
    await apiClient.request(`/api/v1/admin/billing/${workspaceId}/reconcile`, {
      method: "POST",
      accessToken,
    });
    await load();
  }

  return (
    <AdminShell pageTitle="Admin · Subscriptions">
      <div className="space-y-4">
        {error && <Alert variant="error">{error}</Alert>}
        <TableContainer>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Workspace</TableHead>
                <TableHead>Plan</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Provider</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.workspace_id}>
                  <TableCell className="font-mono text-xs">{r.workspace_id.slice(0, 8)}…</TableCell>
                  <TableCell className="uppercase">{r.plan_code} ({r.interval})</TableCell>
                  <TableCell>
                    <Badge variant={r.status === "active" ? "success" : "default"}>{r.status}</Badge>
                  </TableCell>
                  <TableCell>{r.provider}</TableCell>
                  <TableCell className="text-right">
                    <Button size="sm" variant="secondary" disabled={me?.admin_role !== "super_admin"} onClick={() => reconcile(r.workspace_id)}>
                      Reconcile
                    </Button>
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
