import pytest

from rag.chunking import chunk_document
from rag.loaders import load_documents
from rag.models import Document

from .conftest import SAMPLE_DIR


def test_loads_markdown_and_html_with_stable_ids():
    docs = load_documents(SAMPLE_DIR)
    by_source = {d.source: d for d in docs}

    assert "incident-response.md" in by_source
    assert by_source["incident-response.md"].title == "Incident Response Runbook"

    html = by_source["data-retention.html"]
    assert html.title == "Data Retention Policy"
    assert "## Backups" in html.text  # headings survive as Markdown
    assert "Home | Policies" not in html.text  # nav stripped
    assert "font-family" not in html.text  # styles stripped

    assert [d.doc_id for d in load_documents(SAMPLE_DIR)] == [d.doc_id for d in docs]


def test_markdown_chunks_keep_heading_path():
    doc = Document(
        "d1", "Guide", "guide.md", "# Guide\n\n## Setup\n\nInstall it.\n\n### Linux\n\nUse apt."
    )
    chunks = chunk_document(doc, "markdown")

    assert [c.section for c in chunks] == ["Guide > Setup", "Guide > Setup > Linux"]
    assert chunks[1].content == "Use apt."
    assert chunks[1].embedding_text.startswith("Guide > Guide > Setup > Linux")
    assert [c.id for c in chunks] == ["d1-0000", "d1-0001"]


def test_markdown_packs_paragraphs_up_to_chunk_size():
    paragraphs = [f"Paragraph {i} " + "word " * 30 for i in range(10)]
    doc = Document("d", "T", "t.md", "# T\n\n" + "\n\n".join(paragraphs))
    chunks = chunk_document(doc, "markdown", chunk_size=400, chunk_overlap=50)

    assert len(chunks) > 1
    assert all(len(c.content) <= 400 for c in chunks)
    # No paragraph is split across chunks when it fits on its own.
    for p in paragraphs:
        assert sum(p.strip() in c.content for c in chunks) == 1


def test_fixed_windows_overlap_and_respect_size():
    text = " ".join(f"w{i}" for i in range(500))
    chunks = chunk_document(Document("d", "T", "t.txt", text), "fixed", 200, 40)

    assert all(len(c.content) <= 200 for c in chunks)
    for a, b in zip(chunks, chunks[1:], strict=False):
        assert a.content.split()[-1] in b.content  # consecutive windows overlap
    assert chunks[-1].content.endswith("w499")


def test_long_paragraph_falls_back_to_windows():
    doc = Document("d", "T", "t.md", "# T\n\n" + "x " * 1000)
    chunks = chunk_document(doc, "markdown", chunk_size=300, chunk_overlap=30)
    assert len(chunks) > 3
    assert all(len(c.content) <= 300 for c in chunks)


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, -1)])
def test_rejects_bad_sizes(size, overlap):
    with pytest.raises(ValueError):
        chunk_document(Document("d", "T", "t", "text"), "fixed", size, overlap)
