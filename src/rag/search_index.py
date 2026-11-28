"""Azure AI Search index schema and document upload."""

from __future__ import annotations

import contextlib
from collections.abc import Sequence
from typing import Any

from azure.core.exceptions import ResourceNotFoundError
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

from .models import Chunk

SEMANTIC_CONFIG = "default"
VECTOR_FIELD = "content_vector"
_VECTOR_PROFILE = "hnsw-profile"
_HNSW = "hnsw"


def build_index(name: str, dimensions: int) -> SearchIndex:
    """Index with keyword fields, an HNSW vector field and a semantic ranker config."""
    string = SearchFieldDataType.String
    fields = [
        SimpleField(name="id", type=string, key=True),
        SimpleField(name="doc_id", type=string, filterable=True),
        SearchableField(name="title", type=string),
        SimpleField(name="source", type=string, filterable=True, facetable=True),
        SearchableField(name="section", type=string),
        SearchableField(name="content", type=string),
        SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, sortable=True),
        SearchField(
            name=VECTOR_FIELD,
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=dimensions,
            vector_search_profile_name=_VECTOR_PROFILE,
        ),
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name=_HNSW)],
        profiles=[VectorSearchProfile(name=_VECTOR_PROFILE, algorithm_configuration_name=_HNSW)],
    )
    semantic_search = SemanticSearch(
        configurations=[
            SemanticConfiguration(
                name=SEMANTIC_CONFIG,
                prioritized_fields=SemanticPrioritizedFields(
                    title_field=SemanticField(field_name="title"),
                    content_fields=[SemanticField(field_name="content")],
                    keywords_fields=[SemanticField(field_name="section")],
                ),
            )
        ]
    )
    return SearchIndex(
        name=name, fields=fields, vector_search=vector_search, semantic_search=semantic_search
    )


def ensure_index(index_client: Any, index: SearchIndex, recreate: bool = False) -> None:
    if recreate:
        delete_index(index_client, index.name)
    index_client.create_or_update_index(index)


def delete_index(index_client: Any, name: str) -> None:
    with contextlib.suppress(ResourceNotFoundError):
        index_client.delete_index(name)


def upload_chunks(
    search_client: Any,
    chunks: Sequence[Chunk],
    vectors: Sequence[Sequence[float]],
    batch_size: int = 500,
) -> int:
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors")

    documents = [
        {
            "id": chunk.id,
            "doc_id": chunk.doc_id,
            "title": chunk.title,
            "source": chunk.source,
            "section": chunk.section,
            "content": chunk.content,
            "chunk_index": chunk.chunk_index,
            VECTOR_FIELD: list(vector),
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    for start in range(0, len(documents), batch_size):
        results = search_client.merge_or_upload_documents(
            documents=documents[start : start + batch_size]
        )
        failed = [r.key for r in results if not r.succeeded]
        if failed:
            raise RuntimeError(f"failed to index {len(failed)} chunks, e.g. {failed[:3]}")
    return len(documents)
