"""CLI: load -> chunk -> embed -> index.

python -m rag.ingest data/sample --recreate
python -m rag.ingest data/sample --dry-run          # chunk only, no Azure calls
python -m rag.ingest --delete-index rag-docs-pr-42  # clean up an ephemeral index
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from pathlib import Path

from .chunking import chunk_document
from .loaders import load_documents

logger = logging.getLogger("rag.ingest")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("path", type=Path, nargs="?", help="file or directory to ingest")
    parser.add_argument("--index", help="index name (default: AZURE_SEARCH_INDEX)")
    parser.add_argument("--strategy", choices=["markdown", "fixed"], default="markdown")
    parser.add_argument("--chunk-size", type=int, default=800)
    parser.add_argument("--chunk-overlap", type=int, default=120)
    parser.add_argument("--recreate", action="store_true", help="drop and rebuild the index")
    parser.add_argument("--dry-run", action="store_true", help="chunk and report; no Azure calls")
    parser.add_argument("--delete-index", metavar="NAME", help="delete an index and exit")
    args = parser.parse_args(argv)
    if not args.path and not args.delete_index:
        parser.error("path is required unless --delete-index is given")
    return args


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _parse(argv)

    if args.delete_index:
        from .config import get_settings
        from .factory import index_client
        from .search_index import delete_index

        delete_index(index_client(get_settings()), args.delete_index)
        logger.info("deleted index %s", args.delete_index)
        return 0

    documents = load_documents(args.path)
    chunks = [
        chunk
        for doc in documents
        for chunk in chunk_document(doc, args.strategy, args.chunk_size, args.chunk_overlap)
    ]
    if not chunks:
        logger.error("no content found under %s", args.path)
        return 1

    sizes = sorted(len(c.content) for c in chunks)
    logger.info(
        "%d documents -> %d chunks (strategy=%s, median %d chars, max %d chars)",
        len(documents),
        len(chunks),
        args.strategy,
        sizes[len(sizes) // 2],
        sizes[-1],
    )
    if args.dry_run:
        for source, count in sorted(Counter(c.source for c in chunks).items()):
            print(f"{count:4d}  {source}")
        return 0

    from .config import get_settings
    from .factory import embedder, index_client, search_client
    from .search_index import build_index, ensure_index, upload_chunks

    settings = get_settings()
    index_name = args.index or settings.azure_search_index
    ensure_index(
        index_client(settings),
        build_index(index_name, settings.embedding_dimensions),
        recreate=args.recreate,
    )
    vectors = embedder(settings).embed([c.embedding_text for c in chunks])
    uploaded = upload_chunks(search_client(settings, index_name), chunks, vectors)
    logger.info("indexed %d chunks into %s", uploaded, index_name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
