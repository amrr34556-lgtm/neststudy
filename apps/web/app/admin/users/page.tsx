"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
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
  const { accessToken, me } = useAuth();
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [targetUser, setTargetUser] = useState<AdminUserRow | null>(null);
  const [reason, setReason] = useState("");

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

  async function confirmStatusChange() {
    if (!accessToken || !targetUser || reason.trim().length < 5) return;
    const nextStatus = targetUser.account_status === "active" ? "suspended" : "active";
    await apiClient.request(`/api/v1/admin/users/${targetUser.user_id}/status`, {
      method: "POST",
      accessToken,
      body: { account_status: nextStatus, reason: reason.trim() },
    });
    setTargetUser(null);
    setReason("");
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
                    <Button
                      size="sm"
                      variant={u.account_status === "active" ? "destructive" : "secondary"}
                      disabled={me?.admin_role === "support" || u.user_id === me?.profile.user_id} onClick={() => {
                        setTargetUser(u);
                        setReason("");
                      }}
                    >
                      {u.account_status === "active" ? "Suspend" : "Reactivate"}
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>

        <Dialog
          open={Boolean(targetUser)}
          onClose={() => setTargetUser(null)}
          title={
            targetUser?.account_status === "active"
              ? `Suspend ${targetUser.display_name}?`
              : `Reactivate ${targetUser?.display_name ?? ""}?`
          }
          description="Provide an audit reason (minimum 5 characters). This action is permanently logged."
          footer={
            <>
              <Button variant="secondary" onClick={() => setTargetUser(null)}>
                Cancel
              </Button>
              <Button
                variant={targetUser?.account_status === "active" ? "destructive" : "primary"}
                disabled={reason.trim().length < 5}
                onClick={confirmStatusChange}
              >
                Confirm Action
              </Button>
            </>
          }
        >
          <Input
            aria-label="Audit reason"
            placeholder="e.g. Abuse investigation ticket #104"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </Dialog>
      </div>
    </AdminShell>
  );
}
