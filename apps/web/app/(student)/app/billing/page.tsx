"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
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

interface InvoiceItem {
  id: string;
  currency: string;
  amount_minor: number;
  status: string;
  issued_at: string;
}

export default function BillingPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [sub, setSub] = useState<SubscriptionData | null>(null);
  const [buckets, setBuckets] = useState<UsageBucket[]>([]);
  const [invoices, setInvoices] = useState<InvoiceItem[]>([]);

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const [subRes, usageRes, invRes] = await Promise.all([
      apiClient.request<SubscriptionData>(`/api/v1/workspaces/${workspaceId}/billing/subscription`, {
        accessToken,
      }),
      apiClient.request<{ buckets: UsageBucket[] }>(
        `/api/v1/workspaces/${workspaceId}/billing/usage`,
        { accessToken }
      ),
      apiClient.request<InvoiceItem[]>(`/api/v1/workspaces/${workspaceId}/billing/invoices`, {
        accessToken,
      }),
    ]);
    setSub(subRes);
    setBuckets(usageRes.buckets);
    setInvoices(invRes);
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

  async function openBillingPortal() {
    if (!accessToken || !workspaceId) return;
    const res = await apiClient.request<{ portal_url: string; provider: string }>(
      `/api/v1/workspaces/${workspaceId}/billing/portal`,
      { method: "POST", accessToken }
    );
    pushToast({
      tone: "info",
      title: "Sandbox billing portal",
      description: `Provider: ${res.provider} (${res.portal_url})`,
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
            <Button variant="ghost" onClick={openBillingPortal} disabled={!accessToken}>
              Manage Billing Portal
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
                      style={{
                        width: `${Math.min(100, Math.round((b.consumed / Math.max(1, b.limit)) * 100))}%`,
                      }}
                    />
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Invoices</CardTitle>
            <CardDescription>Verified billing receipts mirrored from the payment provider.</CardDescription>
          </CardHeader>
          <CardContent>
            {invoices.length === 0 ? (
              <p className="text-sm text-muted">No invoices recorded for this workspace.</p>
            ) : (
              <TableContainer>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Invoice ID</TableHead>
                      <TableHead>Amount</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {invoices.map((inv) => (
                      <TableRow key={inv.id}>
                        <TableCell className="font-mono text-xs">{inv.id}</TableCell>
                        <TableCell>
                          {inv.currency} {(inv.amount_minor / 100).toFixed(2)}
                        </TableCell>
                        <TableCell>
                          <Badge variant="success">{inv.status}</Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
