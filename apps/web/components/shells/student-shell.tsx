"use client";

import {
  BarChart3,
  BookMarked,
  CalendarDays,
  CreditCard,
  FileText,
  FolderOpen,
  HelpCircle,
  Layers,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Settings,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { BrandLogo } from "@/components/brand-logo";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/drawer";
import { SkipLink } from "@/components/ui/skip-link";
import { cn } from "@/lib/utils";

const STUDENT_NAV = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard },
  { href: "/app/subjects", label: "Subjects", icon: FolderOpen },
  { href: "/app/documents", label: "Document Library", icon: FileText },
  { href: "/app/chat", label: "AI Chat", icon: MessageSquareText },
  { href: "/app/notes", label: "Notes & Summaries", icon: BookMarked },
  { href: "/app/flashcards", label: "Flashcards", icon: Layers },
  { href: "/app/quizzes/new", label: "Quizzes", icon: HelpCircle },
  { href: "/app/planner", label: "Study Planner", icon: CalendarDays },
  { href: "/app/progress", label: "Progress", icon: BarChart3 },
  { href: "/app/settings", label: "Settings", icon: Settings },
  { href: "/app/billing", label: "Billing", icon: CreditCard },
];

export function StudentShell({
  pageTitle,
  breadcrumb,
  children,
}: {
  pageTitle: string;
  breadcrumb?: string;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navList = (
    <nav aria-label="Student workspace navigation" className="flex flex-col gap-1">
      {STUDENT_NAV.map(({ href, label, icon: Icon }) => {
        const active = pathname === href || (href !== "/app" && pathname.startsWith(`${href}/`));
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            onClick={() => setMobileOpen(false)}
            className={cn(
              "flex min-h-[40px] items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
              active
                ? "bg-selected text-foreground"
                : "text-muted hover:bg-selected/60 hover:text-foreground"
            )}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <SkipLink />

      <aside className="hidden w-64 shrink-0 border-r border-border bg-surface p-4 lg:flex lg:flex-col">
        <div className="px-2 pb-4">
          <BrandLogo href="/app" subtitle="Student Workspace" />
        </div>
        <div className="flex-1 overflow-y-auto">{navList}</div>
      </aside>

      <Drawer
        open={mobileOpen}
        onClose={() => setMobileOpen(false)}
        title="Student Workspace"
        side="left"
      >
        {navList}
      </Drawer>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-surface/90 px-4 backdrop-blur-md sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open workspace navigation"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </Button>
            <div className="min-w-0">
              {breadcrumb && (
                <p className="truncate text-xs text-muted">{breadcrumb}</p>
              )}
              <h1 className="truncate font-display text-lg font-bold text-foreground">
                {pageTitle}
              </h1>
            </div>
          </div>

          <ThemeSwitcher compact />
        </header>

        <main id="main-content" className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
