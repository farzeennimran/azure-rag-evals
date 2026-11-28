"""HTTP API: `POST /ask` answers a question with citations; `GET /healthz` for probes."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, Field

from . import __version__
from .pipeline import RAGPipeline

logger = logging.getLogger("rag.api")


def _configure_telemetry() -> None:
    """Send traces, logs and metrics to Application Insights when it is configured."""
    if not os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor
    except ImportError:
        logger.warning("azure-monitor-opentelemetry not installed; telemetry disabled")
        return
    configure_azure_monitor(logger_name="rag")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    _configure_telemetry()
    if getattr(app.state, "pipeline", None) is None:  # tests inject a fake pipeline
        from .config import get_settings
        from .factory import pipeline

        app.state.pipeline = pipeline(get_settings())
    yield


app = FastAPI(
    title="RAG Eval Lab",
    version=__version__,
    description="Grounded question answering over your documents, with citations.",
    lifespan=lifespan,
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class CitationOut(BaseModel):
    number: int
    source: str
    title: str
    section: str


class ContextOut(BaseModel):
    id: str
    source: str
    section: str
    score: float
    reranker_score: float | None


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    contexts: list[ContextOut]
    latency_ms: float


def get_pipeline(request: Request) -> RAGPipeline:
    return request.app.state.pipeline


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, rag: Annotated[RAGPipeline, Depends(get_pipeline)]) -> AskResponse:
    # Sync handler on purpose: FastAPI runs it in a thread pool, so blocking SDK calls are fine.
    answer = rag.answer(body.question, top_k=body.top_k)
    logger.info(
        "answered question",
        extra={"latency_ms": round(answer.latency_ms), "n_contexts": len(answer.contexts)},
    )
    return AskResponse(
        answer=answer.text,
        citations=[CitationOut(**vars(c)) for c in answer.citations],
        contexts=[
            ContextOut(
                id=c.id,
                source=c.source,
                section=c.section,
                score=c.score,
                reranker_score=c.reranker_score,
            )
            for c in answer.contexts
        ],
        latency_ms=round(answer.latency_ms, 1),
    )
