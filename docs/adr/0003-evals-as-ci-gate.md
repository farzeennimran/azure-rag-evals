# ADR 0003: Evaluations as a CI quality gate

**Status:** accepted

## Context

In a RAG system, most regressions come from changes that look harmless: a prompt reword, a
new chunk size, an extra document, a model version bump. Unit tests cannot catch them,
because the code still runs; only the answers get worse.

## Decision

Treat the golden set as a test suite for quality:

1. Every PR that touches `src/`, `eval/` or `data/` ingests the corpus into a throwaway
   index named after the PR.
2. The runner evaluates every retrieval config and posts the table as a sticky PR comment,
   so reviewers see the effect of the change on quality.
3. The gate config (`hybrid_semantic`) must meet the thresholds in `eval/configs.yaml`,
   otherwise the job fails. Mark it as a required check with branch protection.
4. The index is deleted afterwards, even when the run fails.

Retrieval metrics are deterministic. The LLM judge runs at temperature 0, and thresholds are
set with headroom to absorb judge noise.

## Consequences

- Each PR costs a few cents in tokens and adds a few minutes of CI time.
- The golden set has to grow with the corpus: every bug report about a bad answer should
  become a new eval case.
- Fork PRs cannot get OIDC tokens, so the eval job is skipped for them.
