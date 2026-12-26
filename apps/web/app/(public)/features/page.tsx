import {
  BarChart3,
  BookMarked,
  CalendarDays,
  FileSearch,
  HelpCircle,
  Layers,
  Lock,
  MessageSquareQuote,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Features",
  description: "Explore StudyNest's document library, cited chat, notes, flashcards, quizzes, and planner.",
};

const FEATURE_GROUPS = [
  {
    icon: FileSearch,
    title: "Subjects & Document Library",
    description: "Upload text PDFs, DOCX, TXT, and Markdown files organized by subject.",
  },
  {
    icon: MessageSquareQuote,
    title: "Source-Cited Chat",
    description: "Scope questions to a subject or specific documents with exact passage citations.",
  },
  {
    icon: BookMarked,
    title: "Notes & Summaries",
    description: "Write Markdown notes or generate summaries directly from your uploaded files.",
  },
  {
    icon: Layers,
    title: "Flashcards & Spaced Review",
    description: "Create or generate decks and review due cards with keyboard shortcuts.",
  },
  {
    icon: HelpCircle,
    title: "Quizzes & Explanations",
    description: "Take graded practice quizzes with explanations linked back to your sources.",
  },
  {
    icon: CalendarDays,
    title: "Study Planner",
    description: "Schedule tasks with priorities and due dates across all subjects.",
  },
  {
    icon: BarChart3,
    title: "Progress Tracking",
    description: "Review completed tasks, reviewed cards, and quiz scores over time.",
  },
  {
    icon: Lock,
    title: "Private Workspace",
    description: "Your files are isolated to your account with full export and deletion control.",
  },
];

export default function FeaturesPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
      <div className="max-w-2xl space-y-3">
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-foreground sm:text-4xl">
          Features built for focused study
        </h1>
        <p className="text-base text-muted">
          Keep your materials, notes, flashcards, quizzes, and schedule in one clean workspace.
        </p>
      </div>

      <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURE_GROUPS.map(({ icon: Icon, title, description }) => (
          <Card key={title}>
            <CardHeader>
              <span className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-selected text-primary">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <CardTitle>{title}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </div>

      <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-surface p-6 sm:p-8">
        <h2 className="font-display text-xl font-bold text-foreground">
          Ready to start studying?
        </h2>
        <div className="flex flex-wrap gap-3">
          <Link href="/pricing" className={buttonVariants({ variant: "secondary" })}>
            View Pricing
          </Link>
          <Link href="/register" className={buttonVariants({ variant: "primary" })}>
            Get Started
          </Link>
        </div>
      </div>
    </div>
  );
}
