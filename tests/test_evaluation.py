from pathlib import Path

import yaml

from rag.evaluation.dataset import load_dataset
from rag.evaluation.metrics import (
    JudgeScore,
    abstained,
    citation_precision,
    hit_at_k,
    parse_judge_output,
    reciprocal_rank,
)
from rag.evaluation.runner import EvalConfig, check_gate, run, summarize, to_markdown
from rag.generator import NO_ANSWER
from rag.models import Answer, Citation
from rag.pipeline import RAGPipeline

ROOT = Path(__file__).resolve().parents[1]


class FixedJudge:
    def score(self, question, answer, contexts, reference):
        return JudgeScore(groundedness=5, relevance=4)


def test_retrieval_metrics():
    assert hit_at_k(["a", "b"], ["b"]) == 1.0
    assert hit_at_k(["a"], ["b"]) == 0.0
    assert reciprocal_rank(["x", "y", "b"], ["b"]) == 1 / 3
    assert reciprocal_rank(["x"], ["b"]) == 0.0


def test_citation_precision_and_abstention():
    cite = lambda s: Citation(1, s, "", "")  # noqa: E731
    answer = Answer("q", "t", [cite("a.md"), cite("b.md")], [], 0.0)
    assert citation_precision(answer, ["a.md"]) == 0.5
    assert citation_precision(Answer("q", "t", [], [], 0.0), ["a.md"]) == 0.0
    assert abstained(NO_ANSWER)
    assert abstained("Sorry — i don't know based on the available documents")
    assert not abstained("The limit is 600 [1].")


def test_parse_judge_output_clamps_and_survives_garbage():
    assert parse_judge_output(
        '{"groundedness": 9, "relevance": "3", "reason": "ok"}'
    ) == JudgeScore(5.0, 3.0, "ok")
    assert parse_judge_output("not json").groundedness is None


def test_dataset_is_valid_and_has_unanswerable_cases():
    cases = load_dataset(ROOT / "eval" / "dataset.jsonl")
    sources = {p.name for p in (ROOT / "data" / "sample").iterdir()}
    assert len(cases) >= 10
    assert any(not c.answerable for c in cases)
    for case in cases:
        assert set(case.relevant_sources) <= sources, f"{case.id} points to a missing file"


def test_eval_config_file_is_consistent():
    spec = yaml.safe_load((ROOT / "eval" / "configs.yaml").read_text())
    names = [EvalConfig(**c).name for c in spec["configs"]]
    assert spec["gate"]["config"] in names


def test_end_to_end_run_summary_and_gate(retriever, generator):
    cases = load_dataset(ROOT / "eval" / "dataset.jsonl")
    summaries, results = run(
        [EvalConfig("offline", "keyword")],
        cases,
        lambda cfg: RAGPipeline(retriever, generator, top_k=cfg.top_k),
        FixedJudge(),
    )
    summary = summaries["offline"]

    assert summary["n"] == len(cases) == len(results)
    assert 0.0 <= summary["hit_rate"] <= 1.0
    assert summary["groundedness"] is not None

    assert check_gate(summary, {"hit_rate": 0.0, "p95_latency_ms_max": 10_000}) == []
    failures = check_gate(summary, {"hit_rate": 1.01, "p95_latency_ms_max": -1})
    assert len(failures) == 2

    report = to_markdown(summaries, failures)
    assert "| `offline` |" in report
    assert "Quality gate: FAILED" in report


def test_summary_handles_abstentions():
    from rag.evaluation.runner import CaseResult

    rows = [
        CaseResult("c", "1", True, 1.0, 1.0, 1.0, False, 5.0, 5.0, 100.0, "a [1]"),
        CaseResult("c", "2", False, None, None, None, True, None, None, 50.0, NO_ANSWER),
    ]
    summary = summarize(rows)
    assert summary["hit_rate"] == 1.0
    assert summary["abstention_accuracy"] == 1.0
    assert summary["p95_latency_ms"] == 100.0
