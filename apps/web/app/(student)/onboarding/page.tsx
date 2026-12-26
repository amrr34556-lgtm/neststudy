"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { apiClient, type PreferencesOut } from "@/lib/api-client";

export default function OnboardingPage() {
  const router = useRouter();
  const { accessToken, me, refreshMe } = useAuth();
  const [displayName, setDisplayName] = useState(me?.profile.display_name ?? "");
  const [learningLevel, setLearningLevel] = useState<PreferencesOut["learning_level"]>(
    me?.preferences.learning_level ?? "university"
  );
  const [responseStyle, setResponseStyle] = useState<PreferencesOut["response_style"]>(
    me?.preferences.response_style ?? "balanced"
  );
  const [timezone, setTimezone] = useState(
    me?.profile.timezone ??
      (typeof Intl !== "undefined" ? Intl.DateTimeFormat().resolvedOptions().timeZone : "UTC")
  );
  const [dailyGoal, setDailyGoal] = useState(me?.preferences.daily_goal_minutes ?? 30);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!me) return;
    setDisplayName((prev) => prev || me.profile.display_name);
    setLearningLevel(me.preferences.learning_level);
    setResponseStyle(me.preferences.response_style);
    if (me.profile.timezone) setTimezone(me.profile.timezone);
    setDailyGoal(me.preferences.daily_goal_minutes);
  }, [me]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!accessToken) {
      setError("Sign in first to save your onboarding preferences.");
      return;
    }
    setSaving(true);
    try {
      await apiClient.submitOnboarding(accessToken, {
        display_name: displayName.trim() || undefined,
        timezone,
        learning_level: learningLevel,
        response_style: responseStyle,
        daily_goal_minutes: dailyGoal,
      });
      await refreshMe();
      router.push("/app");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save onboarding.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <AuthShell
      title="Personalize your study workspace"
      subtitle="Optional preferences help tailor explanations and study goals. You can change these anytime."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <Alert variant="error">{error}</Alert>}

        <div>
          <label htmlFor="ob-name" className="mb-1.5 block text-xs font-medium">
            Display name
          </label>
          <Input
            id="ob-name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="How should StudyNest address you?"
          />
        </div>

        <div>
          <label htmlFor="ob-level" className="mb-1.5 block text-xs font-medium">
            Learning level
          </label>
          <Select
            id="ob-level"
            value={learningLevel}
            onChange={(e) =>
              setLearningLevel(e.target.value as PreferencesOut["learning_level"])
            }
          >
            <option value="high_school">High School</option>
            <option value="university">University / Undergraduate</option>
            <option value="graduate">Graduate / Research</option>
            <option value="self_paced">Self-Paced / Exam Prep</option>
          </Select>
        </div>

        <div>
          <label htmlFor="ob-style" className="mb-1.5 block text-xs font-medium">
            AI explanation style
          </label>
          <Select
            id="ob-style"
            value={responseStyle}
            onChange={(e) =>
              setResponseStyle(e.target.value as PreferencesOut["response_style"])
            }
          >
            <option value="concise">Concise bullet points</option>
            <option value="balanced">Balanced explanations</option>
            <option value="detailed">Detailed step-by-step</option>
            <option value="socratic">Socratic (guided questions)</option>
          </Select>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="ob-tz" className="mb-1.5 block text-xs font-medium">
              Timezone
            </label>
            <Input
              id="ob-tz"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="ob-goal" className="mb-1.5 block text-xs font-medium">
              Daily goal (min)
            </label>
            <Input
              id="ob-goal"
              type="number"
              min={5}
              max={720}
              value={dailyGoal}
              onChange={(e) => setDailyGoal(Number(e.target.value) || 30)}
            />
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 pt-2">
          <Link href="/app" className={buttonVariants({ variant: "ghost" })}>
            Skip for now
          </Link>
          <Button type="submit" disabled={saving}>
            {saving ? "Saving..." : "Continue to Dashboard"}
          </Button>
        </div>
      </form>
    </AuthShell>
  );
}
