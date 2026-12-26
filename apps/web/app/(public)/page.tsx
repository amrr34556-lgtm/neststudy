import {
  ArrowRight,
  BookMarked,
  CheckCircle2,
  FileSearch,
  FileUp,
  HelpCircle,
  Layers,
  MessageSquareQuote,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const CORE_PILLARS = [
  {
    icon: FileSearch,
    title: "Private Knowledge Base",
    description:
      "Organize PDFs, DOCX, and Markdown notes into subject workspaces isolated strictly to your account.",
  },
  {
    icon: MessageSquareQuote,
    title: "Source-Grounded AI Chat",
    description:
      "Ask questions and inspect verifiable citations pointing to exact excerpts and pages—never fabricated sources.",
  },
  {
    icon: BookMarked,
    title: "Editable Notes & Summaries",
    description:
      "Generate structured study summaries from ready documents while keeping your own edits clearly separated.",
  },
  {
    icon: Layers,
    title: "Active-Recall Flashcards",
    description:
      "Build or generate decks tied to your uploaded sources and review them on a deterministic schedule.",
  },
  {
    icon: HelpCircle,
    title: "Evidence-Backed Quizzes",
    description:
      "Practice with server-graded quizzes where every explanation links back to the underlying source passage.",
  },
  {
    icon: ShieldCheck,
    title: "Honest Abstention",
    description:
      "When your uploaded materials do not contain the answer, StudyNest tells you directly instead of guessing.",
  },
];

const STEPS = [
  {
    step: "01",
    icon: FileUp,
    title: "Upload your study material",
    description:
      "Create a subject workspace and upload text PDFs, DOCX files, or Markdown notes. Files are validated, chunked, and indexed privately.",
  },
  {
    step: "02",
    icon: MessageSquareQuote,
    title: "Ask questions with verifiable citations",
    description:
      "Scope AI chat to a subject or specific documents. Every supported claim maps to an indexed source excerpt you can open inline.",
  },
  {
    step: "03",
    icon: Layers,
    title: "Turn readings into active recall",
    description:
      "Generate summaries, flashcards, and quizzes from ready sources, schedule tasks in your planner, and track real progress.",
  },
];

export default function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 pb-16 pt-12 sm:px-6 sm:pt-16 lg:px-8 lg:pb-24 lg:pt-20">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-6">
            <Badge variant="default">Source-Grounded AI Study Workspace</Badge>
            <h1 className="font-display text-4xl font-extrabold tracking-tight text-foreground sm:text-5xl">
              Turn your own study documents into cited answers and active recall.
            </h1>
            <p className="max-w-xl text-base leading-relaxed text-muted sm:text-lg">
              StudyNest builds a private, searchable knowledge base from your lecture notes,
              textbooks, and readings—so you can ask questions, review flashcards, and take quizzes
              backed by verifiable citations.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link
                href="/register"
                className={buttonVariants({ variant: "primary", size: "lg" })}
              >
                Get Started Free
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/#how-it-works"
                className={buttonVariants({ variant: "secondary", size: "lg" })}
              >
                See How It Works
              </Link>
            </div>

            <div className="flex flex-wrap gap-x-6 gap-y-2 pt-2 text-xs font-medium text-muted">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-status-success-fg" aria-hidden="true" />
                Private by default
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-status-success-fg" aria-hidden="true" />
                Zero fabricated citations
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-status-success-fg" aria-hidden="true" />
                Light &amp; Dark Indigo themes
              </span>
            </div>
          </div>

          {/* Semantic Product Preview Card (Illustrative UI, not a static image) */}
          <div className="lg:col-span-6">
            <Card className="overflow-hidden border-border shadow-md">
              <div className="flex items-center justify-between border-b border-border bg-surface-subtle px-5 py-3">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-primary" aria-hidden="true" />
                  <span className="text-xs font-semibold text-foreground">
                    Illustrative Workspace Preview · Cell Biology
                  </span>
                </div>
                <Badge variant="success">2 Sources Indexed</Badge>
              </div>
              <CardContent className="space-y-4 p-5">
                <div className="rounded-xl border border-border bg-background p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    Student Question
                  </p>
                  <p className="mt-1 text-sm font-medium text-foreground">
                    How does oxidative phosphorylation generate ATP across the inner mitochondrial
                    membrane?
                  </p>
                </div>

                <div className="rounded-xl border border-border bg-surface p-4 shadow-sm">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-primary">
                      Cited Answer
                    </p>
                    <Badge variant="info">Grounded Mode</Badge>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-foreground">
                    Electrons from NADH and FADH2 move through Complexes I–IV, pumping protons into
                    the intermembrane space to establish an electrochemical gradient{" "}
                    <span className="inline-flex rounded bg-selected px-1.5 py-0.5 text-xs font-semibold text-primary">
                      [S1 · p. 14]
                    </span>
                    . Protons flow back through ATP synthase, driving ADP phosphorylation{" "}
                    <span className="inline-flex rounded bg-selected px-1.5 py-0.5 text-xs font-semibold text-primary">
                      [S2 · p. 16]
                    </span>
                    .
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-border pt-3 text-xs text-muted">
                    <span className="rounded-md bg-selected px-2 py-1 font-medium text-foreground">
                      S1: Lecture_04_Bioenergetics.pdf (p. 14)
                    </span>
                    <span className="rounded-md bg-selected px-2 py-1 font-medium text-foreground">
                      S2: Chapter_9_Notes.md (Section 3)
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section
        id="how-it-works"
        className="border-y border-border bg-surface py-16 sm:py-20"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">
              How It Works
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-foreground">
              From uploaded notes to verified exam readiness
            </h2>
            <p className="mt-3 text-sm text-muted sm:text-base">
              Every step enforces strict workspace ownership so your study materials remain private
              and retrieval never mixes sources across accounts.
            </p>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {STEPS.map(({ step, icon: Icon, title, description }) => (
              <Card key={step} className="bg-background">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-selected text-primary">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="font-display text-sm font-bold text-muted">{step}</span>
                  </div>
                  <CardTitle className="pt-2">{title}</CardTitle>
                  <CardDescription>{description}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">
              Core Capabilities
            </p>
            <h2 className="mt-2 font-display text-3xl font-bold text-foreground">
              Built for deep comprehension, not shortcuts
            </h2>
          </div>
          <Link href="/features" className={buttonVariants({ variant: "secondary" })}>
            Explore All Features
          </Link>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {CORE_PILLARS.map(({ icon: Icon, title, description }) => (
            <Card key={title}>
              <CardHeader>
                <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-selected text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <CardTitle>{title}</CardTitle>
                <CardDescription>{description}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="rounded-3xl bg-brand-deep px-6 py-12 text-center text-brand-on-deep sm:px-12">
          <h2 className="font-display text-2xl font-bold sm:text-3xl">
            Ready to organize your coursework in one private workspace?
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-indigo-100/90 sm:text-base">
            Start on the Free plan to test document indexing, cited answers, and study tools—then
            upgrade only when you need higher limits.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/register"
              className="inline-flex min-h-[44px] items-center justify-center rounded-lg bg-white px-6 text-sm font-semibold text-[#1E1B4B] shadow-sm transition-opacity hover:opacity-90"
            >
              Create Free Account
            </Link>
            <Link
              href="/pricing"
              className="inline-flex min-h-[44px] items-center justify-center rounded-lg border border-indigo-300/40 px-6 text-sm font-semibold text-white transition-colors hover:bg-white/10"
            >
              Compare Plans
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
