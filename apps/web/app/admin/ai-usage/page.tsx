"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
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

export default function AdminAiUsagePage() {
  const { accessToken } = useAuth();
  const [settings, setSettings] = useState<AdminSettingsData | null>(null);
  const [cap, setCap] = useState("50");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken) return;
    apiClient
      .request<AdminSettingsData>("/api/v1/admin/settings", { accessToken })
      .then((res) => {
        setSettings(res);
        setCap(String(res.ai_monthly_cost_cap_usd));
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Admin privileges required.")
      );
  }, [accessToken]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || reason.trim().length < 5) return;
    await apiClient.request("/api/v1/admin/settings", {
      method: "PATCH",
      accessToken,
      body: { ai_monthly_cost_cap_usd: Number(cap), reason: reason.trim() },
    });
    const refreshed = await apiClient.request<AdminSettingsData>("/api/v1/admin/settings", {
      accessToken,
    });
    setSettings(refreshed);
    setReason("");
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
              Primary: {settings?.ai_primary_provider ?? "openai"} · Fallback:{" "}
              {settings?.ai_fallback_provider ?? "gemini"}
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

            <form onSubmit={handleSave} className="grid max-w-lg gap-3 pt-2">
              <Input
                type="number"
                min={0}
                value={cap}
                onChange={(e) => setCap(e.target.value)}
                aria-label="Monthly AI cost cap USD"
              />
              <Input
                placeholder="Audit reason for change (min 5 chars)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                required
              />
              <Button type="submit" disabled={!accessToken || reason.trim().length < 5}>
                Save Audited Settings
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </AdminShell>
  );
}
