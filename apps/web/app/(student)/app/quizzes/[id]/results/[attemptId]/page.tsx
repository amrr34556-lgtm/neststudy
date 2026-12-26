"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface QuizResultData {
  attempt_id: string;
  quiz_id: string;
  score_points: number;
  max_points: number;
  percentage: number;
  questions: {
    question_id: string;
    stem: string;
    is_correct: boolean;
    awarded_points: number;
    max_points: number;
    explanation: string;
    source_document_id: string | null;
  }[];
}

export default function QuizResultsPage() {
  const params = useParams<{ id: string; attemptId: string }>();
  const router = useRouter();
  const { accessToken } = useAuth();
  const [result, setResult] = useState<QuizResultData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken || !params.attemptId) return;
    setError(null);
    apiClient
      .request<QuizResultData>(`/api/v1/attempts/${params.attemptId}/results`, { accessToken })
      .then(setResult)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load quiz results.")
      );
  }, [accessToken, params.attemptId]);

  async function handleRetryQuiz() {
    if (!accessToken || !params.id) return;
    const attempt = await apiClient.request<{ id: string }>(`/api/v1/quizzes/${params.id}/attempts`, {
      method: "POST",
      accessToken,
    });
    router.push(`/app/quizzes/${params.id}/attempt/${attempt.id}`);
  }

  return (
    <StudentShell pageTitle="Quiz Results" breadcrumb="Workspace / Quizzes / Results">
      <div className="mx-auto max-w-3xl space-y-6">
        {error && <Alert variant="error">{error}</Alert>}

        {result && (
          <>
            <Card>
              <CardHeader>
                <CardDescription>Server-Verified Score</CardDescription>
                <CardTitle className="text-3xl">
                  {result.score_points} / {result.max_points} ({result.percentage}%)
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-3">
                <Button onClick={handleRetryQuiz}>Retry Quiz (New Attempt)</Button>
                <Link href="/app/quizzes/new" className={buttonVariants({ variant: "secondary" })}>
                  Build Another Quiz
                </Link>
                <Link href="/app/progress" className={buttonVariants({ variant: "ghost" })}>
                  View Progress
                </Link>
              </CardContent>
            </Card>

            {result.questions.map((q, idx) => (
              <Card key={q.question_id}>
                <CardHeader className="flex flex-row items-start justify-between gap-2">
                  <CardTitle className="text-base">
                    {idx + 1}. {q.stem}
                  </CardTitle>
                  <Badge variant={q.is_correct ? "success" : "error"}>
                    {q.is_correct ? "Correct" : "Incorrect"}
                  </Badge>
                </CardHeader>
                <CardContent className="space-y-2">
                  <p className="text-sm text-muted">{q.explanation}</p>
                  {q.source_document_id && (
                    <Link
                      href={`/app/documents/${q.source_document_id}`}
                      className="inline-block text-xs font-semibold text-primary hover:underline"
                    >
                      Inspect Source Document →
                    </Link>
                  )}
                </CardContent>
              </Card>
            ))}
          </>
        )}
      </div>
    </StudentShell>
  );
}
