"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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

interface AdminUserRow {
  user_id: string;
  display_name: string;
  account_status: "active" | "suspended";
  plan_code: string;
}

export default function AdminUsersPage() {
  const { accessToken } = useAuth();
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!accessToken) return;
    setError(null);
    try {
      const q = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
      const list = await apiClient.request<AdminUserRow[]>(`/api/v1/admin/users${q}`, {
        accessToken,
      });
      setUsers(list);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Admin privileges required.");
    }
  }, [accessToken, search]);

  useEffect(() => {
    void load();
  }, [load]);

  async function toggleStatus(u: AdminUserRow) {
    if (!accessToken) return;
    const nextStatus = u.account_status === "active" ? "suspended" : "active";
    await apiClient.request(`/api/v1/admin/users/${u.user_id}/status`, {
      method: "POST",
      accessToken,
      body: {
        account_status: nextStatus,
        reason: `Admin console ${nextStatus} action`,
      },
    });
    await load();
  }

  return (
    <AdminShell pageTitle="Admin · Users">
      <div className="space-y-4">
        <Input
          placeholder="Search user name or UUID..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="max-w-sm"
        />
        {error && <Alert variant="error">{error}</Alert>}
        <TableContainer>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>User</TableHead>
                <TableHead>Plan</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {users.map((u) => (
                <TableRow key={u.user_id}>
                  <TableCell className="font-medium">{u.display_name}</TableCell>
                  <TableCell className="uppercase">{u.plan_code}</TableCell>
                  <TableCell>
                    <Badge variant={u.account_status === "active" ? "success" : "error"}>
                      {u.account_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <Button size="sm" variant="secondary" onClick={() => toggleStatus(u)}>
                      {u.account_status === "active" ? "Suspend" : "Reactivate"}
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
