"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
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
import { apiClient } from "@/lib/api-client";
import {
  formatUsdFromMinor,
  PLAN_CATALOG,
  type BillingInterval,
  type PlanTierConfig,
} from "@/lib/plans-config";
import { cn } from "@/lib/utils";

interface ApiPlanRow {
  code: "free" | "plus" | "pro";
  name: string;
  monthly_amount_minor: number;
  yearly_amount_minor: number;
  limits: {
    subjects: number;
    documents: number;
    ai_questions_monthly: number;
    storage_bytes: number;
  };
}

export function PricingCatalog() {
  const [interval, setInterval] = useState<BillingInterval>("month");
  const [plans, setPlans] = useState<PlanTierConfig[]>(PLAN_CATALOG);

  useEffect(() => {
    apiClient
      .request<{ plans: ApiPlanRow[] }>("/api/v1/plans")
      .then((res) => {
        if (!res.plans?.length) return;
        setPlans((prev) =>
          prev.map((tier) => {
            const live = res.plans.find((p) => p.code === tier.code);
            if (!live) return tier;
            const mb = Math.round(live.limits.storage_bytes / (1024 * 1024));
            const storageLabel = mb >= 1024 ? `${(mb / 1024).toFixed(0)} GB` : `${mb} MB`;
            return {
              ...tier,
              name: live.name,
              monthlyPriceUsdMinor: live.monthly_amount_minor,
              yearlyPriceUsdMinor: live.yearly_amount_minor,
              limits: {
                ...tier.limits,
                subjects: `Up to ${live.limits.subjects} subjects`,
                documents: `Up to ${live.limits.documents} documents`,
                aiQuestionsPerMonth: `${live.limits.ai_questions_monthly.toLocaleString()} questions / month`,
                storage: `${storageLabel} storage`,
              },
            };
          })
        );
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-10">
      {/* Billing interval toggle */}
      <div className="flex flex-col items-center gap-2">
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
      </div>

      {/* Plan cards */}
      <div className="grid gap-6 lg:grid-cols-3">
        {plans.map((plan) => {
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
                  {plan.highlighted && <Badge variant="primary">Popular</Badge>}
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
                      ? "Free forever"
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

      {/* Comparison table */}
      <div className="space-y-4">
        <h2 className="font-display text-2xl font-bold text-foreground">Compare limits</h2>
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead scope="col">Limit</TableHead>
                {plans.map((plan) => (
                  <TableHead key={plan.code} scope="col">
                    {plan.name}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="font-medium">Subjects</TableCell>
                {plans.map((p) => (
                  <TableCell key={p.code}>{p.limits.subjects}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Documents</TableCell>
                {plans.map((p) => (
                  <TableCell key={p.code}>{p.limits.documents}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Questions</TableCell>
                {plans.map((p) => (
                  <TableCell key={p.code}>{p.limits.aiQuestionsPerMonth}</TableCell>
                ))}
              </TableRow>
              <TableRow>
                <TableCell className="font-medium">Storage</TableCell>
                {plans.map((p) => (
                  <TableCell key={p.code}>{p.limits.storage}</TableCell>
                ))}
              </TableRow>
            </TableBody>
          </Table>
        </div>
      </div>
    </div>
  );
}
