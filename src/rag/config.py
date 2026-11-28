"""Runtime configuration, read from environment variables or a local .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

RetrievalMode = Literal["keyword", "vector", "hybrid", "hybrid_semantic"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Azure OpenAI / Azure AI Foundry
    azure_openai_endpoint: str
    azure_openai_api_version: str = "2024-10-21"
    chat_deployment: str = "gpt-4.1-mini"
    embedding_deployment: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Azure AI Search
    azure_search_endpoint: str
    azure_search_index: str = "rag-docs"

    # Retrieval behaviour
    retrieval_mode: RetrievalMode = "hybrid_semantic"
    top_k: int = 5
    min_reranker_score: float | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
