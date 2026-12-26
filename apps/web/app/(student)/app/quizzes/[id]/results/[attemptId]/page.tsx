"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface QuizResultData {
  attempt_id: string;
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
  }[];
}

export default function QuizResultsPage() {
  const params = useParams<{ id: string; attemptId: string }>();
  const { accessToken } = useAuth();
  const [result, setResult] = useState<QuizResultData | null>(null);

  useEffect(() => {
    if (!accessToken || !params.attemptId) return;
    apiClient
      .request<QuizResultData>(`/api/v1/attempts/${params.attemptId}/results`, { accessToken })
      .then(setResult)
      .catch(() => {});
  }, [accessToken, params.attemptId]);

  return (
    <StudentShell pageTitle="Quiz Results" breadcrumb="Workspace / Quizzes / Results">
      <div className="mx-auto max-w-3xl space-y-6">
        {result && (
          <>
            <Card>
              <CardHeader>
                <CardDescription>Server-Verified Score</CardDescription>
                <CardTitle className="text-3xl">
                  {result.score_points} / {result.max_points} ({result.percentage}%)
                </CardTitle>
              </CardHeader>
              <CardContent className="flex gap-3">
                <Link href="/app/quizzes/new" className={buttonVariants({ variant: "primary" })}>
                  Build Another Quiz
                </Link>
                <Link href="/app/progress" className={buttonVariants({ variant: "secondary" })}>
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
                <CardContent>
                  <p className="text-sm text-muted">{q.explanation}</p>
                </CardContent>
              </Card>
            ))}
          </>
        )}
      </div>
    </StudentShell>
  );
}
