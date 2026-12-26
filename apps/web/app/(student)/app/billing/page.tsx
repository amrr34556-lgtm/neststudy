"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast";
import { apiClient } from "@/lib/api-client";

interface SubscriptionData {
  plan_code: string;
  interval: string;
  status: string;
  current_period_end: string;
  cancel_at_period_end: boolean;
}

interface UsageBucket {
  metric: string;
  consumed: number;
  limit: number;
}

export default function BillingPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [sub, setSub] = useState<SubscriptionData | null>(null);
  const [buckets, setBuckets] = useState<UsageBucket[]>([]);

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const [subRes, usageRes] = await Promise.all([
      apiClient.request<SubscriptionData>(`/api/v1/workspaces/${workspaceId}/billing/subscription`, {
        accessToken,
      }),
      apiClient.request<{ buckets: UsageBucket[] }>(
        `/api/v1/workspaces/${workspaceId}/billing/usage`,
        { accessToken }
      ),
    ]);
    setSub(subRes);
    setBuckets(usageRes.buckets);
  }, [accessToken, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function startSandboxCheckout(planCode: "plus" | "pro", interval: "month" | "year") {
    if (!accessToken || !workspaceId) return;
    const res = await apiClient.request<{ checkout_url: string; status: string }>(
      `/api/v1/workspaces/${workspaceId}/billing/checkout`,
      {
        method: "POST",
        accessToken,
        body: { plan_code: planCode, interval },
      }
    );
    pushToast({
      tone: "info",
      title: "Sandbox checkout created",
      description: `Status: ${res.status}. Entitlements activate only after verified webhook delivery.`,
    });
  }

  return (
    <StudentShell pageTitle="Billing & Usage" breadcrumb="Workspace / Billing">
      <div className="space-y-6">
        <Alert variant="warning" title="Sandbox billing mode">
          Live merchant payments are disabled until owner commercial approval. Paid entitlements
          update strictly from server-verified webhooks, never client redirects.
        </Alert>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Current Subscription</CardTitle>
              <Badge variant={sub?.status === "active" ? "success" : "default"}>
                {sub?.status ?? "free"}
              </Badge>
            </div>
            <CardDescription>
              Plan: <strong className="uppercase">{sub?.plan_code ?? "free"}</strong> (
              {sub?.interval ?? "month"}ly)
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button onClick={() => startSandboxCheckout("plus", "month")} disabled={!accessToken}>
              Upgrade to Plus (Monthly Sandbox)
            </Button>
            <Button
              variant="secondary"
              onClick={() => startSandboxCheckout("pro", "year")}
              disabled={!accessToken}
            >
              Upgrade to Pro (Yearly Sandbox)
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quota Usage</CardTitle>
            <CardDescription>Server-enforced workspace entitlements for the current period.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {buckets.length === 0 ? (
              <p className="text-sm text-muted">Sign in to inspect workspace quota consumption.</p>
            ) : (
              buckets.map((b) => (
                <div key={b.metric} className="space-y-1">
                  <div className="flex justify-between text-xs font-medium">
                    <span>{b.metric}</span>
                    <span>
                      {b.consumed} / {b.limit}
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-selected">
                    <div
                      className="h-full bg-primary"
                      style={{ width: `${Math.min(100, Math.round((b.consumed / Math.max(1, b.limit)) * 100))}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
