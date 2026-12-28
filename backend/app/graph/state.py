"""The state shared by all graph nodes."""

import operator
from typing import Annotated, Any, Literal, TypedDict


def merge(a: dict, b: dict) -> dict:
    return {**a, **b}


class CaseState(TypedDict, total=False):
    run_id: str
    case_data: dict[str, Any]
    mode: Literal["HUMAN_APPROVAL", "EXCEPTION_ONLY"]
    results: Annotated[dict[str, dict[str, Any]], merge]  # parallel writes
    trace: Annotated[list[dict[str, Any]], operator.add]
    recheck_count: int
    gate: dict[str, Any]
    human_decision: dict[str, Any]
