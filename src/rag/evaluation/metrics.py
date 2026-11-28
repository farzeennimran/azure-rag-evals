"""Metrics.

Retrieval (no LLM needed):
* hit@k: did any retrieved chunk come from a relevant source?
* reciprocal rank: 1 / rank of the first relevant chunk (averaged into MRR)

Answer quality:
* citation precision: share of cited sources that are actually relevant
* abstention: on unanswerable questions, did the system say it doesn't know?
* groundedness / relevance: 1-5 scores from an LLM judge
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from ..generator import NO_ANSWER
from ..models import Answer, RetrievedChunk


def hit_at_k(retrieved_sources: Sequence[str], relevant: Sequence[str]) -> float:
    return 1.0 if set(retrieved_sources) & set(relevant) else 0.0


def reciprocal_rank(retrieved_sources: Sequence[str], relevant: Sequence[str]) -> float:
    relevant_set = set(relevant)
    for rank, source in enumerate(retrieved_sources, start=1):
        if source in relevant_set:
            return 1.0 / rank
    return 0.0


def citation_precision(answer: Answer, relevant: Sequence[str]) -> float:
    """An answer without citations scores 0: an uncited claim cannot be verified."""
    if not answer.citations:
        return 0.0
    relevant_set = set(relevant)
    return sum(c.source in relevant_set for c in answer.citations) / len(answer.citations)


def abstained(answer_text: str) -> bool:
    return NO_ANSWER.lower().rstrip(".") in answer_text.lower()


@dataclass(frozen=True)
class JudgeScore:
    groundedness: float | None
    relevance: float | None
    reason: str = ""


class Judge(Protocol):
    def score(
        self, question: str, answer: str, contexts: Sequence[RetrievedChunk], reference: str
    ) -> JudgeScore: ...


JUDGE_PROMPT = """You are grading a retrieval-augmented answer. Return only JSON.

Score each from 1 (worst) to 5 (best):
- "groundedness": is every claim in the ANSWER supported by the CONTEXT? Unsupported or
  invented details lower the score, even if they happen to be true.
- "relevance": does the ANSWER address the QUESTION and agree with the REFERENCE answer?

Respond as: {"groundedness": <1-5>, "relevance": <1-5>, "reason": "<one sentence>"}"""


class LLMJudge:
    def __init__(self, client: Any, deployment: str) -> None:
        self._client = client
        self._deployment = deployment

    def score(
        self, question: str, answer: str, contexts: Sequence[RetrievedChunk], reference: str
    ) -> JudgeScore:
        context = "\n\n".join(f"[{i}] {c.content}" for i, c in enumerate(contexts, 1))
        response = self._client.chat.completions.create(
            model=self._deployment,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": JUDGE_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"QUESTION:\n{question}\n\nREFERENCE:\n{reference}\n\n"
                        f"CONTEXT:\n{context}\n\nANSWER:\n{answer}"
                    ),
                },
            ],
        )
        return parse_judge_output(response.choices[0].message.content or "")


def parse_judge_output(raw: str) -> JudgeScore:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return JudgeScore(None, None, "judge returned invalid JSON")

    def clamp(value: Any) -> float | None:
        try:
            return min(5.0, max(1.0, float(value)))
        except (TypeError, ValueError):
            return None

    return JudgeScore(
        groundedness=clamp(data.get("groundedness")),
        relevance=clamp(data.get("relevance")),
        reason=str(data.get("reason", ""))[:300],
    )
