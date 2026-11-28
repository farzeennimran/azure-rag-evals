"""Shared fakes so the whole pipeline can be tested without Azure."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from rag.chunking import chunk_document
from rag.loaders import load_documents
from rag.models import RetrievedChunk

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "sample"


class KeywordOverlapRetriever:
    """Ranks sample chunks by word overlap with the query. Deterministic and offline."""

    def __init__(self) -> None:
        self.chunks = [c for d in load_documents(SAMPLE_DIR) for c in chunk_document(d)]

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        words = {w.strip("?.,").lower() for w in query.split() if len(w) > 3}
        scored = []
        for c in self.chunks:
            text = f"{c.section} {c.content}".lower()
            score = sum(w in text for w in words)
            if score:
                scored.append((score, c))
        scored.sort(key=lambda pair: -pair[0])
        return [
            RetrievedChunk(
                id=c.id,
                title=c.title,
                source=c.source,
                section=c.section,
                content=c.content,
                score=float(s),
            )
            for s, c in scored[:top_k]
        ]


class CitingGenerator:
    """Pretends to be an LLM: answers with the first source and cites it."""

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, question: str, chunks: Sequence[RetrievedChunk]) -> str:
        self.calls += 1
        return f"{chunks[0].content.splitlines()[0]} [1]"


@pytest.fixture
def retriever() -> KeywordOverlapRetriever:
    return KeywordOverlapRetriever()


@pytest.fixture
def generator() -> CitingGenerator:
    return CitingGenerator()
