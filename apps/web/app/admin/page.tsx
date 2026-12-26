"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface OverviewData {
  users_total: number;
  users_suspended: number;
  workspaces_total: number;
  documents_total: number;
  documents_ready: number;
  documents_failed: number;
  paid_subscriptions_active: number;
  audit_events_count: number;
}

export default function AdminOverviewPage() {
  const { accessToken } = useAuth();
  const [data, setData] = useState<OverviewData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken) return;
    apiClient
      .request<OverviewData>("/api/v1/admin/overview", { accessToken })
      .then(setData)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Admin access required.")
      );
  }, [accessToken]);

  return (
    <AdminShell pageTitle="Admin Overview">
      <div className="space-y-6">
        {!accessToken && (
          <Alert variant="warning" title="Platform administrator authentication required">
            Sign in with a server-provisioned platform admin account to view operational metrics.
          </Alert>
        )}
        {error && <Alert variant="error">{error}</Alert>}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader>
              <CardDescription>Total Users</CardDescription>
              <CardTitle className="text-3xl">{data?.users_total ?? 0}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Documents Indexed</CardDescription>
              <CardTitle className="text-3xl">{data?.documents_ready ?? 0}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Active Paid Subscriptions</CardDescription>
              <CardTitle className="text-3xl">{data?.paid_subscriptions_active ?? 0}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Audit Events</CardDescription>
              <CardTitle className="text-3xl">{data?.audit_events_count ?? 0}</CardTitle>
            </CardHeader>
          </Card>
        </div>
      </div>
    </AdminShell>
  );
}
