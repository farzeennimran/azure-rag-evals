from types import SimpleNamespace

import pytest

from rag.embeddings import AzureOpenAIEmbedder
from rag.models import Chunk
from rag.retriever import AzureSearchRetriever
from rag.search_index import VECTOR_FIELD, build_index, upload_chunks


class FakeSearchClient:
    def __init__(self, results=None, fail_keys=()):
        self.calls = []
        self.results = results or []
        self.fail_keys = set(fail_keys)

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return iter(self.results)

    def merge_or_upload_documents(self, documents):
        self.calls.append(documents)
        return [
            SimpleNamespace(key=d["id"], succeeded=d["id"] not in self.fail_keys) for d in documents
        ]


class FakeEmbedder:
    def embed(self, texts):
        return [[0.1, 0.2, 0.3] for _ in texts]


def test_index_schema_has_key_vector_and_semantic_config():
    index = build_index("docs", dimensions=1536)
    fields = {f.name: f for f in index.fields}

    assert fields["id"].key is True
    assert fields[VECTOR_FIELD].vector_search_dimensions == 1536
    assert index.semantic_search.configurations[0].name == "default"


@pytest.mark.parametrize(
    "mode,expect_text,expect_vector,expect_semantic",
    [
        ("keyword", True, False, False),
        ("vector", False, True, False),
        ("hybrid", True, True, False),
        ("hybrid_semantic", True, True, True),
    ],
)
def test_retriever_builds_the_right_query(mode, expect_text, expect_vector, expect_semantic):
    hit = {
        "id": "a",
        "title": "T",
        "source": "s.md",
        "section": "",
        "content": "c",
        "@search.score": 0.03,
        "@search.reranker_score": 2.7,
    }
    client = FakeSearchClient(results=[hit])
    results = AzureSearchRetriever(client, FakeEmbedder(), mode=mode).retrieve("query", top_k=3)

    call = client.calls[0]
    assert (call["search_text"] == "query") is expect_text
    assert ("vector_queries" in call) is expect_vector
    assert (call.get("query_type") == "semantic") is expect_semantic
    assert call["top"] == 3
    if mode in ("hybrid", "hybrid_semantic"):
        assert call["vector_queries"][0].k_nearest_neighbors == 50  # wide candidate pool
    assert results[0].reranker_score == 2.7


def test_upload_raises_on_partial_failure():
    chunk = Chunk("d-0000", "d", "T", "s.md", "", "text", 0)
    client = FakeSearchClient(fail_keys={"d-0000"})
    with pytest.raises(RuntimeError, match="failed to index 1"):
        upload_chunks(client, [chunk], [[0.0]])


def test_embedder_batches_and_keeps_order():
    batches = []

    def create(model, input, dimensions=None):
        batches.append(input)
        data = [SimpleNamespace(index=i, embedding=[float(len(t))]) for i, t in enumerate(input)]
        return SimpleNamespace(data=list(reversed(data)))  # API may return out of order

    client = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    vectors = AzureOpenAIEmbedder(client, "emb", batch_size=2).embed(["a", "bb", "ccc"])

    assert batches == [["a", "bb"], ["ccc"]]
    assert vectors == [[1.0], [2.0], [3.0]]
