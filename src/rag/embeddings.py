"""Text embeddings via an Azure OpenAI embedding deployment."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class AzureOpenAIEmbedder:
    def __init__(
        self,
        client: Any,
        deployment: str,
        dimensions: int | None = None,
        batch_size: int = 16,
    ) -> None:
        self._client = client
        self._deployment = deployment
        self._dimensions = dimensions
        self._batch_size = batch_size

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            kwargs: dict[str, Any] = {
                "model": self._deployment,
                "input": list(texts[start : start + self._batch_size]),
            }
            if self._dimensions:
                kwargs["dimensions"] = self._dimensions
            response = self._client.embeddings.create(**kwargs)
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda d: d.index))
        return vectors
