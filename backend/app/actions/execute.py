"""The only code that changes the status of a case."""

from app.contracts.models import (
    CaseAction,
    DecidedBy,
    GateDecision,
    HumanDecision,
    ReviewerDecision,
)
from app.db.repository import Repository

HUMAN_ACTIONS: dict[ReviewerDecision, CaseAction] = {
    "APPROVE": "APPROVED",
    "REJECT": "REJECTED",
    "REQUEST_INFO": "INFO_REQUESTED",
}


class ActionRefused(Exception):
    """There is neither a clean gate nor a human decision."""


def choose_action(
    gate: GateDecision | None, human: HumanDecision | None
) -> tuple[CaseAction, DecidedBy]:
    if human is not None:
        return HUMAN_ACTIONS[human.decision], "HUMAN"
    if gate is not None and not gate.needs_human:
        return "APPROVED", "POLICY"
    raise ActionRefused("No clean gate and no human decision")


def execute_action(
    repository: Repository,
    run_id: str,
    case_id: str,
    gate: GateDecision | None,
    human: HumanDecision | None,
) -> bool:
    """Act on the case. Return False if this run has already acted."""
    action, decided_by = choose_action(gate, human)
    executed = repository.record_action(run_id, case_id, action, decided_by)
    if executed:
        repository.add_audit_event(
            run_id,
            "ACTION_EXECUTED",
            "action",
            {"action": action, "decided_by": decided_by},
        )
    return executed
