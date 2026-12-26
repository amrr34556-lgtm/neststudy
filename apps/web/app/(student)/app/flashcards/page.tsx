"use client";

import { Layers, Play, Plus } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { StudentShell } from "@/components/shells/student-shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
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
  const [manualTitle, setManualTitle] = useState("");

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

  async function handleCreateManualDeck() {
    if (!accessToken || !workspaceId || !manualTitle.trim()) return;
    await apiClient.request(`/api/v1/workspaces/${workspaceId}/decks`, {
      method: "POST",
      accessToken,
      body: { title: manualTitle.trim() },
    });
    setManualTitle("");
    pushToast({ tone: "success", title: "Manual deck created" });
    await load();
  }

  return (
    <StudentShell pageTitle="Flashcard Decks" breadcrumb="Workspace / Flashcards">
      <div className="space-y-6">
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Generate Deck from Ready Sources</CardTitle>
              <CardDescription>Build active-recall cards backed by your indexed materials.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input
                placeholder="Deck title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
              <Select
                aria-label="Select source document"
                value={docId}
                onChange={(e) => setDocId(e.target.value)}
              >
                <option value="">Select ready document...</option>
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                  </option>
                ))}
              </Select>
              <Button onClick={handleGenerateDeck} disabled={!accessToken || !docId}>
                <Layers className="h-4 w-4" aria-hidden="true" />
                Generate Deck
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Create Manual Deck</CardTitle>
              <CardDescription>Start an empty deck and add your own flashcards.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input
                placeholder="e.g. Organic Chemistry Functional Groups"
                value={manualTitle}
                onChange={(e) => setManualTitle(e.target.value)}
              />
              <Button
                variant="secondary"
                onClick={handleCreateManualDeck}
                disabled={!accessToken || !manualTitle.trim()}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Create Manual Deck
              </Button>
            </CardContent>
          </Card>
        </div>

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
