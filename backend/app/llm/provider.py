"""The interface every LLM provider implements, and the prompt data format."""

import json
from typing import Any, Protocol

DATA_START = "<case_data>"
DATA_END = "</case_data>"


class ProviderError(Exception):
    """The LLM provider could not return a reply."""


class LLMProvider(Protocol):
    def complete_json(
        self, *, system_prompt: str, data_prompt: str, schema: dict[str, Any]
    ) -> str:
        """Return JSON text matching `schema`. Raise ProviderError on failure."""
        ...


def wrap_data(data: dict[str, Any]) -> str:
    """Put untrusted data between delimiters it cannot close by itself."""
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return f"{DATA_START}\n{text}\n{DATA_END}"


def unwrap_data(data_prompt: str) -> dict[str, Any]:
    text = data_prompt.removeprefix(DATA_START).removesuffix(DATA_END)
    data: dict[str, Any] = json.loads(text)
    return data
