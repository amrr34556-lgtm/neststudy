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
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Features",
  description:
    "Explore StudyNest's private document library, cited RAG chat, summaries, flashcards, quizzes, and study planner.",
};

const FEATURE_GROUPS = [
  {
    icon: FileSearch,
    badge: "Knowledge Base",
    title: "Subject Workspaces & Private Ingestion",
    description:
      "Organize text PDFs, DOCX, TXT, and Markdown files by subject. Track explicit upload, queued, parsing, embedding, ready, and failed states.",
    bullets: [
      "Server-verified MIME & content checks with safe file-size limits",
      "Atomic revision publishing — partial indexes never enter retrieval",
      "Immediate retrieval revocation when a document is deleted",
    ],
  },
  {
    icon: MessageSquareQuote,
    badge: "Grounded RAG",
    title: "Source-Scoped AI Chat & Citations",
    description:
      "Select a subject or specific ready documents before asking a question. Every supported claim cites verified chunk excerpts and page locators.",
    bullets: [
      "Hybrid vector + lexical retrieval constrained strictly to your workspace",
      "Explicit insufficient-evidence response when sources do not support an answer",
      "Split Document Workspace to inspect source passages alongside chat",
    ],
  },
  {
    icon: BookMarked,
    badge: "Notes",
    title: "AI Summaries & Editable Study Notes",
    description:
      "Generate grounded summaries from indexed documents and edit them freely. User edits are clearly distinguished from original AI output.",
    bullets: [
      "Source references preserved alongside generated summaries",
      "Optimistic concurrency prevents accidental overwrites",
      "Search and filter notes across all subjects",
    ],
  },
  {
    icon: Layers,
    badge: "Active Recall",
    title: "Flashcard Decks & Spaced Review",
    description:
      "Generate draft cards from ready documents or create cards manually, then practice with keyboard-accessible reveal and rating controls.",
    bullets: [
      "Deterministic review scheduling persisted per card and user",
      "Idempotent review submission prevents double-counting progress",
      "Due counts aligned with your configured timezone",
    ],
  },
  {
    icon: HelpCircle,
    badge: "Assessment",
    title: "Source-Backed Quiz Builder & Attempts",
    description:
      "Configure question count and difficulty from ready sources. Attempts are resumable, server-graded, and backed by immutable question snapshots.",
    bullets: [
      "Correct answers are never leaked to the browser before submission",
      "Deterministic server-side scoring with citation-backed explanations",
      "Retry creates a new attempt without overwriting historical results",
    ],
  },
  {
    icon: CalendarDays,
    badge: "Planning",
    title: "Study Planner & Honest Progress Analytics",
    description:
      "Schedule study tasks by subject with UTC storage and local timezone display. Analytics derive strictly from real recorded study events.",
    bullets: [
      "No fabricated study hours from idle browser tabs",
      "Track completed tasks, reviewed cards, and quiz score trends",
      "Accessible table/text summaries for every chart",
    ],
  },
  {
    icon: Lock,
    badge: "Security & Privacy",
    title: "Tenant Isolation & Data Control",
    description:
      "Your documents are private by default with PostgreSQL Row-Level Security, short-lived signed URLs, and full export/deletion workflows.",
    bullets: [
      "Database-level composite foreign keys prevent cross-tenant linking",
      "Untrusted document text is isolated from system instructions",
      "Reauthenticated data export and account deletion workflows",
    ],
  },
  {
    icon: BarChart3,
    badge: "Transparency",
    title: "Clear Quotas & Usage Visibility",
    description:
      "Always see your active plan limits, remaining AI questions, and storage usage without hidden overage charges.",
    bullets: [
      "Atomic server-side quota checks with safe release on failure",
      "Downgrades preserve read/export access to existing materials",
      "Configurable Free, Student Plus, and Study Pro tiers",
    ],
  },
];

export default function FeaturesPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
      <div className="max-w-3xl space-y-4">
        <Badge variant="default">Platform Capabilities</Badge>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-foreground sm:text-4xl">
          Every tool you need to study from your own materials
        </h1>
        <p className="text-base leading-relaxed text-muted">
          StudyNest combines private document indexing, citation-verified retrieval, and structured
          active-recall workflows in one accessible web workspace.
        </p>
      </div>

      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {FEATURE_GROUPS.map(({ icon: Icon, badge, title, description, bullets }) => (
          <Card key={title} className="flex flex-col">
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-selected text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <Badge variant="default">{badge}</Badge>
              </div>
              <CardTitle className="pt-2">{title}</CardTitle>
              <CardDescription>{description}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto">
              <ul className="space-y-2 text-sm text-muted">
                {bullets.map((bullet) => (
                  <li key={bullet} className="flex items-start gap-2">
                    <span
                      className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary"
                      aria-hidden="true"
                    />
                    <span>{bullet}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="mt-14 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-surface p-6 sm:p-8">
        <div>
          <h2 className="font-display text-xl font-bold text-foreground">
            Compare limits across Free, Student Plus, and Study Pro
          </h2>
          <p className="mt-1 text-sm text-muted">
            Start free and upgrade only when your coursework grows.
          </p>
        </div>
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
