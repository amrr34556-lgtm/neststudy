"use client";

import { Download, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { apiClient, type PreferencesOut } from "@/lib/api-client";

export default function SettingsPage() {
  const router = useRouter();
  const { accessToken, email, me, refreshMe, signOut } = useAuth();
  const { pushToast } = useToast();

  const [displayName, setDisplayName] = useState("");
  const [timezone, setTimezone] = useState("UTC");
  const [learningLevel, setLearningLevel] = useState<PreferencesOut["learning_level"]>("university");
  const [responseStyle, setResponseStyle] = useState<PreferencesOut["response_style"]>("balanced");
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState("");

  useEffect(() => {
    if (!me) return;
    setDisplayName(me.profile.display_name);
    setTimezone(me.profile.timezone);
    setLearningLevel(me.preferences.learning_level);
    setResponseStyle(me.preferences.response_style);
  }, [me]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!accessToken) {
      pushToast({
        tone: "error",
        title: "Not signed in",
        description: "Sign in to persist profile and preference changes.",
      });
      return;
    }
    setSaving(true);
    try {
      await Promise.all([
        apiClient.updateMe(accessToken, {
          display_name: displayName.trim() || undefined,
          timezone: timezone.trim() || undefined,
        }),
        apiClient.updatePreferences(accessToken, {
          learning_level: learningLevel,
          response_style: responseStyle,
        }),
      ]);
      await refreshMe();
      pushToast({ tone: "success", title: "Settings saved" });
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Save failed",
        description: err instanceof Error ? err.message : "Could not update settings.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleExportData() {
    if (!accessToken) return;
    setExporting(true);
    try {
      const data = await apiClient.request<Record<string, unknown>>("/api/v1/account/export", {
        method: "POST",
        accessToken,
      });
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "studynest-workspace-export.json";
      a.click();
      URL.revokeObjectURL(url);
      pushToast({ tone: "success", title: "Workspace data exported" });
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Export failed",
        description: err instanceof Error ? err.message : "Could not export workspace data.",
      });
    } finally {
      setExporting(false);
    }
  }

  async function handleRequestDeletion() {
    if (!accessToken || deleteConfirmText !== "DELETE") return;
    try {
      const res = await apiClient.request<{ notice: string }>("/api/v1/account/deletion", {
        method: "POST",
        accessToken,
      });
      setDeleteOpen(false);
      setDeleteConfirmText("");
      pushToast({
        tone: "info",
        title: "Account deletion requested",
        description: res.notice,
      });
    } catch (err: unknown) {
      pushToast({
        tone: "error",
        title: "Deletion request failed",
        description: err instanceof Error ? err.message : "Could not submit deletion request.",
      });
    }
  }

  return (
    <StudentShell pageTitle="Account Settings" breadcrumb="Workspace / Settings">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Profile &amp; Study Preferences</CardTitle>
            <CardDescription>
              Signed in as {email ?? "guest (authenticate to sync settings with API)"}.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSave} className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="set-name" className="mb-1.5 block text-xs font-medium">
                  Display name
                </label>
                <Input
                  id="set-name"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="set-tz" className="mb-1.5 block text-xs font-medium">
                  Timezone
                </label>
                <Input
                  id="set-tz"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="set-level" className="mb-1.5 block text-xs font-medium">
                  Learning level
                </label>
                <Select
                  id="set-level"
                  value={learningLevel}
                  onChange={(e) =>
                    setLearningLevel(e.target.value as PreferencesOut["learning_level"])
                  }
                >
                  <option value="high_school">High School</option>
                  <option value="university">University</option>
                  <option value="graduate">Graduate</option>
                  <option value="self_paced">Self-Paced</option>
                </Select>
              </div>
              <div>
                <label htmlFor="set-style" className="mb-1.5 block text-xs font-medium">
                  AI response style
                </label>
                <Select
                  id="set-style"
                  value={responseStyle}
                  onChange={(e) =>
                    setResponseStyle(e.target.value as PreferencesOut["response_style"])
                  }
                >
                  <option value="concise">Concise</option>
                  <option value="balanced">Balanced</option>
                  <option value="detailed">Detailed</option>
                  <option value="socratic">Socratic</option>
                </Select>
              </div>

              <div className="sm:col-span-2 flex justify-end pt-2">
                <Button type="submit" disabled={saving || !accessToken}>
                  {saving ? "Saving..." : "Save Changes"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Switch theme instantly without reloading your workspace.</CardDescription>
          </CardHeader>
          <CardContent>
            <ThemeSwitcher />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>Privacy, Data Export &amp; Security</CardTitle>
              <Badge variant="default">MVP Auth</Badge>
            </div>
            <CardDescription>
              Export your workspace metadata, manage your session, or request account deletion.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Alert variant="info" title="Multi-factor authentication (MFA)">
              MFA enrollment is not yet enabled in MVP. It will be added in a dedicated security
              release.
            </Alert>
            <div className="flex flex-wrap gap-3">
              <Button variant="secondary" onClick={handleExportData} disabled={!accessToken || exporting}>
                <Download className="h-4 w-4" aria-hidden="true" />
                {exporting ? "Exporting..." : "Export Workspace JSON"}
              </Button>
              <Button
                variant="secondary"
                onClick={async () => {
                  await signOut();
                  router.push("/login");
                }}
              >
                Sign Out
              </Button>
              <Button
                variant="destructive"
                onClick={() => setDeleteOpen(true)}
                disabled={!accessToken}
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                Request Account Deletion
              </Button>
            </div>
          </CardContent>
        </Card>

        <Dialog
          open={deleteOpen}
          onClose={() => setDeleteOpen(false)}
          title="Request permanent account deletion"
          description="Type DELETE to confirm. Your documents, chunks, embeddings, notes, flashcards, and quizzes will be queued for purge. Minimal billing audit records are retained per policy."
          footer={
            <>
              <Button variant="secondary" onClick={() => setDeleteOpen(false)}>
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={deleteConfirmText !== "DELETE"}
                onClick={handleRequestDeletion}
              >
                Confirm Deletion Request
              </Button>
            </>
          }
        >
          <Input
            aria-label="Type DELETE to confirm"
            placeholder="Type DELETE"
            value={deleteConfirmText}
            onChange={(e) => setDeleteConfirmText(e.target.value)}
          />
        </Dialog>
      </div>
    </StudentShell>
  );
}
