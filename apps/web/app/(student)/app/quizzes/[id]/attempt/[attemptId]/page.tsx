"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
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
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !params.attemptId) return;
    setError(null);
    apiClient
      .request<AttemptData>(`/api/v1/attempts/${params.attemptId}`, { accessToken })
      .then(setAttempt)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load quiz attempt.")
      );
  }, [accessToken, params.attemptId]);

  async function selectOption(questionId: string, optionId: string) {
    if (!accessToken || !params.attemptId) return;
    try {
      const updated = await apiClient.request<AttemptData>(
        `/api/v1/attempts/${params.attemptId}/answers/${questionId}`,
        { method: "PUT", accessToken, body: { option_id: optionId } }
      );
      setAttempt(updated);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save answer.");
    }
  }

  async function handleSubmit() {
    if (!accessToken || !params.attemptId) return;
    setSubmitting(true);
    try {
      await apiClient.request(`/api/v1/attempts/${params.attemptId}/submit`, {
        method: "POST",
        accessToken,
      });
      setConfirmOpen(false);
      router.push(`/app/quizzes/${params.id}/results/${params.attemptId}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit quiz.");
    } finally {
      setSubmitting(false);
    }
  }

  const unansweredCount =
    attempt?.questions.filter((q) => !q.selected_option_id).length ?? 0;

  return (
    <StudentShell pageTitle="Quiz Attempt" breadcrumb="Workspace / Quizzes / Attempt">
      <div className="mx-auto max-w-3xl space-y-6">
        {error && <Alert variant="error">{error}</Alert>}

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
            <Button onClick={() => setConfirmOpen(true)} disabled={submitting}>
              Submit Quiz for Grading
            </Button>
          </div>
        )}

        <Dialog
          open={confirmOpen}
          onClose={() => setConfirmOpen(false)}
          title="Submit quiz attempt?"
          description={
            unansweredCount > 0
              ? `You still have ${unansweredCount} unanswered question(s). Submitting grades your attempt permanently.`
              : "All questions answered. Ready to grade your attempt on the server?"
          }
          footer={
            <>
              <Button variant="secondary" onClick={() => setConfirmOpen(false)}>
                Review Answers
              </Button>
              <Button onClick={handleSubmit} disabled={submitting}>
                {submitting ? "Grading..." : "Confirm Submit"}
              </Button>
            </>
          }
        >
          <p className="text-sm text-muted">
            Explanations and source citations will appear immediately after grading.
          </p>
        </Dialog>
      </div>
    </StudentShell>
  );
}
