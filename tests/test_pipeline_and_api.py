from types import SimpleNamespace

from fastapi.testclient import TestClient

from rag.api import app
from rag.generator import NO_ANSWER, AzureOpenAIGenerator, extract_citations, format_sources
from rag.models import RetrievedChunk
from rag.pipeline import RAGPipeline


def _chunk(n: int, score: float = 1.0, reranker: float | None = None) -> RetrievedChunk:
    return RetrievedChunk(f"c{n}", f"Doc {n}", f"doc{n}.md", "Sec", f"content {n}", score, reranker)


def test_extract_citations_dedupes_and_drops_unknown_numbers():
    chunks = [_chunk(1), _chunk(2)]
    citations = extract_citations("A [2]. B [1][2]. C [7].", chunks)
    assert [(c.number, c.source) for c in citations] == [(2, "doc2.md"), (1, "doc1.md")]


def test_format_sources_numbers_each_chunk():
    text = format_sources([_chunk(1), _chunk(2)])
    assert text.startswith("[1] Doc 1 > Sec (doc1.md)\ncontent 1")
    assert "[2] Doc 2 > Sec (doc2.md)" in text


def test_pipeline_answers_with_citation(retriever, generator):
    answer = RAGPipeline(retriever, generator).answer("What triggers an automatic rollback canary?")
    assert answer.contexts[0].source == "deployment-policy.md"
    assert answer.citations[0].source == "deployment-policy.md"
    assert answer.latency_ms >= 0


def test_pipeline_abstains_without_calling_llm_when_nothing_retrieved(generator):
    empty = SimpleNamespace(retrieve=lambda q, k: [])
    answer = RAGPipeline(empty, generator).answer("anything")
    assert answer.text == NO_ANSWER
    assert generator.calls == 0


def test_pipeline_filters_low_reranker_scores(generator):
    weak = SimpleNamespace(retrieve=lambda q, k: [_chunk(1, reranker=0.5), _chunk(2, reranker=2.5)])
    answer = RAGPipeline(weak, generator, min_reranker_score=1.5).answer("q")
    assert [c.id for c in answer.contexts] == ["c2"]


def test_generator_sends_sources_and_question():
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        message = SimpleNamespace(content=" Answer [1] ")
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    out = AzureOpenAIGenerator(client, "gpt").generate("Why?", [_chunk(1)])

    assert out == "Answer [1]"
    assert captured["model"] == "gpt"
    assert captured["temperature"] == 0.0
    assert "[1] Doc 1" in captured["messages"][1]["content"]
    assert captured["messages"][1]["content"].endswith("Question: Why?")


def test_api_ask_and_health(retriever, generator):
    app.state.pipeline = RAGPipeline(retriever, generator, top_k=3)
    try:
        with TestClient(app) as client:
            assert client.get("/healthz").json()["status"] == "ok"

            response = client.post("/ask", json={"question": "What is the Pro plan rate limit?"})
            assert response.status_code == 200
            body = response.json()
            assert body["citations"][0]["source"] == "api-rate-limits.md"
            assert len(body["contexts"]) <= 3

            assert client.post("/ask", json={"question": "hi"}).status_code == 422
            assert client.post("/ask", json={"question": "valid?", "top_k": 99}).status_code == 422
    finally:
        app.state.pipeline = None
