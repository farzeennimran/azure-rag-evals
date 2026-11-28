"""The RAG pipeline: retrieve, filter, generate, cite."""

from __future__ import annotations

import time

from .generator import NO_ANSWER, Generator, extract_citations
from .models import Answer
from .retriever import Retriever


class RAGPipeline:
    def __init__(
        self,
        retriever: Retriever,
        generator: Generator,
        top_k: int = 5,
        min_reranker_score: float | None = None,
    ) -> None:
        self.retriever = retriever
        self.generator = generator
        self.top_k = top_k
        self.min_reranker_score = min_reranker_score

    def answer(self, question: str, top_k: int | None = None) -> Answer:
        started = time.perf_counter()
        chunks = self.retriever.retrieve(question, top_k or self.top_k)

        if self.min_reranker_score is not None:
            # Drop weak matches so the model is not tempted to answer from noise.
            chunks = [
                c
                for c in chunks
                if c.reranker_score is None or c.reranker_score >= self.min_reranker_score
            ]

        # Nothing relevant retrieved: abstain without spending tokens.
        text = self.generator.generate(question, chunks) if chunks else NO_ANSWER

        return Answer(
            question=question,
            text=text,
            citations=extract_citations(text, chunks),
            contexts=chunks,
            latency_ms=(time.perf_counter() - started) * 1000,
        )
