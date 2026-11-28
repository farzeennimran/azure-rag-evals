"""Load Markdown, text, HTML and PDF files into `Document` objects."""

from __future__ import annotations

import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path

from .models import Document

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".html", ".htm", ".pdf"}
_MD_TITLE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


class _HTMLToText(HTMLParser):
    """Strip tags but keep structure: headings become Markdown headings, blocks become lines."""

    _SKIP = {"script", "style", "noscript", "nav", "footer"}
    _BLOCK = {"p", "div", "li", "tr", "br", "section", "article", "pre", "table"}
    _HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._HEADINGS and not self._skip_depth:
            self._parts.append("\n\n" + "#" * self._HEADINGS[tag] + " ")
        elif tag == "li" and not self._skip_depth:
            self._parts.append("\n- ")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._HEADINGS or tag in self._BLOCK:
            self._parts.append("\n\n" if tag != "li" else "")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._parts.append(re.sub(r"[ \t]+", " ", data))

    def text(self) -> str:
        joined = "".join(self._parts)
        joined = re.sub(r"[ \t]*\n[ \t]*", "\n", joined)
        return re.sub(r"\n{3,}", "\n\n", joined).strip()


def _read_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()
    raw = path.read_text(encoding="utf-8", errors="replace")
    if suffix in {".html", ".htm"}:
        parser = _HTMLToText()
        parser.feed(raw)
        return parser.text()
    return raw.strip()


def _doc_id(relative_path: str) -> str:
    # Stable across machines and re-ingests, and safe to use inside Azure AI Search keys.
    return hashlib.sha1(relative_path.encode("utf-8")).hexdigest()[:16]


def _title(text: str, path: Path) -> str:
    match = _MD_TITLE.search(text)
    return (
        match.group(1).strip() if match else path.stem.replace("-", " ").replace("_", " ").title()
    )


def load_documents(root: Path) -> list[Document]:
    """Load one file, or every supported file under a directory (sorted, recursive)."""
    root = Path(root)
    if root.is_file():
        files, base = [root], root.parent
    elif root.is_dir():
        files = sorted(
            p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
        )
        base = root
    else:
        raise FileNotFoundError(root)

    documents: list[Document] = []
    for path in files:
        text = _read_text(path)
        if not text:
            continue
        relative = path.relative_to(base).as_posix()
        documents.append(
            Document(doc_id=_doc_id(relative), title=_title(text, path), source=relative, text=text)
        )
    return documents
