"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { apiClient } from "@/lib/api-client";

interface ProgressData {
  tasks_total: number;
  tasks_completed: number;
  flashcards_reviewed: number;
  quiz_attempts_submitted: number;
  quiz_average_percentage: number | null;
  note_count: number;
}

export default function ProgressPage() {
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;
  const [days, setDays] = useState(30);
  const [data, setData] = useState<ProgressData | null>(null);

  useEffect(() => {
    if (!accessToken || !workspaceId) return;
    apiClient
      .request<ProgressData>(`/api/v1/workspaces/${workspaceId}/progress?days=${days}`, {
        accessToken,
      })
      .then(setData)
      .catch(() => {});
  }, [accessToken, workspaceId, days]);

  return (
    <StudentShell pageTitle="Progress Analytics" breadcrumb="Workspace / Progress">
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm text-muted">
            All metrics are derived strictly from recorded study actions—no fabricated hours.
          </p>
          <div className="w-40">
            <Select
              aria-label="Date range"
              value={String(days)}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option value="90">Last 90 days</option>
            </Select>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader>
              <CardDescription>Tasks Completed</CardDescription>
              <CardTitle className="text-3xl">
                {data ? `${data.tasks_completed} / ${data.tasks_total}` : "0 / 0"}
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Flashcards Reviewed</CardDescription>
              <CardTitle className="text-3xl">{data?.flashcards_reviewed ?? 0}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Quizzes Submitted</CardDescription>
              <CardTitle className="text-3xl">{data?.quiz_attempts_submitted ?? 0}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardDescription>Average Quiz Score</CardDescription>
              <CardTitle className="text-3xl">
                {data?.quiz_average_percentage != null ? `${data.quiz_average_percentage}%` : "—"}
              </CardTitle>
            </CardHeader>
          </Card>
        </div>

        <Alert variant="info" title="Measurement transparency">
          StudyNest tracks verifiable completions (planner tasks, flashcard reviews, and submitted
          quiz scores) rather than guessing study duration from idle browser tabs.
        </Alert>
      </div>
    </StudentShell>
  );
}
