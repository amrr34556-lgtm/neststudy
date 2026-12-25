"use client";

import {
  Activity,
  ArrowLeft,
  Cpu,
  CreditCard,
  FileCog,
  Menu,
  ShieldAlert,
  Users,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { BrandLogo } from "@/components/brand-logo";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/drawer";
import { SkipLink } from "@/components/ui/skip-link";
import { cn } from "@/lib/utils";

const ADMIN_NAV = [
  { href: "/admin", label: "Admin Overview", icon: Activity },
  { href: "/admin/users", label: "Users", icon: Users },
  { href: "/admin/documents-jobs", label: "Documents & Jobs", icon: FileCog },
  { href: "/admin/subscriptions", label: "Subscriptions", icon: CreditCard },
  { href: "/admin/ai-usage", label: "AI Usage & Settings", icon: Cpu },
];

export function AdminShell({
  pageTitle,
  children,
}: {
  pageTitle: string;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navList = (
    <div className="flex h-full flex-col justify-between gap-6">
      <nav aria-label="Admin console navigation" className="flex flex-col gap-1">
        {ADMIN_NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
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

      <div className="border-t border-border pt-4">
        <Link
          href="/app"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-muted hover:bg-selected hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Return to Student Area</span>
        </Link>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <SkipLink />

      <aside className="hidden w-64 shrink-0 border-r border-border bg-surface p-4 lg:flex lg:flex-col">
        <div className="flex items-center justify-between px-2 pb-4">
          <BrandLogo href="/admin" subtitle="Admin Console" />
        </div>
        <div className="mb-3 px-2">
          <Badge variant="warning">
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            Role-Restricted
          </Badge>
        </div>
        <div className="flex-1 overflow-y-auto">{navList}</div>
      </aside>

      <Drawer
        open={mobileOpen}
        onClose={() => setMobileOpen(false)}
        title="Admin Console"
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
              aria-label="Open admin navigation"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </Button>
            <h1 className="truncate font-display text-lg font-bold text-foreground">
              {pageTitle}
            </h1>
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
