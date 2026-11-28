"""Grounded answer generation with numbered, verifiable citations."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Protocol

from .models import Citation, RetrievedChunk

NO_ANSWER = "I don't know based on the available documents."

SYSTEM_PROMPT = f"""You answer questions about internal operations documentation.

Rules:
- Use ONLY the numbered sources provided. Do not use prior knowledge.
- If the sources do not contain the answer, reply with exactly: "{NO_ANSWER}"
- Cite every factual sentence with its source number in square brackets, e.g. [1] or [2][3].
- Be concise. Use short bullet points for procedures and steps.
- Never invent sources, numbers, names, commands or URLs."""

_CITATION = re.compile(r"\[(\d+)\]")


def format_sources(chunks: Sequence[RetrievedChunk]) -> str:
    blocks = []
    for number, chunk in enumerate(chunks, start=1):
        location = f"{chunk.title} > {chunk.section}" if chunk.section else chunk.title
        blocks.append(f"[{number}] {location} ({chunk.source})\n{chunk.content}")
    return "\n\n---\n\n".join(blocks)


def extract_citations(text: str, chunks: Sequence[RetrievedChunk]) -> list[Citation]:
    """Citations in order of first appearance. Numbers that match no source are dropped."""
    seen: set[int] = set()
    citations: list[Citation] = []
    for match in _CITATION.finditer(text):
        number = int(match.group(1))
        if number in seen or not 1 <= number <= len(chunks):
            continue
        seen.add(number)
        chunk = chunks[number - 1]
        citations.append(
            Citation(number=number, source=chunk.source, title=chunk.title, section=chunk.section)
        )
    return citations


class Generator(Protocol):
    def generate(self, question: str, chunks: Sequence[RetrievedChunk]) -> str: ...


class AzureOpenAIGenerator:
    def __init__(
        self,
        client: Any,
        deployment: str,
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> None:
        self._client = client
        self._deployment = deployment
        self._temperature = temperature
        self._max_tokens = max_tokens

    def generate(self, question: str, chunks: Sequence[RetrievedChunk]) -> str:
        response = self._client.chat.completions.create(
            model=self._deployment,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Sources:\n\n{format_sources(chunks)}\n\nQuestion: {question}",
                },
            ],
        )
        return (response.choices[0].message.content or "").strip()
