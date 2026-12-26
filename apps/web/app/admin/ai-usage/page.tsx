"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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

interface AdminSettingsData {
  ai_primary_provider: string;
  ai_fallback_provider: string;
  ai_monthly_cost_cap_usd: number;
  config_version: number;
  openai_key_configured: boolean;
  gemini_key_configured: boolean;
  cost_estimate_disclaimer: string;
}

interface AuditEntry {
  id: string;
  action: string;
  resource_type: string;
  reason: string | null;
  result: string;
  created_at: string;
}

export default function AdminAiUsagePage() {
  const { accessToken, me } = useAuth();
  const [settings, setSettings] = useState<AdminSettingsData | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [cap, setCap] = useState("50");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!accessToken) return;
    try {
      const [sRes, aRes] = await Promise.all([
        apiClient.request<AdminSettingsData>("/api/v1/admin/settings", { accessToken }),
        apiClient.request<AuditEntry[]>("/api/v1/admin/audit?limit=25", { accessToken }),
      ]);
      setSettings(sRes);
      setCap(String(sRes.ai_monthly_cost_cap_usd));
      setAuditLogs(aRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Admin privileges required.");
    }
  }, [accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || reason.trim().length < 5) return;
    await apiClient.request("/api/v1/admin/settings", {
      method: "PATCH",
      accessToken,
      body: { ai_monthly_cost_cap_usd: Number(cap), reason: reason.trim() },
    });
    setReason("");
    await load();
  }

  return (
    <AdminShell pageTitle="Admin · AI Usage & Settings">
      <div className="space-y-6">
        {error && <Alert variant="error">{error}</Alert>}
        <Alert variant="info">
          {settings?.cost_estimate_disclaimer ??
            "Provider cost figures are estimates until verified against vendor invoices. Raw API keys are never stored or displayed in the browser."}
        </Alert>

        <Card>
          <CardHeader>
            <CardTitle>Provider Configuration (v{settings?.config_version ?? 1})</CardTitle>
            <CardDescription>
              Primary: {settings?.ai_primary_provider ?? "gemini"} · Fallback:{" "}
              {settings?.ai_fallback_provider ?? "none"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Badge variant={settings?.openai_key_configured ? "success" : "warning"}>
                OpenAI Key: {settings?.openai_key_configured ? "Configured" : "Not Set"}
              </Badge>
              <Badge variant={settings?.gemini_key_configured ? "success" : "warning"}>
                Gemini Key: {settings?.gemini_key_configured ? "Configured" : "Not Set"}
              </Badge>
            </div>

            <p className="text-sm text-muted">
              Monthly AI budget (USD). This value is recorded for review. Provider charges are not capped automatically.
            </p>
            <form onSubmit={handleSave} className="grid max-w-lg gap-3 pt-2">
              <Input
                type="number"
                min={0}
                value={cap}
                onChange={(e) => setCap(e.target.value)}
                aria-label="Monthly AI budget reference in USD"
              />
              <Input
                placeholder="Audit reason for change (min 5 chars)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                required
              />
              <Button type="submit" disabled={!accessToken || me?.admin_role !== "super_admin" || reason.trim().length < 5}>
                Save Audited Settings
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Append-Only Audit Log</CardTitle>
            <CardDescription>Recent administrative configuration and account actions.</CardDescription>
          </CardHeader>
          <CardContent>
            {auditLogs.length === 0 ? (
              <p className="text-sm text-muted">No audit events recorded yet.</p>
            ) : (
              <TableContainer>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Action</TableHead>
                      <TableHead>Resource</TableHead>
                      <TableHead>Reason</TableHead>
                      <TableHead>Result</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {auditLogs.map((log) => (
                      <TableRow key={log.id}>
                        <TableCell className="font-mono text-xs">{log.action}</TableCell>
                        <TableCell>{log.resource_type}</TableCell>
                        <TableCell>{log.reason ?? "—"}</TableCell>
                        <TableCell>
                          <Badge variant="success">{log.result}</Badge>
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
    </AdminShell>
  );
}
