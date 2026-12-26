import {
  ArrowRight,
  BookMarked,
  FileSearch,
  FileUp,
  HelpCircle,
  Layers,
  MessageSquareQuote,
  ShieldCheck,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const CAPABILITIES = [
  {
    icon: FileSearch,
    title: "Private Library",
    description: "Organize PDFs, DOCX, and Markdown notes inside your own subject workspaces.",
  },
  {
    icon: MessageSquareQuote,
    title: "Cited Answers",
    description: "Every answer links directly to the exact passage and page in your files.",
  },
  {
    icon: BookMarked,
    title: "Notes & Summaries",
    description: "Generate structured summaries and edit your own study notes in Markdown.",
  },
  {
    icon: Layers,
    title: "Flashcards",
    description: "Build decks from your readings and practice with spaced review.",
  },
  {
    icon: HelpCircle,
    title: "Quizzes",
    description: "Test your understanding with graded quizzes and source explanations.",
  },
  {
    icon: ShieldCheck,
    title: "Private by Default",
    description: "Your documents stay isolated to your account and are never shared.",
  },
];

const STEPS = [
  {
    step: "01",
    icon: FileUp,
    title: "Upload your notes",
    description: "Add PDF, DOCX, TXT, or Markdown files to a subject.",
  },
  {
    step: "02",
    icon: MessageSquareQuote,
    title: "Ask & verify",
    description: "Get answers with direct citations back to your sources.",
  },
  {
    step: "03",
    icon: Layers,
    title: "Practice & retain",
    description: "Turn indexed readings into flashcards, quizzes, and a study plan.",
  },
];

export default function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 pb-16 pt-12 sm:px-6 sm:pt-16 lg:px-8 lg:pb-24 lg:pt-20">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-6">
            <h1 className="font-display text-4xl font-extrabold tracking-tight text-foreground sm:text-5xl">
              Study from your own documents with verifiable citations.
            </h1>
            <p className="max-w-lg text-base leading-relaxed text-muted sm:text-lg">
              Upload your lecture notes and textbooks into a private workspace. Ask questions,
              create notes, and practice with flashcards and quizzes.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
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
                How It Works
              </Link>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="relative aspect-[16/10] w-full overflow-hidden rounded-2xl border border-border bg-surface shadow-lg">
              <Image
                src="/images/hero-workspace.jpg"
                alt="StudyNest minimalist study workspace with open notebook and layered document sheets"
                fill
                sizes="(max-width: 1024px) 100vw, 50vw"
                className="object-cover"
                priority
              />
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-y border-border bg-surface py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="font-display text-3xl font-bold text-foreground">How it works</h2>

          <div className="mt-8 grid gap-6 md:grid-cols-3">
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

      {/* Capabilities */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h2 className="font-display text-3xl font-bold text-foreground">
            Everything in one workspace
          </h2>
          <Link href="/features" className={buttonVariants({ variant: "secondary" })}>
            All Features
          </Link>
        </div>

        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map(({ icon: Icon, title, description }) => (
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
            Start organizing your coursework today
          </h2>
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
