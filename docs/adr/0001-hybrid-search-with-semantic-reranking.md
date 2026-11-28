# ADR 0001: Hybrid search with semantic reranking as the default

**Status:** accepted

## Context

Operational docs mix two kinds of query:

- exact identifiers: CLI commands (`nimbusctl rollout undo`), header names
  (`X-RateLimit-Reset`), channel names, error codes
- paraphrased intent: "can I ship on a Friday?" when the document says "no deployments on Fridays"

Keyword search (BM25) is strong on the first and weak on the second. Vector search is the
opposite.

## Decision

Default to `hybrid_semantic`: run BM25 and vector search together, fuse them with
Reciprocal Rank Fusion over a wide candidate pool (k = 50), then let the Azure AI Search
semantic ranker reorder the results before taking the top 5.

All four modes stay selectable (`RETRIEVAL_MODE`) and are evaluated side by side on every PR,
so this default stays justified by data rather than assumption.

## Consequences

- Each query costs one embedding call; the semantic ranker needs Basic tier or above.
- Reranker scores (0–4) give a meaningful cut-off, `MIN_RERANKER_SCORE`, for abstaining
  when nothing relevant is found.
- If a future corpus shows no gain from reranking, the eval table will show it and the
  default can change with one config line.
