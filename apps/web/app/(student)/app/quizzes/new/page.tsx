"use client";

import { ClipboardCheck, Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { apiClient, type DocumentOut } from "@/lib/api-client";

interface QuizItem {
  id: string;
  title: string;
  difficulty: string;
  question_count: number;
}

export default function QuizBuilderPage() {
  const router = useRouter();
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;

  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [quizzes, setQuizzes] = useState<QuizItem[]>([]);
  const [title, setTitle] = useState("");
  const [docId, setDocId] = useState("");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard">("medium");
  const [count, setCount] = useState(3);

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const [docRes, quizList] = await Promise.all([
      apiClient.listDocuments(accessToken, workspaceId, { status: "ready" }),
      apiClient.request<QuizItem[]>(`/api/v1/workspaces/${workspaceId}/quizzes`, { accessToken }),
    ]);
    setDocs(docRes.items);
    setQuizzes(quizList);
  }, [accessToken, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleGenerate(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !workspaceId || !docId) return;
    const quiz = await apiClient.request<QuizItem>(
      `/api/v1/workspaces/${workspaceId}/quizzes/generate`,
      {
        method: "POST",
        accessToken,
        body: {
          title: title.trim() || "Source-Backed Quiz",
          document_ids: [docId],
          difficulty,
          question_count: count,
        },
      }
    );
    const attempt = await apiClient.request<{ id: string }>(`/api/v1/quizzes/${quiz.id}/attempts`, {
      method: "POST",
      accessToken,
    });
    router.push(`/app/quizzes/${quiz.id}/attempt/${attempt.id}`);
  }

  async function handleStartAttempt(quizId: string) {
    if (!accessToken) return;
    const attempt = await apiClient.request<{ id: string }>(`/api/v1/quizzes/${quizId}/attempts`, {
      method: "POST",
      accessToken,
    });
    router.push(`/app/quizzes/${quizId}/attempt/${attempt.id}`);
  }

  return (
    <StudentShell pageTitle="Quiz Builder" breadcrumb="Workspace / Quizzes / New">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Generate Source-Grounded Quiz</CardTitle>
            <CardDescription>
              Questions are generated strictly from ready documents and graded server-side.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleGenerate} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Input
                placeholder="Quiz title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
              <Select
                aria-label="Source document"
                value={docId}
                onChange={(e) => setDocId(e.target.value)}
              >
                <option value="">Select ready document...</option>
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                  </option>
                ))}
              </Select>
              <Select
                aria-label="Difficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as "easy" | "medium" | "hard")}
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </Select>
              <Input
                type="number"
                min={1}
                max={20}
                value={count}
                onChange={(e) => setCount(Number(e.target.value) || 3)}
                aria-label="Question count"
              />
              <div className="sm:col-span-2 lg:col-span-4">
                <Button type="submit" disabled={!accessToken || !docId}>
                  <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
                  Generate &amp; Start Quiz
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {quizzes.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {quizzes.map((q) => (
              <Card key={q.id}>
                <CardHeader>
                  <CardTitle>{q.title}</CardTitle>
                  <div className="flex gap-2 pt-1">
                    <Badge variant="default">{q.difficulty}</Badge>
                    <Badge variant="info">{q.question_count} questions</Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <Button size="sm" onClick={() => handleStartAttempt(q.id)}>
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    Start New Attempt
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </StudentShell>
  );
}
