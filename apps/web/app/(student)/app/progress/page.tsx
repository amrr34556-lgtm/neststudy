"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartFrame } from "@/components/ui/chart-frame";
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
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !workspaceId) return;
    setError(null);
    apiClient
      .request<ProgressData>(`/api/v1/workspaces/${workspaceId}/progress?days=${days}`, {
        accessToken,
      })
      .then(setData)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load progress analytics.")
      );
  }, [accessToken, workspaceId, days]);

  const chartData = [
    { name: "Tasks Done", count: data?.tasks_completed ?? 0 },
    { name: "Cards Reviewed", count: data?.flashcards_reviewed ?? 0 },
    { name: "Quizzes", count: data?.quiz_attempts_submitted ?? 0 },
    { name: "Notes", count: data?.note_count ?? 0 },
  ];

  const summaryText = `Study activity over last ${days} days: ${data?.tasks_completed ?? 0} tasks completed, ${data?.flashcards_reviewed ?? 0} flashcards reviewed, ${data?.quiz_attempts_submitted ?? 0} quizzes submitted, and ${data?.note_count ?? 0} notes created.`;

  return (
    <StudentShell pageTitle="Progress Analytics" breadcrumb="Workspace / Progress">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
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

        {error && <Alert variant="error">{error}</Alert>}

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

        <ChartFrame
          title="Recorded Study Activity Breakdown"
          description={`Verifiable study completions over the last ${days} days.`}
          accessibleSummary={summaryText}
        >
          <div className="h-64 w-full min-w-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--sn-border)" />
                <XAxis dataKey="name" stroke="var(--sn-muted)" fontSize={12} />
                <YAxis allowDecimals={false} stroke="var(--sn-muted)" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--sn-surface)",
                    borderColor: "var(--sn-border)",
                    borderRadius: "0.75rem",
                    color: "var(--sn-fg)",
                  }}
                />
                <Bar dataKey="count" fill="var(--sn-primary)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartFrame>

        <Alert variant="info" title="Measurement transparency">
          StudyNest tracks verifiable completions (planner tasks, flashcard reviews, and submitted
          quiz scores) rather than guessing study duration from idle browser tabs.
        </Alert>
      </div>
    </StudentShell>
  );
}
