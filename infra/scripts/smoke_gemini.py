"""Sync browser-safe NEXT_PUBLIC env vars and run a live Gemini 2.5 Flash grounded smoke test."""

from __future__ import annotations

import pathlib
import sys

from app.core.config import get_settings
from app.rag.providers import EvidenceChunk, GeminiProvider, GenerationRequest


def main() -> int:
    settings = get_settings()

    web_env = pathlib.Path(__file__).resolve().parents[2] / "apps" / "web" / ".env.local"
    web_env.write_text(
        "\n".join(
            [
                "NEXT_PUBLIC_APP_URL=http://localhost:3000",
                "NEXT_PUBLIC_API_BASE_URL=http://localhost:8000",
                f"NEXT_PUBLIC_SUPABASE_URL={settings.supabase_url or ''}",
                f"NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY={settings.supabase_publishable_key or ''}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Synced {web_env}")

    if not settings.gemini_api_key:
        print("GEMINI_API_KEY is not configured.")
        return 2

    provider = GeminiProvider(
        settings.gemini_api_key,
        model_identifier=settings.gemini_model,
        thinking_level=settings.gemini_thinking_level,
        thinking_budget=settings.gemini_thinking_budget,
    )
    res = provider.generate(
        GenerationRequest(
            question="What generates ATP during oxidative phosphorylation?",
            evidence=[
                EvidenceChunk(
                    evidence_id="S1",
                    document_id="doc-1",
                    document_title="Bioenergetics.pdf",
                    revision_id="rev-1",
                    chunk_id="chunk-1",
                    page_no=14,
                    section_path="Page 14",
                    text="ATP synthase generates ATP during oxidative phosphorylation across the inner mitochondrial membrane.",
                    score=0.99,
                )
            ],
        )
    )
    print("Provider:", res.provider)
    print("Model:", res.model_identifier)
    print("Cited:", res.cited_evidence_ids)
    print("Tokens (in/out):", res.input_tokens, res.output_tokens)
    print("Latency ms:", res.latency_ms)
    print("Answer:", res.answer_markdown.strip()[:220])
    return 0


if __name__ == "__main__":
    sys.exit(main())
