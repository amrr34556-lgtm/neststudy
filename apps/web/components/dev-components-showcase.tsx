"use client";

import { FolderOpen } from "lucide-react";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartFrame } from "@/components/ui/chart-frame";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { FormError } from "@/components/ui/form-error";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";

export function DevComponentsShowcase() {
  const [dialogOpen, setDialogOpen] = useState(false);
  const { pushToast } = useToast();

  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-10">
      <div>
        <Badge variant="warning">Development Only</Badge>
        <h1 className="mt-2 font-display text-3xl font-bold">StudyNest Design System Preview</h1>
        <p className="mt-1 text-sm text-muted">
          Canonical Indigo &amp; Violet tokens and reusable shadcn-aligned UI primitives.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Buttons &amp; Badges</CardTitle>
          <CardDescription>Interactive states and semantic status indicators.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3">
          <Button variant="primary" onClick={() => setDialogOpen(true)}>
            Open Dialog
          </Button>
          <Button
            variant="secondary"
            onClick={() =>
              pushToast({
                tone: "success",
                title: "Saved preference",
                description: "Theme and notification preferences updated.",
              })
            }
          >
            Trigger Toast
          </Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="destructive">Delete</Button>
          <Badge variant="success">Ready</Badge>
          <Badge variant="warning">Indexing</Badge>
          <Badge variant="error">Failed</Badge>
          <Badge variant="info">Grounded</Badge>
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Form Controls</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label htmlFor="dev-subject" className="mb-1.5 block text-xs font-medium">
                Subject Name
              </label>
              <Input id="dev-subject" placeholder="e.g. Organic Chemistry" />
            </div>
            <div>
              <label htmlFor="dev-invalid" className="mb-1.5 block text-xs font-medium">
                Invalid Input Example
              </label>
              <Input id="dev-invalid" hasError defaultValue="" />
              <FormError message="Subject name is required." />
            </div>
            <div>
              <label htmlFor="dev-select" className="mb-1.5 block text-xs font-medium">
                Difficulty
              </label>
              <Select id="dev-select" defaultValue="medium">
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </Select>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Alerts &amp; Skeletons</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <Alert variant="success" title="Document indexed">
              14 pages extracted and ready for cited chat.
            </Alert>
            <Alert variant="error" title="Upload rejected">
              Encrypted PDF files are not supported in MVP.
            </Alert>
            <div className="space-y-2 pt-2">
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-4 w-full" />
            </div>
          </CardContent>
        </Card>
      </div>

      <Tabs
        ariaLabel="Preview tabs"
        items={[
          {
            id: "empty",
            label: "Empty State",
            content: (
              <EmptyState
                icon={<FolderOpen className="h-6 w-6" />}
                title="No subjects yet"
                description="Create your first subject workspace to upload study documents."
                action={<Button variant="primary">Create Subject</Button>}
              />
            ),
          },
          {
            id: "chart",
            label: "Chart Frame",
            content: (
              <ChartFrame
                title="Weekly Review Completions"
                description="Accessible frame ready for Recharts integration in Phase 7."
                accessibleSummary="No review completions recorded yet."
              >
                <div className="flex h-32 items-center justify-center rounded-xl border border-dashed border-border text-sm text-muted">
                  Chart canvas slot
                </div>
              </ChartFrame>
            ),
          },
        ]}
      />

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Confirm destructive action"
        description="Deleting a document immediately revokes retrieval eligibility."
        footer={
          <>
            <Button variant="secondary" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => setDialogOpen(false)}>
              Delete Document
            </Button>
          </>
        }
      >
        <p className="text-sm text-muted">
          Press Escape or click outside to close this accessible modal dialog.
        </p>
      </Dialog>
    </div>
  );
}
