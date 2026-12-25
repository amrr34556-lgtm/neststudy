# ADR-003: AI Provider Abstraction and Embedding Profile Isolation

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
StudyNest supports OpenAI and Google Gemini for LLM generation and embeddings, and must prevent incompatible vector spaces from being mixed in pgvector.

## Decision
1. **Provider Interface:** All AI calls pass through a typed internal adapter interface (`generate`, `stream`, `embed`, `health`) returning normalized token counts, latency, provider request IDs, and mapped error categories.
2. **Embedding Profile Isolation:** Each embedding model+revision+dimension+metric configuration is registered in `embedding_profiles` and stored in its own fixed-dimension physical table (`chunk_embeddings_<profile>`). Vectors from different models are never mixed in the same index.
3. **Generation Failover vs. Embedding Compatibility:** Configured generation failover (e.g., OpenAI -> Gemini) is allowed only for allowlisted models when safe and recorded; embedding failures NEVER substitute an incompatible provider's vectors.
4. **Deterministic Testing:** CI and local unit/integration tests use deterministic test-double adapters; live provider smoke tests are opt-in with explicit credentials and budget caps.

## Consequences
- Safe model upgrades via dual-write/backfill embedding migrations.
- Predictable cost accounting and quota reservation across providers.
