"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface AttemptData {
  id: string;
  quiz_id: string;
  status: string;
  questions: {
    id: string;
    stem: string;
    position: number;
    selected_option_id: string | null;
    options: { id: string; option_text: string; position: number }[];
  }[];
}

export default function QuizAttemptPage() {
  const params = useParams<{ id: string; attemptId: string }>();
  const router = useRouter();
  const { accessToken } = useAuth();
  const [attempt, setAttempt] = useState<AttemptData | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!accessToken || !params.attemptId) return;
    apiClient
      .request<AttemptData>(`/api/v1/attempts/${params.attemptId}`, { accessToken })
      .then(setAttempt)
      .catch(() => {});
  }, [accessToken, params.attemptId]);

  async function selectOption(questionId: string, optionId: string) {
    if (!accessToken || !params.attemptId) return;
    const updated = await apiClient.request<AttemptData>(
      `/api/v1/attempts/${params.attemptId}/answers/${questionId}`,
      { method: "PUT", accessToken, body: { option_id: optionId } }
    );
    setAttempt(updated);
  }

  async function handleSubmit() {
    if (!accessToken || !params.attemptId) return;
    setSubmitting(true);
    try {
      await apiClient.request(`/api/v1/attempts/${params.attemptId}/submit`, {
        method: "POST",
        accessToken,
      });
      router.push(`/app/quizzes/${params.id}/results/${params.attemptId}`);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <StudentShell pageTitle="Quiz Attempt" breadcrumb="Workspace / Quizzes / Attempt">
      <div className="mx-auto max-w-3xl space-y-6">
        {attempt?.questions.map((q) => (
          <Card key={q.id}>
            <CardHeader>
              <CardTitle className="text-base">
                {q.position}. {q.stem}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {q.options.map((opt) => {
                const chosen = q.selected_option_id === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => selectOption(q.id, opt.id)}
                    className={`w-full rounded-xl border px-4 py-3 text-left text-sm transition-colors ${
                      chosen
                        ? "border-primary bg-selected font-semibold text-foreground"
                        : "border-border bg-background text-foreground hover:bg-selected/40"
                    }`}
                  >
                    {opt.option_text}
                  </button>
                );
              })}
            </CardContent>
          </Card>
        ))}

        {attempt && (
          <div className="flex justify-end">
            <Button onClick={handleSubmit} disabled={submitting}>
              {submitting ? "Grading..." : "Submit Quiz for Grading"}
            </Button>
          </div>
        )}
      </div>
    </StudentShell>
  );
}
