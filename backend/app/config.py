"""Application settings, read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    llm_provider: str
    auto_approve_min_confidence: float
    allow_simulated_failures: bool


def load_settings() -> Settings:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env.")
    return Settings(
        database_url=database_url,
        llm_provider=os.environ.get("LLM_PROVIDER", "mock"),
        auto_approve_min_confidence=float(
            os.environ.get("AUTO_APPROVE_MIN_CONFIDENCE", "0.85")
        ),
        # Off unless explicitly enabled, so a missing setting is the safe one.
        allow_simulated_failures=os.environ.get(
            "ALLOW_SIMULATED_FAILURES", "false"
        ).lower()
        == "true",
    )
