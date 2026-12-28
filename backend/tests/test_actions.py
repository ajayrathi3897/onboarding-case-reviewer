from typing import Any

import pytest

from app.actions.execute import ActionRefused, execute_action
from app.contracts.models import GateDecision, HumanDecision
from tests.fakes import FakeRepository

CLEAN = GateDecision(needs_human=False, reasons=[])
BLOCKED = GateDecision(needs_human=True, reasons=["r"])


def human(decision: Any) -> HumanDecision:
    return HumanDecision(decision=decision, reviewer="Test", comment="c")


@pytest.mark.parametrize("gate", [BLOCKED, None])
def test_refuses_without_clean_gate_or_human(gate: GateDecision | None) -> None:
    repository = FakeRepository()
    with pytest.raises(ActionRefused):
        execute_action(repository, "run", "case", gate, None)
    assert repository.actions == {}


@pytest.mark.parametrize(
    ("decision", "action"),
    [("APPROVE", "APPROVED"), ("REJECT", "REJECTED"), ("REQUEST_INFO", "INFO_REQUESTED")],
)
def test_human_decision_sets_the_action(decision: str, action: str) -> None:
    repository = FakeRepository()
    assert execute_action(repository, "run", "case", BLOCKED, human(decision))
    assert repository.actions["run"] == ("case", action, "HUMAN")


def test_action_runs_once_even_if_called_twice() -> None:
    repository = FakeRepository()
    assert execute_action(repository, "run", "case", CLEAN, None) is True
    assert execute_action(repository, "run", "case", CLEAN, human("REJECT")) is False
    assert repository.actions["run"] == ("case", "APPROVED", "POLICY")
