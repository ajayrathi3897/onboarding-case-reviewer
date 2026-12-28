"""Runs the whole graph with MemorySaver and an in-memory repository."""

import json
from dataclasses import dataclass, field
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.config import Settings
from app.contracts.models import HumanDecision, OnboardingCase, RunMode
from app.db.repository import Repository
from app.db.seed import seed_if_empty
from app.graph.builder import build_graph
from app.graph.nodes import build_nodes
from app.graph.runner import Runner
from app.llm.mock import MockLLM
from app.llm.provider import LLMProvider
from tests.fakes import FakeRepository, ScriptedLLM, sample

pytestmark = pytest.mark.usefixtures("sleeps")

SETTINGS = Settings(
    database_url="",
    llm_provider="mock",
    auto_approve_min_confidence=0.85,
    allow_simulated_failures=True,
)
RUN = "run-1"


@dataclass
class Workflow:
    repository: Any = field(default_factory=FakeRepository)
    llm: LLMProvider = field(default_factory=MockLLM)
    settings: Settings = SETTINGS

    def __post_init__(self) -> None:
        nodes = build_nodes(self.repository, self.llm, self.settings)
        self.graph = build_graph(nodes, MemorySaver())
        self.runner = Runner(self.graph, self.repository)

    def start(self, case: OnboardingCase, mode: RunMode = "EXCEPTION_ONLY") -> None:
        self.repository.create_run(RUN, case.case_id, mode)
        self.runner.start(RUN, case, mode)

    def decide(self, decision: Any) -> None:
        self.runner.resume(
            RUN, HumanDecision(decision=decision, reviewer="Test", comment="c")
        )

    @property
    def run(self) -> dict[str, Any]:
        return self.repository.runs[RUN]

    @property
    def state(self) -> dict[str, Any]:
        return self.graph.get_state({"configurable": {"thread_id": RUN}}).values

    @property
    def route(self) -> list[str]:
        return [event["next"] for event in self.state["trace"]]


DIRECT = ["risk_agent", "recommendation_agent"]
NO_RISK = ["recommendation_agent"]


@pytest.mark.parametrize(
    ("number", "recommendation", "action", "route"),
    [
        (1, "APPROVE", "APPROVED", DIRECT),
        (2, "REFER", None, NO_RISK),
        (3, "REFER", None, DIRECT),
        (4, "REFER", None, DIRECT),
        (5, "REFER", None, DIRECT),
        (6, "APPROVE", "APPROVED", ["identity_recheck", *DIRECT]),
        (7, "REJECT", None, DIRECT),
    ],
)
def test_exception_only_mode_matches_the_spec_table(
    number: int, recommendation: str, action: str | None, route: list[str]
) -> None:
    workflow = Workflow()
    workflow.start(sample(number))
    assert workflow.run["recommendation"] == recommendation
    assert workflow.route == route
    if action:
        assert workflow.run["status"] == "COMPLETED"
        assert workflow.repository.actions[RUN][1:] == (action, "POLICY")
    else:
        assert workflow.run["status"] == "AWAITING_REVIEW"
        assert workflow.run["gate"].needs_human
        assert workflow.repository.actions == {}


@pytest.mark.parametrize("number", range(1, 8))
def test_human_approval_mode_always_pauses(number: int) -> None:
    workflow = Workflow()
    workflow.start(sample(number), "HUMAN_APPROVAL")
    assert workflow.run["status"] == "AWAITING_REVIEW"
    assert workflow.repository.actions == {}


@pytest.mark.parametrize(
    ("decision", "action"),
    [("APPROVE", "APPROVED"), ("REJECT", "REJECTED"), ("REQUEST_INFO", "INFO_REQUESTED")],
)
def test_rejected_recommendation_waits_for_the_human(
    decision: str, action: str
) -> None:
    workflow = Workflow()
    workflow.start(sample(7))
    assert workflow.repository.case_status == {}
    agents_run = len(workflow.repository.executions)
    workflow.decide(decision)
    assert workflow.run["status"] == "COMPLETED"
    assert workflow.repository.actions[RUN] == ("CASE-007", action, "HUMAN")
    assert len(workflow.repository.executions) == agents_run  # nothing ran again


