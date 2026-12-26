import { ShieldCheck, Quote, FileCheck2 } from "lucide-react";
import type { ReactNode } from "react";
import { BrandLogo } from "@/components/brand-logo";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { SkipLink } from "@/components/ui/skip-link";

export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <div className="grid min-h-screen grid-cols-1 bg-background lg:grid-cols-2">
      <SkipLink />

      <aside className="hidden flex-col justify-between bg-brand-deep p-12 text-brand-on-deep lg:flex">
        <BrandLogo className="text-brand-on-deep [&_span]:text-brand-on-deep" />

        <div className="max-w-md space-y-5">
          <h2 className="font-display text-3xl font-bold leading-tight">
            Study from your own notes with verifiable citations.
          </h2>
          <ul className="space-y-3 text-sm text-indigo-100">
            <li className="flex items-center gap-3">
              <FileCheck2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Private document library by subject</span>
            </li>
            <li className="flex items-center gap-3">
              <Quote className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Answers linked to exact pages and excerpts</span>
            </li>
            <li className="flex items-center gap-3">
              <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Flashcards, quizzes, and study planner</span>
            </li>
          </ul>
        </div>

        <p className="text-xs text-indigo-200/80">StudyNest</p>
      </aside>

      <div className="flex flex-col justify-between px-4 py-6 sm:px-8">
        <div className="flex items-center justify-between">
          <div className="lg:hidden">
            <BrandLogo />
          </div>
          <div className="ml-auto">
            <ThemeSwitcher compact />
          </div>
        </div>

        <main
          id="main-content"
          className="mx-auto my-8 w-full max-w-md rounded-2xl border border-border bg-surface p-6 shadow-sm sm:p-8"
        >
          <h1 className="font-display text-2xl font-bold text-foreground">{title}</h1>
          <p className="mt-1.5 text-sm text-muted">{subtitle}</p>
          <div className="mt-6">{children}</div>
        </main>

        <div className="text-center text-xs text-muted">
          Protected by server-verified authentication and workspace isolation.
        </div>
      </div>
    </div>
  );
}
