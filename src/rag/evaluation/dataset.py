"""Golden question set: one JSON object per line."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    relevant_sources: list[str] = field(default_factory=list)
    reference_answer: str = ""

    @property
    def answerable(self) -> bool:
        """Cases with no relevant source test that the system abstains instead of guessing."""
        return bool(self.relevant_sources)


def load_dataset(path: Path) -> list[EvalCase]:
    cases = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            cases.append(EvalCase(**json.loads(line)))
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"{path}:{line_no}: invalid eval case: {exc}") from exc
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate case ids")
    return cases
