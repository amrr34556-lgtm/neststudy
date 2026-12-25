import type { Metadata } from "next";
import { PricingCatalog } from "@/components/pricing-catalog";
import { Badge } from "@/components/ui/badge";

export const metadata: Metadata = {
  title: "Pricing",
  description:
    "Compare StudyNest Free, Student Plus, and Study Pro monthly and yearly plans.",
};

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
      <div className="mx-auto max-w-2xl text-center">
        <Badge variant="default">Transparent Quotas</Badge>
        <h1 className="mt-3 font-display text-3xl font-extrabold tracking-tight text-foreground sm:text-4xl">
          Simple plans for every stage of study
        </h1>
        <p className="mt-3 text-base text-muted">
          Start free with your own private workspace. Upgrade when you need more subjects,
          documents, and monthly AI generation capacity.
        </p>
      </div>

      <div className="mt-10">
        <PricingCatalog />
      </div>
    </div>
  );
}
