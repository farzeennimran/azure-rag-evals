"""Run the golden set against one or more pipeline configs and report or gate on the results.

python -m rag.evaluation.runner                       # all configs, with LLM judge
python -m rag.evaluation.runner --no-judge            # retrieval + citation metrics only
python -m rag.evaluation.runner --gate                # exit 1 if thresholds are missed
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from ..pipeline import RAGPipeline
from .dataset import EvalCase, load_dataset
from .metrics import Judge, abstained, citation_precision, hit_at_k, reciprocal_rank

logger = logging.getLogger("rag.eval")


@dataclass(frozen=True)
class EvalConfig:
    name: str
    retrieval_mode: str
    top_k: int = 5
    index: str | None = None


@dataclass
class CaseResult:
    config: str
    case_id: str
    answerable: bool
    hit: float | None
    reciprocal_rank: float | None
    citation_precision: float | None
    abstained: bool
    groundedness: float | None
    relevance: float | None
    latency_ms: float
    answer: str


def evaluate(
    pipeline: RAGPipeline, cases: Sequence[EvalCase], config_name: str, judge: Judge | None = None
) -> list[CaseResult]:
    results = []
    for case in cases:
        answer = pipeline.answer(case.question)
        sources = [c.source for c in answer.contexts]
        did_abstain = abstained(answer.text)
        groundedness = relevance = None
        if judge is not None and case.answerable:
            if did_abstain:
                # Refusing an answerable question is the worst outcome, so it scores the minimum.
                groundedness = relevance = 1.0
            else:
                score = judge.score(
                    case.question, answer.text, answer.contexts, case.reference_answer
                )
                groundedness, relevance = score.groundedness, score.relevance
        results.append(
            CaseResult(
                config=config_name,
                case_id=case.id,
                answerable=case.answerable,
                hit=hit_at_k(sources, case.relevant_sources) if case.answerable else None,
                reciprocal_rank=(
                    reciprocal_rank(sources, case.relevant_sources) if case.answerable else None
                ),
                citation_precision=(
                    citation_precision(answer, case.relevant_sources) if case.answerable else None
                ),
                abstained=did_abstain,
                groundedness=groundedness,
                relevance=relevance,
                latency_ms=answer.latency_ms,
                answer=answer.text,
            )
        )
    return results


def _mean(values: Sequence[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return round(statistics.fmean(present), 3) if present else None


def _percentile(values: Sequence[float], pct: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * len(ordered)) - 1))
    return round(ordered[index], 1)


def summarize(results: Sequence[CaseResult]) -> dict[str, Any]:
    unanswerable = [r for r in results if not r.answerable]
    latencies = [r.latency_ms for r in results]
    return {
        "n": len(results),
        "hit_rate": _mean([r.hit for r in results]),
        "mrr": _mean([r.reciprocal_rank for r in results]),
        "citation_precision": _mean([r.citation_precision for r in results]),
        "groundedness": _mean([r.groundedness for r in results]),
        "relevance": _mean([r.relevance for r in results]),
        "abstention_accuracy": (
            _mean([1.0 if r.abstained else 0.0 for r in unanswerable]) if unanswerable else None
        ),
        "p50_latency_ms": _percentile(latencies, 50) if latencies else None,
        "p95_latency_ms": _percentile(latencies, 95) if latencies else None,
    }


def check_gate(summary: dict[str, Any], thresholds: dict[str, float]) -> list[str]:
    failures = []
    for key, threshold in thresholds.items():
        is_max = key.endswith("_max")
        metric = key.removesuffix("_max")
        value = summary.get(metric)
        if value is None:
            failures.append(f"{metric}: not measured")
        elif (value > threshold) if is_max else (value < threshold):
            op = "<=" if is_max else ">="
            failures.append(f"{metric}: {value} (needs {op} {threshold})")
    return failures


_COLUMNS = [
    ("hit_rate", "Hit@k"),
    ("mrr", "MRR"),
    ("citation_precision", "Citation precision"),
    ("groundedness", "Groundedness (1-5)"),
    ("relevance", "Relevance (1-5)"),
    ("abstention_accuracy", "Abstention"),
    ("p50_latency_ms", "p50 ms"),
    ("p95_latency_ms", "p95 ms"),
]


def to_markdown(summaries: dict[str, dict[str, Any]], gate_failures: list[str] | None) -> str:
    def fmt(v: Any) -> str:
        return "–" if v is None else (f"{v:.2f}" if isinstance(v, float) and v < 100 else str(v))

    lines = [
        "## RAG evaluation results",
        "",
        "| Config | " + " | ".join(title for _, title in _COLUMNS) + " |",
        "|---|" + "---|" * len(_COLUMNS),
    ]
    for name, summary in summaries.items():
        lines.append(f"| `{name}` | " + " | ".join(fmt(summary[k]) for k, _ in _COLUMNS) + " |")
    n = next(iter(summaries.values()))["n"] if summaries else 0
    lines += ["", f"_{n} questions per config._"]
    if gate_failures is not None:
        lines.append("")
        if gate_failures:
            lines.append("**Quality gate: FAILED**")
            lines += [f"- {f}" for f in gate_failures]
        else:
            lines.append("**Quality gate: passed** ✅")
    return "\n".join(lines) + "\n"


def run(
    configs: Sequence[EvalConfig],
    cases: Sequence[EvalCase],
    pipeline_for: Callable[[EvalConfig], RAGPipeline],
    judge: Judge | None,
) -> tuple[dict[str, dict[str, Any]], list[CaseResult]]:
    summaries: dict[str, dict[str, Any]] = {}
    all_results: list[CaseResult] = []
    for config in configs:
        logger.info("evaluating %s (%d questions)", config.name, len(cases))
        results = evaluate(pipeline_for(config), cases, config.name, judge)
        summaries[config.name] = summarize(results)
        all_results.extend(results)
    return summaries, all_results


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--config", type=Path, default=Path("eval/configs.yaml"))
    parser.add_argument("--only", nargs="*", help="run only these config names")
    parser.add_argument("--no-judge", action="store_true", help="skip LLM-as-judge scoring")
    parser.add_argument("--gate", action="store_true", help="exit 1 if the gate config misses")
    args = parser.parse_args(argv)

    spec = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    configs = [EvalConfig(**c) for c in spec["configs"]]
    if args.only:
        configs = [c for c in configs if c.name in set(args.only)]
    cases = load_dataset(Path(spec["dataset"]))

    from ..config import get_settings
    from ..factory import openai_client, pipeline
    from .metrics import LLMJudge

    settings = get_settings()
    judge = None
    if spec.get("judge", True) and not args.no_judge:
        judge = LLMJudge(openai_client(settings), settings.chat_deployment)

    def pipeline_for(config: EvalConfig) -> RAGPipeline:
        return pipeline(
            settings, mode=config.retrieval_mode, index=config.index, top_k=config.top_k
        )  # type: ignore[arg-type]

    summaries, results = run(configs, cases, pipeline_for, judge)

    gate_failures = None
    if args.gate:
        gate = spec["gate"]
        if gate["config"] not in summaries:
            parser.error(f"gate config {gate['config']!r} was not run")
        gate_failures = check_gate(summaries[gate["config"]], gate["thresholds"])

    out_dir = Path(spec.get("output_dir", "eval/results"))
    out_dir.mkdir(parents=True, exist_ok=True)
    report = to_markdown(summaries, gate_failures)
    (out_dir / "latest.md").write_text(report, encoding="utf-8")
    (out_dir / "latest.json").write_text(
        json.dumps({"summaries": summaries, "cases": [asdict(r) for r in results]}, indent=2),
        encoding="utf-8",
    )
    print(report)
    return 1 if gate_failures else 0


if __name__ == "__main__":
    sys.exit(main())
