/**
 * Single source of truth for public non-secret plan catalog in Phase 1.
 *
 * NOTE: Commercial prices and limits below are configurable development/sandbox
 * placeholders per STUDYNEST_MASTER.md. Final pricing, currency, tax, and
 * checkout provider activation require explicit owner approval in Phase 8.
 */

export type BillingInterval = "month" | "year";

export interface PlanTierConfig {
  code: "free" | "plus" | "pro";
  name: string;
  tagline: string;
  highlighted?: boolean;
  monthlyPriceUsdMinor: number; // integer cents (0 for free)
  yearlyPriceUsdMinor: number; // integer cents billed annually
  limits: {
    subjects: string;
    documents: string;
    aiQuestionsPerMonth: string;
    storage: string;
    studyTools: string;
  };
  features: string[];
  ctaLabel: string;
}

export const PLAN_CATALOG_IS_SANDBOX_PLACEHOLDER = true;

export const PLAN_CATALOG: PlanTierConfig[] = [
  {
    code: "free",
    name: "Free",
    tagline: "Get started with private document workspaces and cited answers.",
    monthlyPriceUsdMinor: 0,
    yearlyPriceUsdMinor: 0,
    limits: {
      subjects: "Up to 2 subjects",
      documents: "Up to 5 documents",
      aiQuestionsPerMonth: "25 AI questions / month",
      storage: "50 MB private storage",
      studyTools: "Notes, basic flashcards & quizzes",
    },
    features: [
      "Private tenant-isolated workspace",
      "PDF (text), DOCX, TXT & Markdown ingestion",
      "Source-grounded RAG chat with exact citations",
      "Manual notes, flashcards & quiz practice",
      "Study planner and honest progress tracking",
    ],
    ctaLabel: "Start Free",
  },
  {
    code: "plus",
    name: "Student Plus",
    tagline: "Expanded limits for full-semester coursework and exam prep.",
    highlighted: true,
    monthlyPriceUsdMinor: 900,
    yearlyPriceUsdMinor: 8400,
    limits: {
      subjects: "Up to 15 subjects",
      documents: "Up to 100 documents",
      aiQuestionsPerMonth: "500 AI questions / month",
      storage: "1 GB private storage",
      studyTools: "Full AI summaries, flashcards & quizzes",
    },
    features: [
      "Everything in Free",
      "Higher monthly AI question & generation allowance",
      "Multi-document retrieval across subjects",
      "AI-generated summaries, flashcard decks & quizzes",
      "Priority document ingestion queue",
    ],
    ctaLabel: "Choose Student Plus",
  },
  {
    code: "pro",
    name: "Study Pro",
    tagline: "High-volume research and intensive exam preparation.",
    monthlyPriceUsdMinor: 1900,
    yearlyPriceUsdMinor: 18000,
    limits: {
      subjects: "Up to 50 subjects",
      documents: "Up to 500 documents",
      aiQuestionsPerMonth: "2,000 AI questions / month",
      storage: "5 GB private storage",
      studyTools: "High-cap AI tools + export workflows",
    },
    features: [
      "Everything in Student Plus",
      "High-volume bounded AI quota with cost transparency",
      "Large document collections & multi-source synthesis",
      "Full data export & priority processing",
      "Monthly quota resets even on annual billing",
    ],
    ctaLabel: "Choose Study Pro",
  },
];

export function formatUsdFromMinor(minorUnits: number): string {
  const dollars = minorUnits / 100;
  return Number.isInteger(dollars) ? `$${dollars}` : `$${dollars.toFixed(2)}`;
}
