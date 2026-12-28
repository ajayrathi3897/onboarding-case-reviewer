"""Deterministic stand-in for a real LLM: no network and no randomness."""

import json
from typing import Any

from app.llm.provider import unwrap_data


class MockLLM:
    """Agrees with the facts found by the deterministic checks."""

    def complete_json(
        self, *, system_prompt: str, data_prompt: str, schema: dict[str, Any]
    ) -> str:
        return json.dumps(unwrap_data(data_prompt)["facts"])
