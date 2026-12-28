"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.postgres import PostgresSaver

from app.api.routes import router
from app.config import load_settings
from app.db.pool import create_pool
from app.db.repository import Repository
from app.db.seed import seed_if_empty
from app.graph.builder import build_graph
from app.graph.nodes import build_nodes
from app.graph.runner import Runner
from app.llm.mock import MockLLM
from app.llm.provider import LLMProvider

logger = logging.getLogger("uvicorn.error")


def create_llm(name: str) -> LLMProvider:
    if name == "mock":
        return MockLLM()
    raise RuntimeError(f"Unknown LLM_PROVIDER: {name}")


# FastAPI requires an async lifespan. Routes and graph nodes stay synchronous.
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = load_settings()
    pool = create_pool(settings.database_url)
    try:
        pool.open(wait=True, timeout=10)
        repository = Repository(pool)
        repository.apply_schema()
        seeded = seed_if_empty(repository)
        failed = repository.fail_interrupted_runs()
        logger.info("Seeded %d cases, failed %d interrupted runs", seeded, failed)
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        nodes = build_nodes(repository, create_llm(settings.llm_provider), settings)
        app.state.pool = pool
        app.state.repository = repository
        app.state.runner = Runner(build_graph(nodes, checkpointer), repository)
        yield
    finally:
        pool.close()


app = FastAPI(title="Onboarding Case Reviewer", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(router)
