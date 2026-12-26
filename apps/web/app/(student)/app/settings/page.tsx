"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { apiClient, type PreferencesOut } from "@/lib/api-client";

export default function SettingsPage() {
  const router = useRouter();
  const { accessToken, email, me, refreshMe, signOut } = useAuth();
  const { pushToast } = useToast();

  const [displayName, setDisplayName] = useState(me?.profile.display_name ?? "");
  const [timezone, setTimezone] = useState(me?.profile.timezone ?? "UTC");
  const [learningLevel, setLearningLevel] = useState<PreferencesOut["learning_level"]>(
    me?.preferences.learning_level ?? "university"
  );
  const [responseStyle, setResponseStyle] = useState<PreferencesOut["response_style"]>(
    me?.preferences.response_style ?? "balanced"
  );
  const [saving, setSaving] = useState(false);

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
                <Button type="submit" disabled={saving}>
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
              <CardTitle>Security &amp; Session</CardTitle>
              <Badge variant="default">MVP Auth</Badge>
            </div>
            <CardDescription>
              Manage active authentication session and account security controls.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Alert variant="info" title="Multi-factor authentication (MFA)">
              MFA enrollment is not yet enabled in MVP. Do not expect simulated MFA prompts; it
              will be added in a dedicated security release.
            </Alert>
            <Button
              variant="secondary"
              onClick={async () => {
                await signOut();
                router.push("/login");
              }}
            >
              Sign Out
            </Button>
          </CardContent>
        </Card>
      </div>
    </StudentShell>
  );
}
