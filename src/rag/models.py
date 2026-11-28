"""Plain data types shared across ingestion, retrieval, generation and evaluation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    """A source document after loading, before chunking."""

    doc_id: str
    title: str
    source: str
    text: str


@dataclass(frozen=True)
class Chunk:
    """A retrievable unit of a document."""

    id: str
    doc_id: str
    title: str
    source: str
    section: str
    content: str
    chunk_index: int

    @property
    def embedding_text(self) -> str:
        """Text sent to the embedding model.

        Prefixing title and section gives short chunks the context they lose when split
        out of their document, which measurably helps vector recall.
        """
        header = f"{self.title} > {self.section}" if self.section else self.title
        return f"{header}\n\n{self.content}"


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk returned by the retriever, with its scores."""

    id: str
    title: str
    source: str
    section: str
    content: str
    score: float
    reranker_score: float | None = None


@dataclass(frozen=True)
class Citation:
    """A numbered source the generated answer actually cites."""

    number: int
    source: str
    title: str
    section: str


@dataclass
class Answer:
    question: str
    text: str
    citations: list[Citation]
    contexts: list[RetrievedChunk]
    latency_ms: float
