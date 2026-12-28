"""Test doubles and helpers shared by the tests."""

from collections.abc import Callable
from typing import Any

from app.contracts.models import OnboardingCase
from app.db.seed import load_samples
from app.llm.provider import ProviderError, unwrap_data


def sample(number: int) -> OnboardingCase:
    return load_samples()[number - 1]


class ScriptedLLM:
    """Builds its reply from the prompt data using a function, and counts calls."""

    def __init__(self, reply: Callable[[dict[str, Any]], str]) -> None:
        self._reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete_json(
        self, *, system_prompt: str, data_prompt: str, schema: dict[str, Any]
    ) -> str:
        self.calls.append((system_prompt, data_prompt))
        return self._reply(unwrap_data(data_prompt))


def unavailable(_: dict[str, Any]) -> str:
    raise ProviderError("Service unavailable")
