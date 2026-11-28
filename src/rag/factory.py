"""Builds Azure-backed components from settings.

Authentication is keyless everywhere: `DefaultAzureCredential` resolves to `az login`
locally, workload identity (OIDC) in GitHub Actions and the managed identity in Azure
Container Apps. No API keys exist to leak or rotate.
"""

from __future__ import annotations

from functools import lru_cache

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from openai import AzureOpenAI

from .config import RetrievalMode, Settings
from .embeddings import AzureOpenAIEmbedder
from .generator import AzureOpenAIGenerator
from .pipeline import RAGPipeline
from .retriever import AzureSearchRetriever

_COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"


@lru_cache
def credential() -> DefaultAzureCredential:
    return DefaultAzureCredential()


def openai_client(settings: Settings) -> AzureOpenAI:
    return AzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        azure_ad_token_provider=get_bearer_token_provider(credential(), _COGNITIVE_SCOPE),
        max_retries=5,
    )


def search_client(settings: Settings, index: str | None = None) -> SearchClient:
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=index or settings.azure_search_index,
        credential=credential(),
    )


def index_client(settings: Settings) -> SearchIndexClient:
    return SearchIndexClient(endpoint=settings.azure_search_endpoint, credential=credential())


def embedder(settings: Settings) -> AzureOpenAIEmbedder:
    return AzureOpenAIEmbedder(
        openai_client(settings),
        settings.embedding_deployment,
        dimensions=settings.embedding_dimensions,
    )


def retriever(
    settings: Settings, mode: RetrievalMode | None = None, index: str | None = None
) -> AzureSearchRetriever:
    return AzureSearchRetriever(
        search_client(settings, index),
        embedder(settings),
        mode=mode or settings.retrieval_mode,
    )


def pipeline(
    settings: Settings,
    mode: RetrievalMode | None = None,
    index: str | None = None,
    top_k: int | None = None,
) -> RAGPipeline:
    return RAGPipeline(
        retriever=retriever(settings, mode=mode, index=index),
        generator=AzureOpenAIGenerator(openai_client(settings), settings.chat_deployment),
        top_k=top_k or settings.top_k,
        min_reranker_score=settings.min_reranker_score,
    )
