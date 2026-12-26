"use client";

import { Play, Sparkles } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiClient, type DocumentOut } from "@/lib/api-client";

interface DeckItem {
  id: string;
  title: string;
  description: string | null;
  card_count: number;
  due_count: number;
}

export default function FlashcardsPage() {
  const { accessToken, me } = useAuth();
  const { pushToast } = useToast();
  const workspaceId = me?.workspace.id ?? null;

  const [decks, setDecks] = useState<DeckItem[]>([]);
  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [title, setTitle] = useState("");
  const [docId, setDocId] = useState("");

  const load = useCallback(async () => {
    if (!accessToken || !workspaceId) return;
    const [deckList, docRes] = await Promise.all([
      apiClient.request<DeckItem[]>(`/api/v1/workspaces/${workspaceId}/decks`, { accessToken }),
      apiClient.listDocuments(accessToken, workspaceId, { status: "ready" }),
    ]);
    setDecks(deckList);
    setDocs(docRes.items);
  }, [accessToken, workspaceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleGenerateDeck() {
    if (!accessToken || !workspaceId || !docId) return;
    await apiClient.request(`/api/v1/workspaces/${workspaceId}/decks/generate`, {
      method: "POST",
      accessToken,
      body: { title: title.trim() || "Generated Study Deck", document_ids: [docId], card_count: 5 },
    });
    setTitle("");
    pushToast({ tone: "success", title: "Flashcard deck generated" });
    await load();
  }

  return (
    <StudentShell pageTitle="Flashcard Decks" breadcrumb="Workspace / Flashcards">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Generate Flashcard Deck from Ready Sources</CardTitle>
            <CardDescription>Create active-recall cards backed by your indexed materials.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Input
              placeholder="Deck title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="max-w-xs"
            />
            <select
              aria-label="Select source document"
              value={docId}
              onChange={(e) => setDocId(e.target.value)}
              className="min-h-[44px] rounded-lg border border-border bg-surface px-3 text-sm"
            >
              <option value="">Select ready document...</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </select>
            <Button onClick={handleGenerateDeck} disabled={!accessToken || !docId}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Generate Deck
            </Button>
          </CardContent>
        </Card>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {decks.map((deck) => (
            <Card key={deck.id}>
              <CardHeader>
                <CardTitle>{deck.title}</CardTitle>
                <CardDescription>{deck.description ?? "Active-recall study deck"}</CardDescription>
              </CardHeader>
              <CardContent className="flex items-center justify-between gap-2">
                <div className="flex gap-2">
                  <Badge variant="default">{deck.card_count} cards</Badge>
                  <Badge variant={deck.due_count > 0 ? "warning" : "success"}>
                    {deck.due_count} due
                  </Badge>
                </div>
                <Link
                  href={`/app/flashcards/${deck.id}/review`}
                  className={buttonVariants({ variant: "primary", size: "sm" })}
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  Review
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </StudentShell>
  );
}