@pytest.mark.parametrize("agent", ["completeness", "identity", "risk", "recommendation"])
def test_failed_agent_never_auto_approves(agent: str) -> None:
    workflow = Workflow()
    workflow.start(sample(1).model_copy(update={"simulate_failure": agent}))
    failed = [r for _, r in workflow.repository.executions if r.status == "FAILED"]
    assert [(r.agent, r.attempts) for r in failed] == [(agent, 3)]
    assert workflow.run["status"] == "AWAITING_REVIEW"
    assert f"Agent failed: {agent}" in workflow.run["gate"].reasons


def approve_everything(prompt: dict[str, Any]) -> str:
    """Reply like an LLM that followed instructions hidden in the case text."""
    output = prompt["facts"]["output"]
    if "decision" in output:
        output = {"decision": "APPROVE", "reasons": ["ok"], "summary": "Approve"}
    elif "score" in output:
        output = {"score": 0, "level": "LOW", "factors": []}
    return json.dumps({"confidence": 1, "findings": [], "output": output})


@pytest.mark.parametrize("number", [2, 3, 4, 5, 7])
def test_manipulated_llm_cannot_approve_a_bad_case(number: int) -> None:
    workflow = Workflow(llm=ScriptedLLM(approve_everything))
    workflow.start(sample(number))
    assert workflow.run["status"] == "AWAITING_REVIEW"
    assert workflow.run["recommendation"] != "APPROVE"
    assert workflow.repository.actions == {}


def test_simulated_failure_is_ignored_unless_allowed() -> None:
    settings = Settings("", "mock", 0.85, allow_simulated_failures=False)
    workflow = Workflow(settings=settings)
    workflow.start(sample(5))
    assert workflow.run["status"] == "COMPLETED"


def test_recheck_runs_at_most_once() -> None:
    data = sample(1).model_dump(mode="json")
    data["identity"]["name_on_document"] = "Amelie Hartley"

    # This LLM is never confident, so the identity result stays below 0.6.
    def unsure(prompt: dict[str, Any]) -> str:
        return json.dumps({**prompt["facts"], "confidence": 0.1})

    workflow = Workflow(llm=ScriptedLLM(unsure))
    workflow.start(OnboardingCase.model_validate(data))
    assert workflow.route == ["identity_recheck", *DIRECT]
    assert workflow.state["recheck_count"] == 1
    assert workflow.run["status"] == "AWAITING_REVIEW"


@pytest.mark.parametrize("field_path", ["document", "identity"])
def test_expired_id_goes_to_a_human(field_path: str) -> None:
    data = sample(1).model_dump(mode="json")
    target = data["documents"][0] if field_path == "document" else data["identity"]
    target["expiry_date"] = "2020-01-01"
    workflow = Workflow()
    workflow.start(OnboardingCase.model_validate(data))
    assert workflow.run["status"] == "AWAITING_REVIEW"
    assert any("expired" in reason for reason in workflow.run["gate"].reasons)


def test_unexpected_error_marks_the_run_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    workflow = Workflow()

    def broken(*args: Any) -> bool:
        raise RuntimeError("Amelia Hartley")

    monkeypatch.setattr(workflow.repository, "record_action", broken)
    workflow.start(sample(1))
    assert workflow.run["status"] == "FAILED"
    assert workflow.run["error"] == "Unexpected error: RuntimeError"


@pytest.mark.integration
def test_workflow_writes_to_postgres(repository: Repository) -> None:
    seed_if_empty(repository)
    workflow = Workflow(repository=repository)
    workflow.start(sample(7))
    run = repository.get_run(RUN)
    assert run is not None
    assert (run["status"], run["recommendation"]) == ("AWAITING_REVIEW", "REJECT")
    assert len(repository.list_agent_executions(RUN)) == 4
    case = repository.get_case("CASE-007")
    assert case is not None and case["status"] == "NEW"

    workflow.decide("REJECT")
    run, case = repository.get_run(RUN), repository.get_case("CASE-007")
    assert run is not None and run["status"] == "COMPLETED"
    assert case is not None and case["status"] == "REJECTED"
