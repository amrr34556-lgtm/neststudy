import type { Metadata } from "next";
import { PricingCatalog } from "@/components/pricing-catalog";

export const metadata: Metadata = {
  title: "Pricing",
  description:
    "Compare StudyNest Free, Student Plus, and Study Pro monthly and yearly plans.",
};

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
      <div className="mx-auto max-w-2xl text-center">
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-foreground sm:text-4xl">
          Simple plans for every student
        </h1>
        <p className="mt-3 text-base text-muted">
          Start free and upgrade when you need higher document and monthly question limits.
        </p>
      </div>

      <div className="mt-10">
        <PricingCatalog />
      </div>
    </div>
  );
}
