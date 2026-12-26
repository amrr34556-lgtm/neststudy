"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";

interface ReviewCard {
  id: string;
  front_text: string;
  back_text: string;
}

export default function FlashcardReviewPage() {
  const params = useParams<{ id: string }>();
  const { accessToken } = useAuth();
  const [cards, setCards] = useState<ReviewCard[]>([]);
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);

  useEffect(() => {
    if (!accessToken || !params.id) return;
    apiClient
      .request<ReviewCard[]>(`/api/v1/decks/${params.id}/due`, { accessToken })
      .then(setCards)
      .catch(() => {});
  }, [accessToken, params.id]);

  const current = cards[index];

  async function rate(rating: "again" | "hard" | "good" | "easy") {
    if (!accessToken || !current) return;
    await apiClient.request(`/api/v1/cards/${current.id}/review`, {
      method: "POST",
      accessToken,
      body: { rating, idempotency_key: `review-${current.id}-${index}-${Date.now()}` },
    });
    setRevealed(false);
    setIndex((i) => i + 1);
  }

  return (
    <StudentShell pageTitle="Flashcard Review" breadcrumb="Workspace / Flashcards / Review">
      <div className="mx-auto max-w-2xl space-y-6">
        {!current ? (
          <Card>
            <CardHeader>
              <CardTitle>Review session complete</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-muted">
                All due cards in this deck have been reviewed and scheduled.
              </p>
              <Link href="/app/flashcards" className={buttonVariants({ variant: "primary" })}>
                Return to Decks
              </Link>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader>
              <CardTitle>
                Card {index + 1} of {cards.length}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="rounded-xl border border-border bg-background p-6">
                <p className="text-xs font-semibold uppercase text-muted">Prompt</p>
                <p className="mt-2 text-lg font-semibold text-foreground">{current.front_text}</p>
              </div>

              {revealed ? (
                <>
                  <div className="rounded-xl border border-primary/40 bg-selected/50 p-6">
                    <p className="text-xs font-semibold uppercase text-primary">Answer</p>
                    <p className="mt-2 text-sm leading-relaxed text-foreground">
                      {current.back_text}
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <Button variant="destructive" onClick={() => rate("again")}>
                      Again
                    </Button>
                    <Button variant="secondary" onClick={() => rate("hard")}>
                      Hard
                    </Button>
                    <Button variant="primary" onClick={() => rate("good")}>
                      Good
                    </Button>
                    <Button variant="secondary" onClick={() => rate("easy")}>
                      Easy
                    </Button>
                  </div>
                </>
              ) : (
                <Button className="w-full" onClick={() => setRevealed(true)}>
                  Reveal Answer
                </Button>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </StudentShell>
  );
}
