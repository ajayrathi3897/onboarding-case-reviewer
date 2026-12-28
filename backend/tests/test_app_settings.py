"""Startup settings and CORS. The database is not needed for either."""

import pytest
from fastapi.testclient import TestClient

from app.config import load_settings
from app.main import app, create_llm

OPTIONAL = ("LLM_PROVIDER", "AUTO_APPROVE_MIN_CONFIDENCE", "ALLOW_SIMULATED_FAILURES")


def test_missing_settings_use_safe_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://example")
    for name in OPTIONAL:
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.llm_provider == "mock"
    assert settings.auto_approve_min_confidence == 0.85
    assert settings.allow_simulated_failures is False


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        load_settings()


def test_unknown_llm_provider_stops_startup() -> None:
    with pytest.raises(RuntimeError, match="Unknown LLM_PROVIDER"):
        create_llm("something-else")


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        ("http://localhost:51234", True),
        ("http://127.0.0.1:8080", True),
        ("https://localhost:8080", False),
        ("http://localhost.evil.example", False),
        ("http://evil.example", False),
    ],
)
def test_cors_allows_only_local_origins(origin: str, allowed: bool) -> None:
    # Without a `with` block the app does not start, so no database is used.
    response = TestClient(app).options(
        "/api/cases",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert response.headers.get("access-control-allow-origin") == (
        origin if allowed else None
    )
