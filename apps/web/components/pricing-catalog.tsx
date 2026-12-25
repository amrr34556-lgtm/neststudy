"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  formatUsdFromMinor,
  PLAN_CATALOG,
  PLAN_CATALOG_IS_SANDBOX_PLACEHOLDER,
  type BillingInterval,
} from "@/lib/plans-config";
import { cn } from "@/lib/utils";

export function PricingCatalog() {
  const [interval, setInterval] = useState<BillingInterval>("month");

  return (
    <div className="space-y-12">
      {PLAN_CATALOG_IS_SANDBOX_PLACEHOLDER && (
        <Alert variant="info" title="Configurable development plan catalog">
          Prices and quota caps shown below are development placeholders from a single
          configuration source. Live billing checkout is disabled until Phase 8 billing approval.
        </Alert>
      )}

      {/* Billing interval toggle */}
      <div className="flex flex-col items-center gap-3">
        <div
          role="group"
          aria-label="Billing interval"
          className="inline-flex rounded-xl border border-border bg-surface p-1"
        >
          <button
            type="button"
            aria-pressed={interval === "month"}
            onClick={() => setInterval("month")}
            className={cn(
              "min-h-[40px] rounded-lg px-4 text-sm font-medium transition-colors",
              interval === "month"
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted hover:text-foreground"
            )}
          >
            Monthly billing
          </button>
          <button
            type="button"
            aria-pressed={interval === "year"}
            onClick={() => setInterval("year")}
            className={cn(
              "min-h-[40px] rounded-lg px-4 text-sm font-medium transition-colors",
              interval === "year"
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted hover:text-foreground"
            )}
          >
            Yearly billing
          </button>
        </div>
        <p className="text-xs text-muted">
          Annual plans bill once per year while monthly AI usage quotas reset every month (UTC).
        </p>
      </div>

      {/* Plan cards */}
      <div className="grid gap-6 lg:grid-cols-3">
        {PLAN_CATALOG.map((plan) => {
          const isFree = plan.monthlyPriceUsdMinor === 0;
          const monthlyEquivalentMinor =
            interval === "year"
              ? Math.round(plan.yearlyPriceUsdMinor / 12)
              : plan.monthlyPriceUsdMinor;

          const ctaHref = isFree
            ? "/register"
            : `/register?plan=${plan.code}&interval=${interval}`;

          return (
            <Card
              key={plan.code}
              className={cn(
                "flex flex-col",
                plan.highlighted && "border-primary ring-1 ring-primary"
              )}
            >
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle>{plan.name}</CardTitle>
                  {plan.highlighted && <Badge variant="primary">Most Popular</Badge>}
                </div>
                <CardDescription>{plan.tagline}</CardDescription>

                <div className="pt-4">
                  <div className="flex items-baseline gap-1">
                    <span className="font-display text-4xl font-extrabold text-foreground">
                      {formatUsdFromMinor(monthlyEquivalentMinor)}
                    </span>
                    <span className="text-sm text-muted">/ month</span>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {isFree
                      ? "Free forever · No payment required"
                      : interval === "year"
                        ? `Billed ${formatUsdFromMinor(plan.yearlyPriceUsdMinor)} / year`
                        : `Billed ${formatUsdFromMinor(plan.monthlyPriceUsdMinor)} / month`}
                  </p>
                </div>
              </CardHeader>

              <CardContent className="flex-1 space-y-4">
                <ul className="space-y-2.5 text-sm text-foreground">
                  {plan.features.map((feature) => (
                    <li key={feature} className="flex items-start gap-2.5">
                      <Check
                        className="mt-0.5 h-4 w-4 shrink-0 text-status-success-fg"
                        aria-hidden="true"
                      />
                      <span>{feature}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>

              <CardFooter>
                <Link
                  href={ctaHref}
                  className={buttonVariants({
                    variant: plan.highlighted ? "primary" : "secondary",
                    className: "w-full",
                  })}
                >
                  {plan.ctaLabel}
                </Link>
              </CardFooter>
            </Card>
          );
        })}
      </div>

      {/* Entitlement comparison table */}
      <div className="space-y-4">
        <h2 className="font-display text-2xl font-bold text-foreground">
          Plan Entitlement Comparison
        </h2>
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead scope="col">Entitlement</TableHead>
                {PLAN_CATALOG.map((plan) => (
                  <TableHead key={plan.code} scope="col">
                    {plan.name}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="font-medium">Subjects</TableCell>
                {PLAN_CATALOG.map((p) => (
                  <TableCell key={p.code}>{p.limits.subjects}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Documents</TableCell>
                {PLAN_CATALOG.map((p) => (
                  <TableCell key={p.code}>{p.limits.documents}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">AI Questions</TableCell>
                {PLAN_CATALOG.map((p) => (
                  <TableCell key={p.code}>{p.limits.aiQuestionsPerMonth}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Private Storage</TableCell>
                {PLAN_CATALOG.map((p) => (
                  <TableCell key={p.code}>{p.limits.storage}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Study Tools</TableCell>
                {PLAN_CATALOG.map((p) => (
                  <TableCell key={p.code}>{p.limits.studyTools}</TableCell>
                ))}
              </TableRow>
            </TableBody>
          </Table>
        </div>
      </div>
    </div>
  );
}
