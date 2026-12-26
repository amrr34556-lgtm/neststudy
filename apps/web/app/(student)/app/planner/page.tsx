"use client";

import { CheckCircle2, Circle, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { apiClient } from "@/lib/api-client";

interface TaskItem {
  id: string;
  title: string;
  priority: "low" | "medium" | "high";
  status: "todo" | "in_progress" | "completed";
  due_at: string | null;
}

export default function StudyPlannerPage() {
  const { accessToken, me } = useAuth();
  const workspaceId = me?.workspace.id ?? null;

  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<"low" | "medium" | "high">("medium");
  const [dueDate, setDueDate] = useState("");

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const list = await apiClient.request<TaskItem[]>(`/api/v1/workspaces/${workspaceId}/tasks`, {
      accessToken,
    });
    setTasks(list);
  }, [accessToken, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleAddTask(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !workspaceId || !title.trim()) return;
    await apiClient.request(`/api/v1/workspaces/${workspaceId}/tasks`, {
      method: "POST",
      accessToken,
      body: {
        title: title.trim(),
        priority,
        due_at: dueDate ? new Date(`${dueDate}T18:00:00Z`).toISOString() : null,
      },
    });
    setTitle("");
    setDueDate("");
    await load();
  }

  async function toggleStatus(task: TaskItem) {
    if (!accessToken) return;
    await apiClient.request(`/api/v1/tasks/${task.id}`, {
      method: "PATCH",
      accessToken,
      body: { status: task.status === "completed" ? "todo" : "completed" },
    });
    await load();
  }

  async function removeTask(taskId: string) {
    if (!accessToken) return;
    await apiClient.request(`/api/v1/tasks/${taskId}`, { method: "DELETE", accessToken });
    await load();
  }

  return (
    <StudentShell pageTitle="Study Planner" breadcrumb="Workspace / Planner">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Add Study Task</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddTask} className="grid gap-3 md:grid-cols-12">
              <Input
                placeholder="e.g. Review Chapter 5 Organic Reactions"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="md:col-span-5"
                required
              />
              <Input
                type="date"
                aria-label="Due date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="md:col-span-3"
              />
              <div className="md:col-span-2">
                <Select
                  aria-label="Priority"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as "low" | "medium" | "high")}
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </Select>
              </div>
              <Button type="submit" className="w-full md:col-span-2" disabled={!accessToken}>
                <Plus className="h-4 w-4 shrink-0" aria-hidden="true" />
                Add
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-2">
          {tasks.length === 0 ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted">
                No study tasks scheduled yet.
              </CardContent>
            </Card>
          ) : (
            tasks.map((task) => (
              <div
                key={task.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-border bg-surface px-4 py-3"
              >
                <button
                  type="button"
                  onClick={() => toggleStatus(task)}
                  className="flex min-w-0 items-center gap-3 text-left"
                >
                  {task.status === "completed" ? (
                    <CheckCircle2 className="h-5 w-5 shrink-0 text-status-success-fg" aria-hidden="true" />
                  ) : (
                    <Circle className="h-5 w-5 shrink-0 text-muted" aria-hidden="true" />
                  )}
                  <span
                    className={`truncate text-sm font-medium ${
                      task.status === "completed" ? "line-through text-muted" : "text-foreground"
                    }`}
                  >
                    {task.title}
                  </span>
                </button>
                <div className="flex items-center gap-2">
                  {task.due_at &&
                    task.status !== "completed" &&
                    new Date(task.due_at).getTime() < Date.now() && (
                      <Badge variant="error">Overdue</Badge>
                    )}
                  <Badge variant={task.priority === "high" ? "error" : "default"}>
                    {task.priority}
                  </Badge>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Delete ${task.title}`}
                    onClick={() => removeTask(task.id)}
                  >
                    <Trash2 className="h-4 w-4 text-status-error-fg" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </StudentShell>
  );
}
