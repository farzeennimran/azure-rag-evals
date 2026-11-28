# Architecture

## Components

| Component | Azure service | Role |
|---|---|---|
| Models | Azure AI Services (Azure AI Foundry resource) | `gpt-4.1-mini` for answers and judging, `text-embedding-3-small` for vectors |
| Index | Azure AI Search (Basic) | BM25 full-text, HNSW vector field, semantic ranker |
| API | Azure Container Apps | FastAPI service, scales to zero, user-assigned managed identity |
| Images | Azure Container Registry | built by `az acr build`, pulled with managed identity |
| Telemetry | Application Insights + Log Analytics | OpenTelemetry traces, logs and dependency calls |
| IaC | Terraform (azurerm 4.x) | everything above, plus least-privilege RBAC |
| CI/CD | GitHub Actions with OIDC | lint, test, validate, eval gate, deploy |

## Ingestion

1. **Load**: Markdown and text as-is; HTML has scripts, styles, nav and footer stripped,
   with headings converted to Markdown; PDF via `pypdf`.
2. **Chunk**: the `markdown` strategy splits on headings and keeps the heading path
   (`Deployment Policy > Canary releases`) as the chunk's `section`, then packs whole
   paragraphs up to 800 characters. The `fixed` strategy is the baseline.
3. **Embed**: `title > section` is prefixed to the chunk text before embedding, so short
   chunks keep the context they lose when split out of the document.
4. **Index**: `merge_or_upload` in batches of 500; chunk keys are `<doc-hash>-<n>`, so
   re-ingesting is idempotent. Use `--recreate` when documents shrink or get removed.

## Query path

```mermaid
sequenceDiagram
    participant U as Client
    participant A as FastAPI /ask
    participant S as Azure AI Search
    participant O as Azure OpenAI

    U->>A: question
    A->>O: embed(question)
    O-->>A: vector
    A->>S: search_text + vector (k=50) + semantic rerank, top=5
    S-->>A: chunks + scores + reranker scores
    alt no chunks above the reranker threshold
        A-->>U: "I don't know based on the available documents."
    else
        A->>O: system prompt + numbered sources + question
        O-->>A: answer with [n] citations
        A-->>U: answer, citations, contexts, latency
    end
```

## Evaluation

The golden set (`eval/dataset.jsonl`) lists each question with its relevant source files
and a reference answer. Questions with no relevant source are *unanswerable* and test
abstention.

| Metric | How | Needs LLM |
|---|---|---|
| Hit@k | any retrieved chunk from a relevant source | no |
| MRR | 1 / rank of first relevant chunk | no |
| Citation precision | cited sources that are relevant / all cited sources | no |
| Abstention accuracy | unanswerable questions answered with the no-answer phrase | no |
| Groundedness | judge: is every claim supported by the retrieved context? (1–5) | yes |
| Relevance | judge: does it answer the question and agree with the reference? (1–5) | yes |
| p50 / p95 latency | end-to-end `pipeline.answer` time | no |

An answerable question the system refuses gets the minimum judge scores, so excessive
caution is penalised as well as hallucination.

## Security

- `local_auth_enabled = false` on AI Services and `local_authentication_enabled = false`
  on AI Search: keys cannot be used even if someone finds them.
- The API identity gets only `Cognitive Services OpenAI User`, `Search Index Data Reader`
  and `AcrPull`. Index writes are limited to operators and the CI identity.
- CI authenticates with GitHub OIDC federated credentials, so no secrets are stored in GitHub.
- For private networking, deploy into the
  [Azure AI landing zone](https://github.com/farzeennimran/azure-ai-terraform-landingzone)
  and set `public_network_access = false`.
