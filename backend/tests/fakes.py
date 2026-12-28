"""Test doubles and helpers shared by the tests."""

from collections.abc import Callable
from typing import Any

from app.contracts.models import (
    AgentResult,
    AuditEventType,
    CaseAction,
    DecidedBy,
    GateDecision,
    OnboardingCase,
    Recommendation,
    RunMode,
    RunStatus,
)
from app.db.repository import Repository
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


class FakeRepository(Repository):
    """Keeps workflow data in memory, so graph tests do not need Docker."""

    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.executions: list[tuple[str, AgentResult]] = []
        self.actions: dict[str, tuple[str, CaseAction, DecidedBy]] = {}
        self.case_status: dict[str, str] = {}
        self.audit: list[tuple[AuditEventType, str, dict[str, Any]]] = []

    def create_run(self, run_id: str, case_id: str, mode: RunMode) -> None:
        self.runs[run_id] = {"case_id": case_id, "status": "RUNNING", "error": None}

    def set_run_status(
        self, run_id: str, status: RunStatus, error: str | None = None
    ) -> None:
        self.runs[run_id].update(status=status, error=error)

    def set_run_recommendation(
        self, run_id: str, recommendation: Recommendation
    ) -> None:
        self.runs[run_id]["recommendation"] = recommendation

    def set_run_gate(self, run_id: str, gate: GateDecision) -> None:
        self.runs[run_id]["gate"] = gate

    def add_agent_execution(
        self, run_id: str, agent_input: dict[str, Any], result: AgentResult
    ) -> None:
        self.executions.append((run_id, result))

    def add_audit_event(
        self,
        run_id: str,
        event_type: AuditEventType,
        actor: str,
        details: dict[str, Any],
    ) -> None:
        self.audit.append((event_type, actor, details))

    def record_action(
        self, run_id: str, case_id: str, action: CaseAction, decided_by: DecidedBy
    ) -> bool:
        if run_id in self.actions:
            return False
        self.actions[run_id] = (case_id, action, decided_by)
        self.case_status[case_id] = action
        return True
