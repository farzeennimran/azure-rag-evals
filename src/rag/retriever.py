"""Retrieval over Azure AI Search in four modes, so they can be compared in evals.

* ``keyword``: BM25 full-text only
* ``vector``: embedding similarity only (HNSW)
* ``hybrid``: both, fused with Reciprocal Rank Fusion
* ``hybrid_semantic``: hybrid, then re-ranked by the Azure AI Search semantic ranker
"""

from __future__ import annotations

from typing import Any, Protocol

from azure.search.documents.models import VectorizedQuery

from .config import RetrievalMode
from .embeddings import Embedder
from .models import RetrievedChunk
from .search_index import SEMANTIC_CONFIG, VECTOR_FIELD

_SELECT = ["id", "title", "source", "section", "content"]


class Retriever(Protocol):
    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]: ...


class AzureSearchRetriever:
    def __init__(
        self,
        search_client: Any,
        embedder: Embedder,
        mode: RetrievalMode = "hybrid_semantic",
        semantic_config: str = SEMANTIC_CONFIG,
        candidate_k: int = 50,
    ) -> None:
        self._search = search_client
        self._embedder = embedder
        self._mode = mode
        self._semantic_config = semantic_config
        # Hybrid modes pull a wider candidate set so fusion and the reranker have room to work.
        self._candidate_k = candidate_k

    @property
    def mode(self) -> RetrievalMode:
        return self._mode

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        kwargs: dict[str, Any] = {
            "search_text": None if self._mode == "vector" else query,
            "select": _SELECT,
            "top": top_k,
        }
        if self._mode != "keyword":
            vector = self._embedder.embed([query])[0]
            k = top_k if self._mode == "vector" else max(top_k, self._candidate_k)
            kwargs["vector_queries"] = [
                VectorizedQuery(vector=vector, k_nearest_neighbors=k, fields=VECTOR_FIELD)
            ]
        if self._mode == "hybrid_semantic":
            kwargs["query_type"] = "semantic"
            kwargs["semantic_configuration_name"] = self._semantic_config

        return [
            RetrievedChunk(
                id=result["id"],
                title=result.get("title") or "",
                source=result.get("source") or "",
                section=result.get("section") or "",
                content=result.get("content") or "",
                score=float(result.get("@search.score") or 0.0),
                reranker_score=result.get("@search.reranker_score"),
            )
            for result in self._search.search(**kwargs)
        ]
