"""Chunking strategies.

* ``fixed``: sliding character windows with overlap, broken on word boundaries.
  A simple baseline that ignores document structure.
* ``markdown``: split on headings first, keep the heading path as the chunk's
  ``section``, then pack whole paragraphs up to ``chunk_size``. Paragraphs that are
  longer than ``chunk_size`` on their own fall back to fixed windows.

Both are compared in the eval harness, so the choice is backed by numbers.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Literal

from .models import Chunk, Document

Strategy = Literal["markdown", "fixed"]

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.MULTILINE)
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def chunk_document(
    doc: Document,
    strategy: Strategy = "markdown",
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[Chunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

    if strategy == "fixed":
        pieces = [("", window) for window in _windows(doc.text, chunk_size, chunk_overlap)]
    elif strategy == "markdown":
        pieces = list(_markdown_pieces(doc.text, chunk_size, chunk_overlap))
    else:
        raise ValueError(f"unknown chunking strategy: {strategy!r}")

    pieces = [(section, text) for section, text in pieces if text.strip()]
    return [
        Chunk(
            id=f"{doc.doc_id}-{i:04d}",
            doc_id=doc.doc_id,
            title=doc.title,
            source=doc.source,
            section=section,
            content=text,
            chunk_index=i,
        )
        for i, (section, text) in enumerate(pieces)
    ]


def _windows(text: str, size: int, overlap: int) -> list[str]:
    """Sliding windows of at most ``size`` characters that avoid cutting words in half."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]

    windows: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size // 2, end)
            if cut != -1:
                end = cut
        windows.append(text[start:end].strip())
        if end >= len(text):
            break
        next_start = end - overlap
        space = text.find(" ", next_start, end)
        next_start = space + 1 if space != -1 else next_start
        start = max(next_start, start + 1)  # always make progress
    return [w for w in windows if w]


def _sections(text: str) -> Iterator[tuple[str, str]]:
    """Yield ``(heading path, body)`` pairs, e.g. ``("Runbook > Rollback", "...")``."""
    matches = list(_HEADING.finditer(text))
    if not matches:
        yield "", text
        return

    preamble = text[: matches[0].start()]
    if preamble.strip():
        yield "", preamble

    stack: list[tuple[int, str]] = []
    for i, match in enumerate(matches):
        level, heading = len(match.group(1)), match.group(2).strip()
        stack = [(lvl, h) for lvl, h in stack if lvl < level] + [(level, heading)]
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[match.end() : end]
        if body.strip():
            yield " > ".join(h for _, h in stack), body


def _markdown_pieces(text: str, size: int, overlap: int) -> Iterator[tuple[str, str]]:
    for section, body in _sections(text):
        buffer: list[str] = []
        for paragraph in (p.strip() for p in _PARAGRAPH_BREAK.split(body)):
            if not paragraph:
                continue
            if len(paragraph) > size:
                if buffer:
                    yield section, "\n\n".join(buffer)
                    buffer = []
                for window in _windows(paragraph, size, overlap):
                    yield section, window
                continue
            if buffer and len("\n\n".join([*buffer, paragraph])) > size:
                yield section, "\n\n".join(buffer)
                buffer = []
            buffer.append(paragraph)
        if buffer:
            yield section, "\n\n".join(buffer)
